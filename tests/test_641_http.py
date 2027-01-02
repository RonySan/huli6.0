"""HTTP local real para interrupções. Não é preciso baixar um modelo para executar a suíte."""

import asyncio
import json
import logging
import secrets
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from huli import sessions
from huli.api import create_app
from huli.brain import engines
from huli.brain.transport import TransportError


def test_sessao_recarregamento_saida_e_validade(api, cfg, monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api), base_url="https://localhost"
        ) as client:
            bearer = {"Authorization": "Bearer " + cfg.token}
            assert (await client.post("/api/session", json={})).status_code == 401
            login = await client.post("/api/session", headers=bearer, json={})
            flags = login.headers["set-cookie"].lower()
            assert all(x in flags for x in ("httponly", "samesite=strict", "secure", "path=/api"))
            assert cfg.token not in str(login.headers) and cfg.token not in login.text
            cookie = client.cookies.get(sessions.COOKIE)
            proof = {sessions.HEADER: login.json()["proof"]}
            assert (await client.get("/api/health")).status_code == 401
            for _ in range(2):
                page = await client.get("/")
                assert cfg.token not in page.text and cfg.token not in str(page.url)
                assert (await client.get("/api/health", headers=proof)).is_success
            assert (
                await client.get("/api/health", headers={**proof, "Sec-Fetch-Site": "cross-site"})
            ).status_code == 401
            assert (await client.post("/api/session", headers=proof, json={})).status_code == 401
            assert (await client.delete("/api/session", headers=proof)).is_success
            replay = {**proof, "Cookie": sessions.COOKIE + "=" + cookie}
            assert (await client.get("/api/health", headers=replay)).status_code == 401
            second = await client.post("/api/session", headers=bearer, json={})
            later = sessions.monotonic() + sessions.LIFETIME + 1
            monkeypatch.setattr(sessions, "monotonic", lambda: later)
            assert (
                await client.get("/api/health", headers={sessions.HEADER: second.json()["proof"]})
            ).status_code == 401
            assert all(
                secret not in caplog.text for secret in (cfg.token, cookie, proof[sessions.HEADER])
            )

    asyncio.run(check())


def test_sessao_com_https_terminando_no_proxy_local(api, cfg):
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=api), base_url="http://huli.example.org"
        ) as client:
            bearer = {"Authorization": "Bearer " + cfg.token}
            for origin in ["http://huli.example.org", "https://outra.example.org"]:
                denied = await client.post(
                    "/api/session", headers={**bearer, "Origin": origin}, json={}
                )
                assert denied.status_code == 400
            response = await client.post(
                "/api/session", headers={**bearer, "Origin": "https://huli.example.org"}, json={}
            )
            assert "secure" in response.headers["set-cookie"].lower()

    asyncio.run(check())


@pytest.mark.parametrize("partial", [False, True])
def test_cancelamento_fecha_conexao_e_libera_modelo(cfg, partial):
    started = threading.Event()
    closed = threading.Event()
    calls = []

    class Local(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.connection.settimeout(8)
            self.rfile.read(int(self.headers["Content-Length"]))
            if self.path == "/api/show":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")
                return
            calls.append(self.path)
            if len(calls) == 1:
                if partial:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"message":{"content":"Primeiro bloco"}}\n')
                    self.wfile.flush()
                started.set()
                if self.rfile.read(1) == b"":
                    closed.set()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"message":{"content":"Segundo pedido"},"done":true}\n')

    with ThreadingHTTPServer(("127.0.0.1", 0), Local) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        app = create_app(
            replace(cfg, engine="ollama", ollama_port=server.server_port, ollama_timeout=8)
        )

        async def check():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://127.0.0.1",
                headers={"Authorization": "Bearer " + cfg.token},
            ) as client:
                ident = secrets.token_hex(16)
                url = "/api/chat?stream=true"
                task = asyncio.create_task(
                    client.post(url, json={"text": "Sugira um passeio", "request_id": ident})
                )
                assert await asyncio.to_thread(started.wait, 3)
                await asyncio.sleep(0.12)
                wrong = await client.post(
                    "/api/chat/cancel", json={"request_id": secrets.token_hex(16)}
                )
                assert not wrong.json()["cancelled"]
                cancel = await client.post("/api/chat/cancel", json={"request_id": ident})
                assert cancel.json()["cancelled"] and await asyncio.to_thread(closed.wait, 2)
                frames = [
                    json.loads(line) for line in (await asyncio.wait_for(task, 3)).iter_lines()
                ]
                assert "cancelada" in frames[-1]["error"]
                if partial:
                    assert {"delta": "Primeiro bloco"} in frames
                assert not app.state.assistant.memory.history()
                next_reply = await client.post(url, json={"text": "Uma alternativa?"})
                assert "Segundo pedido" in next_reply.text
                assert len(app.state.assistant.memory.history()) == 2

        try:
            asyncio.run(check())
        finally:
            server.shutdown()
            worker.join(3)


def test_modelo_parado_e_consulta_imediata(cfg, monkeypatch):
    def offline(*args, **kwargs):
        raise TransportError()

    monkeypatch.setattr(engines, "post", offline)
    bot = create_app(replace(cfg, engine="ollama")).state.assistant
    msg = bot.request("Sugira um lanche")
    assert "conectar ao Ollama" in msg["text"] and "tarefas" in msg["text"]
    assert not bot.memory.history()
    assert bot.request("Que dia é hoje e que horas são?")["source"] == "relógio"


@pytest.mark.parametrize("prompt", ["E de lanche?", "O que é um teste de código?"])
def test_contexto_curto_por_assunto_e_configuracao(cfg, monkeypatch, prompt):
    bot = create_app(replace(cfg, engine="ollama")).state.assistant
    bot.memory.exchange("segredo de outra sala", "HULI", "oculto", "Outra")
    for i in range(12):
        bot.memory.exchange(
            "visita " + str(i) + " caminhada" * 40, "HULI", "levar água " * 50, "Passeio"
        )

    def fake(url, payload, timeout, *, on_delta=None):
        if url.endswith("/show"):
            return {}
        messages = payload["messages"]
        assert "visita 11" in str(messages) and "segredo" not in str(messages)
        assert sum(len(m["content"]) for m in messages) < 2100
        assert payload["options"]["num_ctx"] == 4096
        assert payload["stream"] and not payload["think"] and "tools" not in payload
        on_delta("Café")
        return {"message": {"content": "Café"}}

    monkeypatch.setattr(engines, "post", fake)
    seen = []
    answer = bot.request(prompt, topic="Passeio", on_delta=seen.append)
    assert seen == ["Café"] and answer["text"] == "Café"


def test_pedido_por_audio_tambem_espera_aprovacao(request_api, api, monkeypatch):
    from huli.voice import LocalVoice

    monkeypatch.setattr(LocalVoice, "listen", lambda self, audio: "Tarefa: conferir conta")
    bot = api.state.assistant
    reply = request_api(
        "POST",
        "/api/audio?reply_audio=false&scope=local",
        content=b"audio",
        headers={"Content-Type": "audio/webm"},
    ).json()
    ticket = reply["hand_proposal"]["ticket"]
    assert not bot.memory.items("tarefa")
    result = request_api(
        "POST", "/api/hands/decision", json={"action": "approve", "ticket": ticket}
    )
    assert "criada" in result.json()["text"] and len(bot.memory.items("tarefa")) == 1
    assert (
        request_api(
            "POST", "/api/hands/decision", json={"action": "approve", "ticket": ticket}
        ).status_code
        == 409
    )
