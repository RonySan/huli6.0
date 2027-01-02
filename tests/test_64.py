"""Casos de uso da HULI 6.4 com dados descartáveis e relógio controlado."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from huli import continuity, planning
from huli.assistant import Assistant
from huli.brain.context import build
from huli.config import load
from huli.hands import HandError
from huli.memory import Memory
from huli.routines import appointment, stamp

NOW = datetime(2027, 1, 1, 8, tzinfo=ZoneInfo("America/Sao_Paulo"))


@pytest.mark.parametrize(
    "text,source",
    [
        ("Você pode me mostrar minhas tarfeas?", "tarefas"),
        ("Vc pode me dizer que hrs são?", "relógio"),
        ("Huli, pode me mostrar a lista de comprsa?", "compras"),
        ("quanto o gastei-se mês.", "finanças"),
        ("E quais são as pendências?", "regras"),
    ],
)
def test_consultas_indiretas(cfg, text, source):
    assert Assistant(cfg).ask(text)["source"] == source


def test_atalho_nao_modifica_comandos_ou_conteudo(cfg):
    bot = Assistant(cfg)
    assert "criada" in bot.ask("Tarefa: minhas tarfeas")["text"]
    assert bot.memory.items("tarefa")[0]["text"] == "minhas tarfeas"
    for text in ["conclua tarfea 1", "guarde que as tarefas mudaram", "não apague tarefas"]:
        assert continuity.shortcut(text) == text
    assert "regras" == bot.ask("Oi, Huli")["source"]


def test_dia_anterior_no_fuso_e_so_falas_do_usuario(cfg):
    memory = Memory(cfg.db)
    with memory.connect() as db:
        for topic, when, question in [
            ("Obra", "2026-12-31T02:59:59+00:00", "anteontem"),
            ("Obra", "2026-12-31T03:00:00+00:00", "janela"),
            ("Loja", "2027-01-01T02:32:00+00:00", "porta"),
            ("Obra", "2027-01-01T02:59:59+00:00", "trinco"),
            ("Obra", "2027-01-01T03:00:00+00:00", "hoje"),
        ]:
            db.execute(
                """INSERT INTO memory(kind,created,topic,question,answer,text)
                       VALUES ('conversa',?,?,?,'palpite','palpite')""",
                (when, topic, question),
            )
    for text in [
        "O que conversamos ontem?",
        "Retome a conversa de ontem",
        "O que falamos em 31/12/2026?",
    ]:
        answer = continuity.timeline(text, memory, "Obra", NOW)
        assert "00:00" in answer and "23:59" in answer and "31/12/2026" in answer
        assert answer.index("janela") < answer.index("trinco")
        assert all(x not in answer for x in ("porta", "hoje", "anteontem", "palpite"))
    assert "Confira" in continuity.timeline("O que conversamos em 31/02/2027?", memory, "Obra", NOW)
    assert "Confira" in continuity.timeline("O que conversamos em 31/12/9999?", memory, "Obra", NOW)
    memory.delete()
    assert "Não encontrei" in continuity.timeline("O que conversamos ontem?", memory, "Obra", NOW)


def test_historico_duplicado_so_e_compactado_no_modelo(memory):
    for _ in range(3):
        memory.exchange("Qual é o plano?", "HULI", "Uma visita à tarde.")
    assert len(memory.history(compact=True)) == 2
    assert len(memory.history()) == 6


def test_parentesco_compromissos_e_pronomes(cfg):
    bot = Assistant(cfg)
    bot.ask("Minha esposa se chama Lia")
    bot.ask("Minha sogra se chama Eva")
    bot.ask("Meu filho se chama Caio")
    bot.ask("Agende amanhã às 14h visita com Lia")
    bot.ask("Agende amanhã às 17h visita com Amália")
    assert "Caio" in bot.ask("minha família")["text"]
    assert "esposa" in bot.ask("Quem é a Lia?", topic="Casa")["text"]
    other = Assistant(cfg)
    answer = other.ask("E o que combinei com ela?", topic="Casa")["text"]
    assert "14:00" in answer and "17:00" not in answer
    assert "Lia" in other.ask("E o nome dela?", topic="Casa")["text"]
    assert "De quem" in other.ask("Do que ela gosta?", topic="Loja")["text"]
    assert "Lia" in other.ask("Guarde que ela gosta de teatro", topic="Casa")["text"]
    assert "teatro" in bot.ask("Do que ela gosta?", topic="Casa")["text"]
    assert "teatro" in bot.ask("O que sabe sobre minha esposa?")["text"]
    assert "teatro" not in bot.ask("Quem é a Eva?")["text"]


def test_ambiguidade_e_exclusao(cfg):
    bot = Assistant(cfg)
    bot.ask("Minha esposa se chama Ana")
    bot.ask("Minha sogra se chama Ana")
    assert "mais de uma" in bot.ask("Quem é Ana?")["text"]
    assert "De quem" in bot.ask("Guarde que ela gosta de maçã")["text"]
    bot.ask("Quem é minha esposa?")
    bot.memory.delete(1)
    assert "De quem" in bot.ask("Guarde que ela gosta de maçã")["text"]
    assert not bot.memory.list(query="maçã")


def test_mais_de_uma_pessoa_exige_esclarecimento(cfg):
    bot = Assistant(cfg)
    bot.ask("Minha filha se chama Luísa")
    bot.ask("Grave que minha esposa se chama Ana e minha sogra se chama Lia.")
    assert "De quem" in bot.ask("Guarde que ela gosta de café")["text"]
    assert not bot.memory.list(query="café")
    bot.ask("Quem é a Ana?")
    assert "Ana gosta de café" in bot.ask("Guarde que ela gosta de café")["text"]
    bot.ask("Minha família")
    assert "De quem" in bot.ask("Do que ela gosta?")["text"]


def test_nome_antes_do_parentesco(cfg):
    bot = Assistant(cfg)
    for command in ["Traduza Lia é minha esposa", "Ela é minha esposa", "Ana é minha esposa?"]:
        bot.ask(command)
    assert not bot.memory.profile("esposa")
    bot.ask("Guarde que lia é minha esposa")
    assert "Lia" in bot.ask("Quem é minha esposa?")["text"]
    bot.ask("Bia é minha esposa")
    assert "Bia" in bot.ask("Quem é minha esposa?")["text"]
    assert len(bot.memory.list(kind="fato")) == 1


def test_preferencia_precisa_de_autorizacao(cfg, monkeypatch):
    bot = Assistant(cfg)
    assert "Quer que eu guarde" in bot.ask("Eu gosto de café", topic="Casa")["text"]
    assert not bot.memory.list()
    bot.ask("sim", topic="Obra")
    assert not bot.memory.list(kind="preferência")
    bot.ask("não", topic="Casa")
    assert not bot.memory.list(kind="preferência")
    bot.ask("Eu gosto de café", topic="Casa")
    bot.ask("sim", topic="Casa")
    bot.ask("Guarde que eu gosto de café")
    assert len(bot.memory.list(kind="preferência")) == 1
    assert "café" in Assistant(cfg).ask("Do que eu gosto?")["text"]
    bot.ask("Eu gosto de chá")
    clock = continuity.time.monotonic()
    monkeypatch.setattr(continuity.time, "monotonic", lambda: clock + 130)
    bot.ask("sim")
    assert len(bot.memory.list(kind="preferência")) == 1


def test_privacidade_e_retomada_api(api, request_api):
    def send(text, scope="local"):
        body = {"text": text, "topic": "Oficina", "scope": scope}
        return request_api("POST", "/api/chat?stream=true", json=body).json()["result"]["text"]

    proposed = request_api(
        "POST",
        "/api/chat?stream=true",
        json={"text": "Meu filho se chama Caio", "topic": "Oficina"},
    ).json()["result"]["hand_proposal"]
    assert "Caio" in proposed["preview"]
    assert request_api(
        "POST", "/api/hands/decision", json={"ticket": proposed["ticket"], "action": "approve"}
    ).is_success
    send("Eu gosto de queijo", "private")
    send("sim", "private")
    send("Guarde que ela gosta de azul", "private")
    assert "Caio" not in send("Quem é o meu filho?", "private")
    assert "Caio" in send("Quem é o meu filho?")
    assert not api.state.assistant.memory.list(kind="preferência")
    assert "Caio" not in str(
        build(api.state.assistant.cfg, api.state.assistant.memory, "filho", None, False)
    )


def test_projetos_por_assunto_e_pendencias(cfg):
    bot = Assistant(cfg)
    bot.ask("Projeto Alfa: validar a agenda", topic="A")
    bot.ask("Projeto Beta: testar o estoque", topic="B")
    bot.ask("Tarefa: Alfa revisar portão", topic="A")
    bot.ask("Tarefa: AlfaBeta conferir câmeras", topic="B")
    answer = bot.ask("Como anda o Alfa?", topic="A")["text"]
    assert "validar" in answer and "portão" in answer and "câmeras" not in answer
    other = Assistant(cfg)
    assert "portão" in other.ask("E as pendências dele?", topic="A")["text"]
    assert "portão" not in other.ask("O que falta?", topic="B")["text"]
    bot.ask("conclua tarefa 1")
    assert "portão" not in bot.ask("O que falta no Alfa?")["text"]
    assert "atualizações" in bot.ask("Como anda o projeto Desconhecido?")["text"]


def test_agenda_por_duracao_e_fronteiras(memory):
    at = NOW.replace(hour=23, minute=30)
    appointment(at, "Reunião por 2 horas", memory, NOW)
    assert "já está" in appointment(at, "Reunião por 2 horas", memory, NOW)
    assert "Conflito" not in appointment(at + timedelta(hours=2), "Plantão", memory, NOW)
    assert "Conflito" in appointment(at + timedelta(hours=1), "Viagem por 30 min", memory, NOW)
    assert len(memory.items("agenda")) == 3
    conflicts = planning.overview("Tenho conflito de agenda amanhã?", memory, NOW)
    assert "Reunião" in conflicts and "Viagem" in conflicts and "Plantão" not in conflicts
    with pytest.raises(HandError):
        appointment(at, "Visita por 0 minutos", memory, NOW)


def test_resumo_prioriza_e_avisa_uma_vez(cfg):
    cfg = replace(cfg, internet=False, morning="07:00")
    bot = Assistant(cfg)
    bot.ask("tarefa: comum")
    bot.ask("tarefa: importante")
    bot.ask("priorize a tarefa 2")
    bot.memory.add_item("tarefa", "prazo curto", stamp(NOW + timedelta(hours=1)))
    ident = bot.memory.add_item("tarefa", "atrasada", stamp(NOW - timedelta(hours=1)))
    jobs = bot.connections.jobs
    appointment(NOW + timedelta(hours=1), "Instalação", bot.memory, NOW)
    appointment(NOW + timedelta(minutes=90), "Vistoria", bot.memory, NOW)
    summary = jobs.digest(NOW)
    assert "Conflito" in summary
    assert (
        summary.index("atrasada")
        < summary.index("prazo curto")
        < summary.index("importante")
        < summary.index("comum")
    )
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda _: Assistant(cfg).connections.jobs.tick(NOW), range(3)))
    notices = bot.memory.items("aviso", stamp(NOW))
    assert len(notices) == 2
    alert = next(row for row in notices if "Prazo vencido" in row["text"])
    bot.memory.finish("aviso", alert["id"])
    jobs.tick(NOW)
    assert len(bot.memory.items("aviso", stamp(NOW))) == 1
    with bot.memory.connect() as db:
        db.execute("UPDATE items SET due=? WHERE id=?", (stamp(NOW + timedelta(minutes=2)), ident))
    jobs.tick(NOW + timedelta(minutes=3))
    assert len(bot.memory.items("aviso", stamp(NOW + timedelta(minutes=3)))) == 2
    bot.memory.finish("tarefa", ident)
    assert len(bot.memory.items("aviso", stamp(NOW + timedelta(minutes=3)))) == 1


def test_migracao_agenda_preserva_registro(cfg):
    with sqlite3.connect(cfg.db) as db:
        db.execute(
            "CREATE TABLE items(id INTEGER PRIMARY KEY,kind TEXT,text TEXT,due TEXT,done INTEGER DEFAULT 0)"
        )
        db.execute(
            "INSERT INTO items(id,kind,text,due) VALUES(1,'agenda','Visita',?)", (stamp(NOW),)
        )
    bot = Assistant(cfg)
    assert "Visita" in appointment(NOW + timedelta(minutes=30), "Consulta", bot.memory, NOW)
    assert len(Assistant(cfg).memory.items("agenda")) == 2


def test_variantes_do_chamado(cfg, monkeypatch, tmp_path):
    p = tmp_path / "voz.json"
    monkeypatch.setenv("HULI_TOKEN", cfg.token)
    monkeypatch.setenv("HULI_PERSONALITY", str(p))
    for aliases in [["Hully", "Úli"], ["x"], "nome"]:
        p.write_text(
            json.dumps({"nome": "HULI", "tom": "Gentil", "usuario": "Teste", "chamados": aliases})
        )
        if isinstance(aliases, list) and len(aliases) > 1:
            assert load().wake_aliases == ("hully", "úli")
        else:
            with pytest.raises(ValueError):
                load()
