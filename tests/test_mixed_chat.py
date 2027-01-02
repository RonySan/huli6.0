"""Perfil e conversa no mesmo turno, inclusive durante falhas do modelo local."""

import io
from dataclasses import replace
from urllib.error import URLError

import pytest

from huli.assistant import Assistant
from huli.brain import engines, transport
from huli.brain.transport import TransportError

FIRST = "Vou visitar a família, alias grava ai em o nome da minha esposa e bia"
SECOND = (
    "Teremos uma festa na casa da minha sogra, grave isso tambem minha sogra "
    "se chama rosa ta bom? . precisamos leva rum prato, o que voce recomenda ?"
)


def test_combined_turn_survives_outage_and_restart(cfg, monkeypatch):
    chats = []

    def fake(url, payload, timeout):
        if url.endswith("/show"):
            return {}
        assert payload["stream"] and "tools" not in payload
        chats.append(payload["messages"])
        if len(chats) == 1:
            return {"message": {"content": "Que bom! Como será a visita?"}}
        assert bot.memory.profile("sogra") == "Minha sogra: Rosa"
        raise TransportError(reason="timeout")

    monkeypatch.setattr(engines, "post", fake)
    bot = Assistant(replace(cfg, engine="ollama"))
    assert "Bia" in bot.ask(FIRST)["text"]
    reply = bot.ask(SECOND)
    assert reply["source"] == "regras"
    assert all(word in reply["text"] for word in ["Rosa", "farofa", "demorou"])
    assert "ollama serve" not in reply["text"]
    assert "grave" not in chats[1][-1]["content"]
    assert "festa" in chats[1][-1]["content"] and "recomenda" in chats[1][-1]["content"]
    assert "Rosa" in chats[1][0]["content"] and len(chats[1]) == 4
    rows = bot.memory.list(kind="fato")
    bot.ask(SECOND)
    assert bot.memory.list(kind="fato") == rows and len(rows) == 2
    assert len(bot.memory.history()) == 2
    assert "grava" not in str(bot.memory.history())
    other = Assistant(cfg)
    names = other.ask("Como se chamam minha esposa e minha sogra?")
    assert names["source"] == "memória" and "Bia" in names["text"] and "Rosa" in names["text"]
    other.ask("Corrigindo, minha sogra se chama Clara.")
    assert other.memory.profile("sogra") == "Minha sogra: Clara"
    assert other.memory.list(query="Clara")[0]["id"] == next(
        r["id"] for r in rows if "Rosa" in r["text"]
    )
    assert "Clara" in bot.ask("Qual é o nome da minha sogra?")["text"]


def test_save_both_names_and_answer_question_over_http(request_api):
    text = "Grave que minha esposa se chama Ana e minha sogra se chama Lia. Que prato levo para a festa?"
    proposal = request_api("POST", "/api/chat", json={"text": text}).json()["hand_proposal"]
    assert "Ana" in proposal["preview"] and "Lia" in proposal["preview"]
    answer = request_api(
        "POST", "/api/hands/decision", json={"ticket": proposal["ticket"], "action": "approve"}
    ).json()
    assert all(word in answer["text"] for word in ["Ana", "Lia", "farofa"])
    facts = request_api("POST", "/api/memories/search", json={"kind": "fato"}).json()
    assert {row["text"] for row in facts} == {"Minha esposa: Ana", "Minha sogra: Lia"}


def test_speech_with_missing_punctuation(cfg):
    bot = Assistant(cfg)
    bot.ask("vou jantar com a família aliás grava aí, o nome da minha esposa é ana clara")
    assert bot.memory.profile("esposa") == "Minha esposa: Ana Clara"
    result = bot.ask(
        "grave isso também minha sogra se chama rosa tá bom precisamos levar uma sobremesa"
    )
    assert "Rosa" in result["text"] and "frutas" in result["text"]


def test_local_only_and_no_action_from_remainder(cfg, monkeypatch):
    calls = []

    def fake(url, payload, timeout):
        assert url.startswith("http://127.0.0.1:")
        if url.endswith("/show"):
            return {}
        calls.append(payload)
        return {"message": {"content": "Entendido."}}

    monkeypatch.setattr(engines, "post", fake)
    bot = Assistant(replace(cfg, engine="ollama"))
    bot.ask(SECOND, scope="private")
    bot.ask(FIRST, scope="work")
    assert not bot.memory.list()
    reply = bot.ask("Grave que meu pai se chama Joel. Crie o arquivo teste.txt com Oi")
    assert "hand_proposal" not in reply and "tools" not in calls[-1]
    assert not (cfg.workspace / "teste.txt").exists()
    assert "Joel" in bot.ask("Como se chama meu pai?")["text"]


def test_do_not_infer_names_from_ambiguous_text(cfg):
    bot = Assistant(cfg)
    for text in (
        "Minha sogra se chama Vera?",
        "Se minha sogra se chama Vera, qual é o nome da minha esposa?",
        "Não grave que minha esposa se chama Bia",
        "Minha esposa se chama Bia, não guarde isso",
        "Minha esposa se chama Bia e minha sogra se chama Vera?",
        "Anote: vou dizer, grave que minha sogra se chama Vera.",
        "Traduza a frase, grave que minha sogra se chama Vera.",
        "Ela disse: “amanhã, grave que minha sogra se chama Vera.”",
        "Grave que minha sogra se chama Lia e minha sogra se chama Ana.",
    ):
        bot.ask(text)
        assert not bot.memory.list(kind="fato"), text


def test_diagnostic_isolated(cfg, monkeypatch):
    bot = Assistant(replace(cfg, engine="ollama"))
    bot.ask("Minha mãe se chama Lea")

    def fake(url, payload, timeout):
        if url.endswith("/show"):
            return {}
        assert len(payload["messages"]) == 1 and "Lea" not in str(payload)
        assert "tools" not in payload and payload["options"]["num_predict"] <= 16
        return {"message": {"content": "OK"}}

    monkeypatch.setattr(engines, "post", fake)
    assert cfg.model in bot.ask("diagnóstico ollama")["text"]
    assert not bot.memory.history()
    assert "Lea" in bot.ask("Como se chama minha mae?")["text"]


class Opener:
    def __init__(self, data):
        self.data = data

    def open(self, request, timeout):
        if isinstance(self.data, Exception):
            raise self.data
        return io.BytesIO(self.data)


def test_stream_assembly(monkeypatch):
    data = (
        '{"message":{"content":"Olá"},"done":false}\n\n'
        '{"message":{"content":"!"},"done":false}\n'
        '{"done":true,"done_reason":"length"}\n'
    )
    monkeypatch.setattr(transport, "build_opener", lambda *_: Opener(data.encode()))
    result = transport.post("http://127.0.0.1/api/chat", {"stream": True}, 10)
    assert result["message"]["content"] == "Olá!" and result["done_reason"] == "length"


def test_stream_expires_without_saving_partial_text(monkeypatch):
    clock = iter((1, 2, 302))
    monkeypatch.setattr(transport, "monotonic", lambda: next(clock))
    with pytest.raises(TransportError) as exc:
        transport._read_chat(io.BytesIO(b'{"message":{"content":"oi"}}\n{"done":true}\n'))
    assert exc.value.reason == "deadline"


@pytest.mark.parametrize(
    "data,reason",
    [
        (b'{"message":{"content":"incompleto"},"done":false}\n', "interrupted"),
        (b'{"message":{"content":"ok"}}\n{"error":"falha"}\n', "model"),
        (b"{bad response}", "invalid"),
        (b'{"done":true,"message":{"content":3}}', "invalid"),
        (TimeoutError(), "timeout"),
        (URLError(TimeoutError()), "timeout"),
        (URLError(ConnectionRefusedError()), "connection"),
    ],
)
def test_stream_failure(monkeypatch, data, reason):
    monkeypatch.setattr(transport, "build_opener", lambda *_: Opener(data))
    with pytest.raises(TransportError) as error:
        transport.post("http://127.0.0.1/api/chat", {"stream": True}, 10)
    assert error.value.reason == reason


@pytest.mark.parametrize(
    "failure,explanation",
    [
        (TransportError(503), "HTTP 503"),
        (TransportError(404), "ollama pull"),
        (TransportError(reason="invalid"), "dados inválidos"),
        (TransportError(reason="interrupted"), "interrompida"),
        (TransportError(reason="deadline"), "cinco minutos"),
    ],
)
def test_diagnostic_explains_failure(cfg, monkeypatch, failure, explanation):
    def fail(*_):
        raise failure

    monkeypatch.setattr(engines, "post", fail)
    bot = Assistant(replace(cfg, engine="ollama"))
    assert explanation in bot.ask("diagnostico ollama")["text"]
    assert not bot.memory.history()
