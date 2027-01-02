import base64
import logging

import pytest


@pytest.mark.parametrize("path", ["health", "usage", "memories", "reminders/due"])
def test_auth(request_api, path):
    assert request_api("GET", "/api/" + path, auth=False).status_code == 401
    assert request_api("GET", "/api/" + path).status_code == 200


def test_shared_memory_and_logs(request_api, caplog):
    call = request_api
    caplog.set_level(logging.INFO, logger="huli")
    assert call("GET", "/", auth=False).status_code == 200
    response = call("POST", "/api/chat", json={"text": "Guarde: amostra sigilosa"})
    assert response.status_code == 200
    proposal = response.json()["hand_proposal"]
    assert not call("GET", "/api/memories").json()
    assert "amostra sigilosa" in proposal["preview"]
    assert call(
        "POST", "/api/hands/decision", json={"ticket": proposal["ticket"], "action": "approve"}
    ).is_success
    assert "amostra sigilosa" not in caplog.text and "memória" in caplog.text
    path = "/api/memories/1"
    assert call("PATCH", path, json={"text": "alterada"}).is_success
    assert call("GET", "/api/memories").json()[0]["text"] == "alterada"
    assert call("DELETE", path).is_success
    assert call("DELETE", path).status_code == 404
    call("POST", "/api/chat", json={"text": "Oi"})
    assert len(call("GET", "/api/memories").json()) == 1
    assert call("DELETE", "/api/memories").status_code == 422
    assert call("DELETE", "/api/memories?confirm=APAGAR").json()["deleted"] == 1
    assert not call("GET", "/api/memories").json()


def test_invalid_requests(request_api):
    for body in [{"text": "   "}, {"text": "oi", "scope": "qualquer"}, {"text": "x" * 16001}]:
        assert request_api("POST", "/api/chat", json=body).status_code == 422
    assert request_api("POST", "/api/chat", content=b"x" * 130000).status_code == 413
    assert request_api("POST", "/api/audio", content=b"abc").status_code == 415
    assert (
        request_api(
            "POST",
            "/api/decision",
            json={
                "action": "public_work_confirmed",
                "ticket": "a" * 25,
            },
        ).status_code
        == 409
    )


def test_audio_and_speech(request_api, monkeypatch):
    from huli.voice import LocalVoice

    monkeypatch.setattr(LocalVoice, "listen", lambda self, audio: "calcule 6 * 7")
    monkeypatch.setattr(LocalVoice, "speak", lambda self, text: b"RIFF" + text.encode())
    result = request_api(
        "POST", "/api/audio", content=b"audio", headers={"Content-Type": "audio/webm"}
    ).json()
    assert result["text"] == "Resultado: 42"
    assert base64.b64decode(result["audio_wav"]) == b"RIFFResultado: 42"
    assert not request_api("GET", "/api/memories").json()
    audio = request_api("POST", "/api/speech", json={"text": "teste"})
    assert audio.headers["content-type"] == "audio/wav"
    assert audio.content == b"RIFFteste"


def test_audio_failure_preserves_result(request_api, monkeypatch):
    from huli.voice import LocalVoice, VoiceError

    def fail(*args):
        raise VoiceError("Sem sintetizador.")

    monkeypatch.setattr(LocalVoice, "speak", fail)
    result = request_api("POST", "/api/chat", json={"text": "tarefa: revisar", "audio": True})
    assert result.json()["audio_warning"] == "Sem sintetizador."
    proposal = result.json()["hand_proposal"]
    assert "revisar" in proposal["preview"]
    decided = request_api(
        "POST", "/api/hands/decision", json={"ticket": proposal["ticket"], "action": "approve"}
    )
    assert "criada" in decided.json()["text"]
    assert request_api("POST", "/api/speech", json={"text": "oi"}).status_code == 503


def test_voice_history_and_no_cloud(request_api, monkeypatch):
    from huli.voice import LocalVoice

    monkeypatch.setattr(LocalVoice, "listen", lambda self, audio: "bom dia")

    def ask(mode):
        return request_api(
            "POST",
            "/api/audio?reply_audio=false&scope=" + mode,
            content=b"amostra",
            headers={"Content-Type": "audio/wav"},
        )

    assert ask("private").is_success
    assert not request_api("GET", "/api/memories").json()
    assert ask("local").is_success
    assert "bom dia" in request_api("GET", "/api/memories").json()[0]["text"]
    assert ask("work").status_code == 422


def test_http_decision_and_accounting(request_api, api, cfg, monkeypatch):
    from dataclasses import replace
    from decimal import Decimal

    from huli.brain import engines
    from huli.brain.router import Router

    bot = api.state.assistant
    bot.brain = Router(
        replace(
            cfg,
            engine="ollama",
            cloud_key="somente-teste",
            cloud_enabled=True,
            monthly=Decimal(1),
            input_rate=Decimal(1),
            output_rate=Decimal(2),
        ),
        bot.memory,
    )
    sent = []

    def response(url, body, *args):
        sent.append(body["input"])
        return {
            "output": [{"content": [{"type": "output_text", "text": "resultado"}]}],
            "usage": {"input_tokens": 50, "output_tokens": 100},
        }

    monkeypatch.setattr(engines, "post", response)
    review = request_api(
        "POST",
        "/api/chat",
        json={
            "text": "openai: teste de lógica",
            "scope": "work",
        },
    ).json()["proposal"]
    assert not sent
    decision = {"ticket": review["ticket"], "action": "public_work_confirmed"}
    assert request_api("POST", "/api/decision", json=decision).json()["text"] == "resultado"
    assert request_api("POST", "/api/decision", json=decision).status_code == 409
    assert sent == ["teste de lógica"]
    assert request_api("GET", "/api/usage").json()["measured_usd"] == 0.00025
