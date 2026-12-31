"""Exercita cada exemplo que o painel oferece e os efeitos persistentes."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from huli.assistant import Assistant
from huli.skills.router import ACTIONS, dispatch
from huli.skills.schedule import materialize

NOW = datetime(2026, 12, 31, 15, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))


@pytest.mark.parametrize("action", ACTIONS, ids=[action["name"] for action in ACTIONS])
def test_action_is_dispatched(memory, action):
    result = dispatch(action["example"], memory, NOW)
    assert result and result[0] == action["group"] and result[1]


def test_organization(memory):
    def ask(text, when=NOW):
        return dispatch(text, memory, when)[1]

    ask("Crie tarefas: limpar; medir o portão; ligar")
    assert len(memory.items("tarefa")) == 3
    ask("Priorize a tarefa 3")
    assert ask("tarefas").startswith("3 · Prioridade")
    assert "futuro" in ask("Prazo da tarefa 2 hoje às 10:00")
    assert "inválido" in ask("Prazo da tarefa 2 31/02/2027 às 10:00")
    assert "01/01/2027" in ask("Prazo da tarefa 2 amanhã às 16:30")
    assert "medir" in ask("agenda da semana")
    assert "medir" in ask("tarefas atrasadas", NOW + timedelta(days=2))
    ask("Conclua a tarefa 2")
    assert "medir" not in ask("agenda da semana")
    assert "reaberta" in ask("Reabra a tarefa 2")
    assert "medir" in ask("tarefas")
    ask("Crie tarefas: " + ";".join(["algo"] * 21))
    assert len(memory.items("tarefa")) == 3


def test_notes_and_pointer(cfg, monkeypatch):
    bot = Assistant(cfg)
    monkeypatch.setattr("huli.internet.search", lambda *_: pytest.fail("consulta externa"))
    bot.ask("Anote: verificar portão")
    assert "portão" in bot.ask("Pesquise nas notas portao")["text"]
    assert "atualizada" in bot.ask("Edite a nota 1: telefonar")["text"]
    assert "número" in bot.ask("Transforme essa nota em tarefa", topic="Outro")["text"]
    assert "criada" in Assistant(cfg).ask("Transforme essa nota em tarefa")["text"]
    assert "priorizada" in bot.ask("priorize essa tarefa")["text"]
    assert "prazo" in bot.ask("prazo dessa tarefa amanhã às 10:20")["text"]
    assert "existe" in bot.ask("Transforme a nota 1 em tarefa")["text"]
    assert len(bot.memory.items("tarefa")) == 1
    assert bot.memory.items("nota")[0]["text"] == "telefonar"
    assert "número" in bot.ask("conclua essa tarefa")["text"]


def test_relative_and_snooze(memory):
    dispatch("me lembre daqui a 10 minutos de ligar", memory, NOW)

    def due():
        return datetime.fromisoformat(memory.items("lembrete")[0]["due"])

    assert due() == NOW + timedelta(minutes=10)
    dispatch("adie o lembrete 1 por 1 hora", memory, NOW)
    assert due() == NOW + timedelta(minutes=70)
    dispatch("adie o lembrete 1 por 1 hora", memory, NOW + timedelta(hours=2))
    assert due() == NOW + timedelta(hours=3)
    for bad in ("0", "999999"):
        assert "intervalo" in dispatch(f"me lembre em {bad} horas de ligar", memory, NOW)[1]
    assert len(memory.items("lembrete")) == 1


def test_daily_after_restart_offline_and_race(cfg):
    bot = Assistant(replace(cfg, internet=False))
    for _ in range(2):
        dispatch("Me lembre todo dia às 17:30 de fechar", bot.memory, NOW)
    bot.connections.jobs.tick(NOW)
    assert not bot.memory.items("lembrete")
    after = NOW + timedelta(days=3, hours=3)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: materialize(bot.memory, after), range(4)))
    assert len(bot.memory.items("lembrete")) == 1
    second = Assistant(replace(cfg, internet=False))
    second.connections.jobs.tick(after + timedelta(days=1))
    assert len(bot.memory.items("lembrete")) == 2
    assert "fechar" in bot.ask("recorrências")["text"]
    bot.ask("cancele a recorrência 1")
    second.connections.jobs.tick(after + timedelta(days=2))
    assert len(bot.memory.items("lembrete")) == 2


def test_shopping_shared_and_duplicates(cfg):
    bot = Assistant(cfg)
    bot.ask("Compras: arroz, café e leite")
    bot.ask("Adicione na lista de compras cafe, arroz")
    assert len(bot.memory.items("compra")) == 3
    assert "café" in Assistant(cfg).ask("lista de compras")["text"]
    assert "comprado" in bot.ask("Comprei cafe")["text"]
    assert "café" not in bot.ask("o que falta comprar?")["text"]


def test_ledger_months_and_cents(memory):
    def ask(text, when=NOW):
        return dispatch(text, memory, when)[1]

    assert "2.500,00" in ask("Orçamento do mês: 2.500,00")
    assert "2.500,00" in ask("Recebi 2500 por serviço")
    ask("Gastei 0,01 em teste")
    assert "ultrapassado em R$ 0,01" in ask("despesa: 2.500,00 peças")
    assert "Saldo −R$ 0,01" in ask("balanço do mês")
    assert "estornado" in ask("Estornar lançamento 3")
    assert "já estornado" in ask("Estornar lançamento 3")
    assert "Saldo R$ 2.499,99" in ask("balanço do mês")
    next_month = ask("balanço do mês", NOW + timedelta(days=1))
    assert "Saldo R$ 0,00" in next_month and "orçamento" not in next_month
    assert dispatch("gastei 4,999 no teste", memory, NOW) is None
    assert dispatch("recebi 3 chamadas do cliente", memory, NOW) is None
    assert dispatch("gastei 2 horas em uma reunião", memory, NOW) is None


def test_catalog_and_protection(request_api):
    assert request_api("GET", "/api/actions", auth=False).status_code == 401
    catalog = request_api("GET", "/api/actions").json()
    assert len({row["name"] for row in catalog}) == 20
    assert catalog == ACTIONS
