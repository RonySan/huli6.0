"""A conversa precisa sobreviver à migração, esquecer correções e isolar assuntos."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from huli.assistant import Assistant
from huli.brain import engines
from huli.brain.context import build, check_draft
from huli.memory import Memory
from huli.recall import search


def test_profile_corrections_and_shared_devices(cfg):
    bot = Assistant(cfg)
    bot.ask("Moro em São Paulo.")
    bot.ask("Na verdade, agora moro em Santos.")
    assert len(bot.memory.list()) == 1
    assert not bot.memory.list(query="Paulo")
    other = Assistant(cfg)
    assert "Santos" in other.ask("Onde eu moro?")["text"]
    bot.ask("Me chame de Paulo.")
    assert "Paulo" in other.ask("Qual o meu nome?")["text"]
    bot.ask("Minha esposa se chama Lia")
    assert "Lia" in other.ask("Como se chama minha esposa?")["text"]
    assert "Lia" in other.ask("o que você sabe sobre mim?")["text"]
    assert "Santos" in other.ask("busque nas memórias Santos")["text"]
    bot.memory.delete(1)
    assert not other.memory.profile("cidade")
    assert "Santos" not in other.memory.context("cidade")


def test_profile_concurrent(cfg, memory):
    with ThreadPoolExecutor(max_workers=5) as pool:
        ids = list(
            pool.map(lambda city: memory.set_profile("cidade", city), ["A", "B", "C", "D", "E"])
        )
    assert len(set(ids)) == 1 and len(Memory(cfg.db).list()) == 1


def test_questions_and_qualifiers_are_not_declarations(cfg):
    bot = Assistant(cfg)
    for text in (
        "Moro em Lisboa?",
        "Minha esposa se chama Ana e é médica",
        "Moro em casa com outras pessoas",
    ):
        bot.ask(text)
    assert not bot.memory.profile("cidade") and not bot.memory.profile("esposa")


def test_recall_far_beyond_first_page_and_edited_documents(memory):
    ident = memory.add("fato", "A portaria fica ao lado do ipê")
    with memory.connect() as db:
        db.executemany(
            "INSERT INTO memory(kind,text,created) VALUES('fato',?,'hoje')",
            [(f"arquivo {n}",) for n in range(3000)],
        )
    assert "ipê" in memory.context("Local da portaria")
    assert memory.list(query="IPE")[0]["id"] == ident
    memory.correct(ident, "O novo endereço fica em Pinheiros")
    assert not memory.list(query="portaria")
    assert memory.list(query="endereco Pinheiros")
    memory.indexed = False
    assert memory.list(query="endereco Pinheiros")
    memory.delete(ident)
    assert not memory.list(query="Pinheiros")
    assert not Memory(memory.path).list(query="Pinheiros")


def test_history_budget_and_distant_turn(cfg, memory):
    memory.exchange("A cor do portão é turquesa", "HULI", "Anotado", "Obra")
    for n in range(25):
        memory.exchange(f"Outro assunto {n}", "HULI", "Sim", "Obra")
    memory.exchange("o portão é lilás", "HULI", "outra obra", "Fora")
    context = build(cfg, memory, "Você lembra a cor do portão?", "Obra", False)
    assert len(context) == 26
    assert "turquesa" in context[0]["content"]
    assert "lilás" not in str(context)
    memory.delete(1)
    assert "turquesa" not in str(build(cfg, memory, "cor do portão", "Obra", False))
    for _ in range(18):
        memory.exchange("X" * 6000, "HULI", "Y" * 5000)
    assert sum(len(m["content"]) for m in memory.history()) <= 7000
    assert not memory.history(topic="Outro")


def test_followup_uses_project_and_current_note(cfg, memory, monkeypatch):
    calls = []

    def local(url, body, timeout):
        if url.endswith("show"):
            return {}
        calls.append(body)
        return {"message": {"content": "Certo."}}

    monkeypatch.setattr(engines, "post", local)
    bot = Assistant(replace(cfg, engine="ollama"))
    bot.ask("Projeto Alfa: revisar portão")
    bot.ask("E qual o próximo passo?")
    assert "revisar portão" in calls[-1]["messages"][0]["content"]
    bot.ask("anote: conferir a janela")
    bot.ask("edite a nota 1: abastecer o carro")
    bot.ask("E como eu faço isso?")
    system = calls[-1]["messages"][0]["content"]
    assert "abastecer o carro" in system and "conferir a janela" not in system
    assert "tools" not in calls[-1]


def test_private_and_work_context_do_not_inherit_history(cfg, monkeypatch):
    calls = []

    def local(url, body, timeout):
        assert "127.0.0.1" in url
        if url.endswith("show"):
            return {}
        calls.append(body)
        return {"message": {"content": "Recebido"}}

    monkeypatch.setattr(engines, "post", local)
    bot = Assistant(replace(cfg, engine="ollama"))
    bot.ask("Moro em Santos")
    bot.ask("Conversa sobre meteorologia", topic="Casa")
    bot.ask("Privado: moro em Paris", topic="Casa")
    bot.ask("E a cidade?", scope="work", topic="Casa")
    assert len(bot.memory.list()) == 2
    assert bot.memory.profile("cidade").endswith("Santos")
    for call in calls[-2:]:
        assert len(call["messages"]) == 2
        assert "Santos" not in str(call) and "meteorologia" not in str(call)
    bot.ask("Fale sobre música", topic="Casa")
    assert "Paris" not in str(calls[-1])
    assert "Santos" not in str(calls[-1])


def test_recall_does_not_web_search(cfg, monkeypatch):
    monkeypatch.setattr("huli.internet.search", lambda *_: pytest.fail("saída indevida"))
    bot = Assistant(cfg)
    bot.ask("guarde: ir à feira")
    assert "feira" in bot.ask("pesquise nas memórias feira")["text"]
    assert "Local" in bot.ask("pesquise nas memórias feira", "work")["text"]
    assert "notas" in bot.ask("pesquise nas notas")["text"]


def test_pin_scope_edit_and_command(cfg, memory):
    bot = Assistant(cfg)
    memory.exchange("secretária azul", "HULI", "Sim", "Sala")
    bot.ask("fixe a memória 1")
    assert "azul" in str(build(cfg, memory, "oi", "Sala", False))
    assert "azul" not in str(build(cfg, memory, "oi", "Outra", False))
    assert "azul" in bot.ask("memórias fixadas", topic="Sala")["text"]
    bot.ask("desfixar memória 1")
    assert not search(memory, "", pinned=True)
    assert "azul" in bot.ask("onde paramos?", topic="Sala")["text"]
    assert "Nota" in bot.ask("guarde isso", topic="Sala")["text"]
    assert memory.items("nota")[0]["text"] == "Sim"


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "topics"),
        ("POST", "history"),
        ("POST", "memories/search"),
        ("PUT", "memories/1/pin"),
    ],
)
def test_protected_routes(request_api, method, path):
    assert request_api(method, "/api/" + path, auth=False, json={}).status_code == 401


def test_chat_search_and_topics_api(request_api):
    call = request_api
    for name in ("Casa", "Reunião"):
        assert call("POST", "/api/chat", json={"text": "bom dia", "topic": name}).is_success
    assert len(call("GET", "/api/topics").json()) == 2
    messages = call("POST", "/api/history", json={"topic": "Casa"}).json()
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert call("PUT", "/api/memories/1/pin", json={"enabled": True}).is_success
    rows = call("POST", "/api/memories/search", json={"query": "bom dia", "pinned": True}).json()
    assert len(rows) == 1 and rows[0]["topic"] == "Casa"
    assert call("POST", "/api/history", json={"topic": "x" * 49}).status_code == 422
    assert call("POST", "/api/memories/search", json={"before": 2**90}).status_code == 422
    call("DELETE", "/api/memories?confirm=APAGAR")
    assert not call("GET", "/api/topics").json()
    assert call("PUT", "/api/memories/1/pin", json={"enabled": True}).status_code == 404


def test_partial_reminder_scope_and_ambiguity(cfg):
    bot = Assistant(cfg)
    assert "Quando" in bot.ask("Me lembre de ligar para o cliente.", topic="Loja")["text"]
    bot.ask("amanhã às 9h", topic="Outro")
    assert not bot.memory.items("lembrete")
    assert "09:00" in bot.ask("amanhã às 9h", topic="Loja")["text"]
    assert "09:15" in bot.ask("adie esse lembrete por 15 minutos", topic="Loja")["text"]
    assert "10:00" in bot.ask("me lembre de confirmar amanhã às 10 horas")["text"]
    bot.ask("me lembre de comprar arroz")
    assert "descartei" in bot.ask("cancelar")["text"]
    bot.ask("às 16h")
    assert len(bot.memory.items("lembrete")) == 2


def test_pending_expiry_and_single_use(cfg, monkeypatch):
    bot = Assistant(cfg)
    bot.ask("me lembre de abastecer")
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(bot.ask, ["daqui a 10 minutos"] * 2))
    assert len(bot.memory.items("lembrete")) == 1
    bot.ask("me lembre de abrir a janela")
    import time

    current = time.monotonic()
    monkeypatch.setattr(time, "monotonic", lambda: current + 301)
    bot.ask("daqui a 10 minutos")
    assert len(bot.memory.items("lembrete")) == 1


def test_private_voice_and_topic_audio(request_api, monkeypatch):
    from huli.voice import LocalVoice

    monkeypatch.setattr(LocalVoice, "listen", lambda *_: "Bom dia")
    for scope in ("private", "local"):
        response = request_api(
            "POST",
            "/api/audio?reply_audio=false&scope=" + scope + "&topic=Voz",
            content=b"voice",
            headers={"Content-Type": "audio/wav"},
        )
        assert response.is_success
    assert len(request_api("POST", "/api/history", json={"topic": "Voz"}).json()) == 2
    assert not request_api("POST", "/api/history", json={}).json()


@pytest.mark.parametrize("review_fails", [False, True])
def test_local_review_one_turn_no_tools(cfg, monkeypatch, review_fails):
    bot = Assistant(replace(cfg, engine="ollama"))
    calls = []

    def fake(url, body, timeout):
        assert url.startswith("http://127.0.0.1")
        if url.endswith("show"):
            return {}
        calls.append(body)
        if len(calls) == 1:
            return {"message": {"content": "rascunho inicial"}}
        assert "tools" not in body
        assert "rascunho inicial" in body["messages"][-1]["content"]
        if review_fails:
            raise engines.TransportError()
        return {"message": {"content": "Texto revisado"}}

    monkeypatch.setattr(engines, "post", fake)
    answer = bot.ask("Escreva uma mensagem ao cliente.")
    assert answer["text"] == ("rascunho inicial" if review_fails else "Texto revisado")
    assert len(calls) == 2
    assert len(bot.memory.list()) == 1 and bot.memory.history()[-1]["content"] == answer["text"]


def test_customer_draft_asks_about_unsupported_assurances():
    messages = [{"role": "user", "content": "Escreva ao cliente que recebeu a caixa amassada."}]
    answer = "O produto está intacto."
    assert check_draft(messages, answer).endswith("?")
    assert (
        check_draft(messages, "Vamos verificar o que ocorreu.") == "Vamos verificar o que ocorreu."
    )
    messages.append({"role": "user", "content": "Já confirmei que o produto está intacto."})
    assert check_draft(messages, answer) == answer
