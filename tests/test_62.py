import hashlib
import io
import json
import wave
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from huli import accounts, desktop, internet, speech
from huli.assistant import Assistant
from huli.brain import engines
from huli.hands import HandError
from huli.routines import stamp
from huli.voice import LocalVoice


def test_project_memory_and_appointments(cfg, monkeypatch):
    bot = Assistant(replace(cfg, engine="ollama"))
    assert "atualizado" in bot.ask("Projeto MEDYNX: validar calendário")["text"]
    bot.ask("Projeto OSSisten: separar chamados")
    bot.ask("Tarefa: publicar MEDYNX")
    bot.ask("Agende amanhã às 18:10 visita técnica")
    assert "visita técnica" in bot.ask("próximos compromissos")["text"]
    answer = bot.ask("resumo do projeto medynx")["text"]
    assert "validar calendário" in answer and "publicar MEDYNX" in answer

    def respond(url, payload, timeout):
        if url.endswith("show"):
            return {}
        system = payload["messages"][0]["content"]
        assert "visita técnica" in system and "validar calendário" in system
        assert "separar chamados" not in system
        return {"message": {"content": "Combinado"}}

    monkeypatch.setattr(engines, "post", respond)
    assert bot.ask("Como conciliar a agenda de amanhã com o MEDYNX?")["text"] == "Combinado"
    bot.memory.delete(1)
    assert "validar calendário" not in Assistant(cfg).ask("projeto MEDYNX")["text"]


def test_apps_preview_and_recheck(cfg, monkeypatch):
    bot = Assistant(cfg)
    catalog = {"Visual Studio Code": ("exe", "Code.exe"), "Spotify": ("start", "Spotify.Test!App")}
    monkeypatch.setattr(desktop, "installed", lambda: catalog)
    calls = []
    monkeypatch.setattr(
        desktop.subprocess, "Popen", lambda args, **opts: calls.append((args, opts))
    )
    assert "Spotify" in bot.ask("listar programas")["text"]
    proposal = bot.ask("abra o VSCode")["hand_proposal"]
    assert not calls and "Code.exe" in proposal["preview"]
    bot.decide_hand(proposal["ticket"], False)
    assert not calls
    proposal = bot.ask("abra o VS Code")["hand_proposal"]
    catalog["Visual Studio Code"] = ("exe", "novo.exe")
    assert "mudou" in bot.decide_hand(proposal["ticket"], True)["text"]
    assert not calls
    ticket = bot.ask("abra Spotify")["hand_proposal"]["ticket"]
    bot.decide_hand(ticket, True)
    assert len(calls) == 1 and calls[0][0][-1].endswith("Spotify.Test!App")
    assert not calls[0][1]["shell"] and "HULI_TOKEN" not in calls[0][1]["env"]
    with pytest.raises(ValueError):
        bot.decide_hand(ticket, True)


def test_organize_and_rename(cfg):
    bot = Assistant(cfg)
    root = cfg.workspace
    root.mkdir()
    for name in ["a.pdf", "imagem.jpg", "programa.exe", ".env", "banco.db"]:
        (root / name).write_text("teste")
    proposal = bot.ask("Organize os arquivos")["hand_proposal"]
    assert not (root / "Documentos").exists() and "programa.exe" not in proposal["preview"]
    bot.decide_hand(proposal["ticket"], True)
    assert (root / "Imagens/imagem.jpg").is_file()
    ticket = bot.ask("Mova o arquivo Documentos/a.pdf para relatórios/b.pdf")["hand_proposal"][
        "ticket"
    ]
    bot.decide_hand(ticket, True)
    assert (root / "relatórios/b.pdf").read_text() == "teste"
    assert (root / ".env").exists() and (root / "banco.db").exists()


def test_move_never_replaces_a_file(cfg):
    root = cfg.workspace
    root.mkdir()
    bot = Assistant(cfg)
    (root / "a.txt").write_text("anterior")
    proposal = bot.ask("renomeie a.txt para b.txt")["hand_proposal"]
    (root / "b.txt").write_text("posterior")
    bot.decide_hand(proposal["ticket"], True)
    assert (root / "b.txt").read_text() == "posterior" and (root / "a.txt").is_file()
    assert "hand_proposal" not in bot.ask("mova a.txt para ../fora.txt")


def test_organization_rollback(cfg):
    root = cfg.workspace
    root.mkdir()
    bot = Assistant(cfg)
    (root / "a.pdf").write_text("A")
    (root / "b.pdf").write_text("B")
    ticket = bot.ask("organize os arquivos")["hand_proposal"]["ticket"]
    (root / "b.pdf").write_text("B mudou")
    assert "cancelada" in bot.decide_hand(ticket, True)["text"]
    assert (root / "a.pdf").is_file() and not (root / "Documentos/a.pdf").exists()


@pytest.mark.parametrize("route", ["central", "transcribe", "monitors"])
def test_protected_routes(request_api, route):
    assert request_api("GET", "/api/" + route, auth=False).status_code == 401


def test_monitors_persist_status_and_pause(cfg, api, request_api, monkeypatch):
    data = {"label": "OSSisten", "url": "https://example.org", "expected": "Entrar", "minutes": 5}
    assert request_api("PUT", "/api/monitors", json=data).is_success
    results = iter([("HTTP 200", "Entrar"), ("HTTP 200", "Indisponível"), ("HTTP 503", "")])
    monkeypatch.setattr(internet, "inspect", lambda url: next(results))
    bot = api.state.assistant
    assert "confirmado" in bot.ask("OSSisten está no ar?")["text"]
    assert "ausente" in bot.ask("status OSSisten")["text"]
    assert "503" in bot.ask("status OSSisten")["text"]
    row = request_api("GET", "/api/central").json()["systems"][1]
    assert row["samples"] == 3 and row["good"] == 1 and len(row["history"]) == 3
    assert bot.due()
    bot.ask("parar monitor " + str(row["id"]))
    assert "pausado" in Assistant(cfg).ask("status OSSisten")["text"]


def test_monitor_rejects_invalid_settings(request_api):
    body = {"label": "MEDYNX", "url": "http://example.org", "minutes": 10}
    assert request_api("PUT", "/api/monitors", json=body).status_code == 400
    body.update(url="https://example.org", minutes=2)
    assert request_api("PUT", "/api/monitors", json=body).status_code == 400


@pytest.fixture
def whatsapp(cfg):
    return replace(
        cfg,
        wa_token="somente-teste",
        wa_phone="123",
        wa_template="aviso_huli",
        wa_dest="5511999999999",
    )


def test_grant_and_revoke(whatsapp, monkeypatch):
    bot = Assistant(whatsapp)
    sent = []
    monkeypatch.setattr(
        accounts, "request", lambda url, key, data: sent.append(data) or {"messages": [{"id": "1"}]}
    )
    now = datetime.now(UTC)
    bot.memory.add_item("lembrete", "anterior", stamp(now - timedelta(days=1)))
    assert "hand_proposal" not in bot.ask("ativar alertas WhatsApp", "private")
    ticket = bot.ask("ativar alertas WhatsApp")["hand_proposal"]["ticket"]
    bot.decide_hand(ticket, False)
    bot.connections.jobs.tick(now)
    assert not sent
    ticket = bot.ask("ativar alertas WhatsApp")["hand_proposal"]["ticket"]
    bot.decide_hand(ticket, True)
    bot.connections.jobs.tick(now + timedelta(seconds=5))
    assert not sent
    for i in range(2):
        bot.memory.add_item("lembrete", "detalhe privado", stamp(now + timedelta(minutes=1)))
    bot.connections.jobs.tick(now + timedelta(minutes=2))
    Assistant(whatsapp).connections.jobs.tick(now + timedelta(minutes=20))
    assert len(sent) == 1 and sent[0]["template"]["name"] == "aviso_huli"
    assert "privado" not in str(sent)
    bot.ask("desativar alertas WhatsApp")
    bot.memory.add_item("aviso", "novo", stamp(now + timedelta(hours=1)))
    bot.connections.jobs.tick(now + timedelta(hours=2))
    assert len(sent) == 1


def test_failed_delivery_and_number_change(whatsapp, monkeypatch):
    bot = Assistant(whatsapp)
    alerts = bot.connections.jobs.alerts
    alerts.enable()
    now = datetime.now(UTC)
    calls = []

    def unavailable():
        calls.append(1)
        raise HandError("offline")

    monkeypatch.setattr(alerts.accounts, "whatsapp_template", unavailable)
    bot.memory.add_item("aviso", "teste", stamp(now))
    alerts.deliver(now)
    alerts.deliver(now + timedelta(minutes=15))
    assert len(calls) == 1 and alerts.status()["last"]["state"] == "sem confirmação"
    other = Assistant(replace(whatsapp, wa_dest="5511988888888"))
    assert not other.connections.jobs.alerts.status()["enabled"]


def wav():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(bytes(16000))
    return stream.getvalue()


def test_transcribe_does_not_execute(api, request_api, monkeypatch):
    monkeypatch.setattr(LocalVoice, "listen", lambda self, data: "Huli, tarefa: teste")
    headers = {"Content-Type": "audio/wav"}
    response = request_api("POST", "/api/transcribe", content=wav(), headers=headers)
    assert response.json()["transcript"] == "Huli, tarefa: teste"
    assert not api.state.assistant.memory.items("tarefa")
    assert not api.state.assistant.memory.list()
    assert (
        request_api("POST", "/api/transcribe", content=b"erro", headers=headers).status_code == 503
    )


def test_profile_consent_and_revocation(cfg, tmp_path, monkeypatch):
    path = tmp_path / "perfis.json"
    sample = tmp_path / "voz.wav"
    sample.write_bytes(wav())
    record = {"wav": "voz.wav", "sha256": hashlib.sha256(wav()).hexdigest(), "consent": True}
    path.write_text(json.dumps({"A": record, "B": dict(record, consent=False)}))
    cfg = replace(cfg, profiles=str(path))
    monkeypatch.setattr(LocalVoice, "can_speak", True)
    assert list(speech.profiles(cfg)) == ["A"]
    sample.write_bytes(b"mudou")
    assert not speech.profiles(cfg)


def test_no_unregistered_profile(request_api):
    assert (
        request_api("POST", "/api/speech", json={"profile": "ausente", "text": "teste"}).status_code
        == 409
    )
