"""Servidor HTTP de um único proprietário, com autenticação antes de ler o corpo."""

import asyncio
import base64
import json
import logging
import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi import Path as RoutePath
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StringConstraints
from starlette.concurrency import run_in_threadpool

from . import changes, whatsapp
from .assistant import Assistant
from .brain import transport
from .dialogue import name_for
from .hands import HandError
from .sessions import Sessions, secure_origin
from .skills.router import ACTIONS
from .speech import Listener, profiles
from .voice import LocalVoice, Voice, VoiceError

WEB = Path(__file__).parent / "web"
log = logging.getLogger("huli")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16000)]
Ident = Annotated[int, RoutePath(gt=0, le=2**63 - 1)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Text


class Speech(Body):
    profile: Annotated[str, StringConstraints(max_length=40)] = ""


class Monitor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: Literal["MEDYNX", "OSSisten"]
    url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]
    expected: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    minutes: int = 15


TopicName = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=48, pattern=r"^[^\x00-\x1f]*$")
]


class Topic(BaseModel):
    topic: TopicName = ""


class MemorySearch(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    kind: Literal["fato", "preferência", "projeto", "conversa"] | None = None
    pinned: bool = False
    before: int | None = None


class Pin(BaseModel):
    enabled: bool


RequestId = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]


class Cancel(BaseModel):
    request_id: RequestId


class Message(Body):
    scope: Literal["local", "private", "work"] = "local"
    topic: TopicName = ""
    audio: bool = False
    request_id: RequestId | None = None


class Decision(BaseModel):
    ticket: Annotated[str, StringConstraints(min_length=16, max_length=80)]
    action: Literal["cancel", "local", "public_work_confirmed"]


class HandDecision(BaseModel):
    ticket: Annotated[str, StringConstraints(min_length=16, max_length=80)]
    action: Literal["approve", "refuse"]


def error(code, detail):
    return JSONResponse({"detail": detail}, status_code=code, headers={"Cache-Control": "no-store"})


def create_app(cfg, voice: Voice | None = None):
    assistant = Assistant(cfg)
    jobs = assistant.connections.jobs

    @asynccontextmanager
    async def lifespan(app):
        jobs.stop.clear()
        worker = threading.Thread(target=jobs.run, name="huli-rotinas", daemon=True)
        worker.start()
        try:
            yield
        finally:
            jobs.stop.set()
            await run_in_threadpool(worker.join, 3)

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    whatsapp.register(app, cfg, assistant.memory)
    memory = assistant.memory
    voice = voice or LocalVoice(cfg)
    listener = Listener(cfg, voice)
    synthesis = threading.BoundedSemaphore(1)
    app.state.assistant = assistant
    sessions = Sessions()
    generations = {}

    @app.middleware("http")
    async def protect(request: Request, call_next):
        path = request.url.path
        if path == "/api" or path.startswith("/api/"):
            key = request.headers.get("authorization", "").encode()
            bearer = secrets.compare_digest(key, ("Bearer " + cfg.token).encode())
            login = path == "/api/session" and request.method == "POST"
            if not bearer and (login or key or not sessions.valid(request)):
                log.warning("acao=autenticacao_recusada")
                return error(401, "Token inválido ou ausente.")
            if request.method in ("POST", "PATCH", "PUT"):
                size = request.headers.get("content-length", "")
                limit = 6_000_000 if path in ("/api/audio", "/api/transcribe") else 128_000
                if not size.isascii() or not size.isdigit() or len(size) > 10:
                    return error(411, "Informe o tamanho da requisição.")
                if int(size) > limit:
                    return error(413, "Requisição grande demais.")
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; "
            "object-src 'none'; base-uri 'none'; form-action 'self'"
        )
        route = request.scope.get("route")
        if (
            route
            and path.startswith("/api/")
            and path not in ("/api/reminders/due", "/api/hands/pending")
        ):
            log.info("http=%s rota=%s status=%s", request.method, route.path, response.status_code)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(422, "Verifique campos, tamanho do texto e identificadores.")

    @app.exception_handler(VoiceError)
    async def voice_unavailable(request, exc):
        return error(503, str(exc))

    @app.exception_handler(changes.Unverified)
    async def unverified(request, exc):
        return error(409, str(exc))

    @app.post("/api/session")
    def login(request: Request, response: Response):
        if not secure_origin(request) and request.url.hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise HTTPException(400, "Use HTTPS ou acesso local para manter a sessão.")
        return sessions.create(request, response)

    @app.delete("/api/session")
    def logout(request: Request, response: Response):
        sessions.revoke(request, response)
        return {"ok": True}

    @app.get("/")
    def page():
        return FileResponse(WEB / "index.html")

    @app.get("/api/health")
    def health():
        with memory.connect() as db:
            db.execute("SELECT id FROM memory LIMIT 1")
        return {
            "ok": True,
            "name": cfg.name,
            "wake_aliases": cfg.wake_aliases,
            "user": name_for(memory, cfg.user),
            "engine": cfg.engine,
            "voice": cfg.voice,
            "listen": voice.can_listen,
            "speak": voice.can_speak,
            "cloud": cfg.cloud_enabled and cfg.engine != "rules",
            "hands": True,
            "version": "6.4.1",
            "continuous": listener.ready,
            "profiles": list(profiles(cfg)),
            "internet": cfg.internet,
            "server_tts": bool(cfg.piper_model or cfg.voice_sample),
        }

    def with_audio(result):
        # Uma falha de síntese jamais repete um comando já gravado.
        try:
            if len(result["text"]) > 2000:
                raise VoiceError("Resposta extensa. Use a leitura do navegador por trechos.")
            audio = voice.speak(result["text"])
            result["audio_wav"] = base64.b64encode(audio).decode("ascii")
        except VoiceError as exc:
            result["audio_warning"] = str(exc)
        return result

    def answer(body, on_delta=None):
        result = assistant.request(body.text, body.scope, body.topic, on_delta=on_delta)
        return with_audio(result) if body.audio else result

    async def events(body):
        # Cada pedido tem sua própria fila. Um fragmento jamais vira outro comando.
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        finished = threading.Event()
        generation = transport.Generation()
        if body.request_id:
            if body.request_id in generations:
                yield json.dumps({"error": "Pedido já em andamento."}) + "\n"
                return
            generations[body.request_id] = generation

        def receive(text):
            if not finished.is_set():
                loop.call_soon_threadsafe(queue.put_nowait, {"delta": text})

        async def produce():
            token = transport.current.set(generation)
            try:
                result = await run_in_threadpool(answer, body, receive)
                generation.finish()
                queue.put_nowait({"result": result})
            except transport.Cancelled:
                queue.put_nowait({"error": "Resposta cancelada."})
            except Exception:
                log.error("acao=chat_interrompido")
                queue.put_nowait(
                    {"error": "Falha no atendimento. Confira o resultado antes de repetir."}
                )
            finally:
                transport.current.reset(token)

        task = asyncio.create_task(produce())
        try:
            if body.request_id:
                yield '{"waiting":true}\n'
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=5)
                except TimeoutError:
                    event = {"waiting": True}
                yield json.dumps(event, ensure_ascii=False) + "\n"
                if "delta" not in event and "waiting" not in event:
                    break
        finally:
            finished.set()
            generation.cancel()
            generations.pop(body.request_id, None)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    @app.post("/api/chat")
    def chat(body: Message, stream: bool = False):
        if stream:
            return StreamingResponse(
                events(body), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"}
            )
        return answer(body)

    @app.post("/api/chat/cancel")
    async def cancel(body: Cancel):
        generation = generations.get(body.request_id)
        return {"cancelled": bool(generation and generation.cancel())}

    @app.get("/api/actions")
    def actions():
        return ACTIONS

    @app.get("/api/topics")
    def topics():
        return memory.topics()

    @app.post("/api/history")
    def history(body: Topic):
        return memory.history(topic=body.topic, budget=64000, exchanges=20, display=True)

    @app.post("/api/decision")
    def decision(body: Decision):
        try:
            return assistant.confirm(body.ticket, body.action)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/hands/pending")
    def hands_pending():
        return assistant.hands.pending_list()

    @app.post("/api/hands/decision")
    def hands_decision(body: HandDecision):
        try:
            return assistant.decide_hand(body.ticket, body.action == "approve")
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

    @app.get("/api/central")
    def central():
        return jobs.panel()

    @app.put("/api/monitors")
    def configure_monitor(body: Monitor):
        try:
            jobs.configure(body.label, body.url, body.expected, body.minutes)
            return jobs.panel()
        except HandError as exc:
            raise HTTPException(400, str(exc)) from None

    @app.post("/api/transcribe")
    async def transcribe(request: Request, interrupt: bool = False):
        if request.headers.get("content-type", "").split(";")[0] != "audio/wav":
            raise HTTPException(415, "Envie um trecho WAV.")
        data = await request.body()
        if len(data) > 1_000_000:
            raise HTTPException(413, "Trecho acima de 30 segundos.")
        # Acordar pelo nome é uma decisão do cliente. O áudio nunca aciona uma skill aqui.
        return {
            "transcript": await run_in_threadpool(listener.transcribe, data, interrupt=interrupt)
        }

    @app.post("/api/audio")
    async def listen(
        request: Request,
        reply_audio: bool = True,
        scope: Literal["private", "local"] = "private",
        topic: TopicName = "",
    ):
        if request.headers.get("content-type", "").split(";")[0] not in {
            "audio/wav",
            "audio/x-wav",
            "audio/webm",
            "audio/mp4",
            "audio/ogg",
            "audio/mpeg",
            "audio/flac",
            "video/webm",
            "video/mp4",
        }:
            raise HTTPException(415, "Envie o arquivo de áudio como corpo binário.")
        data = await request.body()
        if not data or len(data) > 6_000_000:
            raise HTTPException(400, "Áudio vazio ou grande demais.")
        wav_input = request.headers.get("content-type", "").split(";")[0] in {
            "audio/wav",
            "audio/x-wav",
        }
        if wav_input and listener.use_whisper and not voice.can_listen:
            transcript = await run_in_threadpool(listener.transcribe, data)
        else:
            transcript = await run_in_threadpool(voice.listen, data)
        # A voz recebida pelo servidor nunca abre o fluxo de créditos.
        result = await run_in_threadpool(assistant.request, transcript, scope, topic)
        result["transcript"] = transcript
        return await run_in_threadpool(with_audio, result) if reply_audio else result

    @app.post("/api/speech")
    def speech(body: Speech):
        if len(body.text) > 2000:
            raise HTTPException(413, "Divida a leitura em trechos de até 2.000 caracteres.")
        chosen = profiles(cfg).get(body.profile) if body.profile else voice
        if chosen is None:
            raise HTTPException(409, "Perfil indisponível ou autorização revogada.")
        # Ao trocar de página, o último bloco descartado pode estar em síntese.
        if not synthesis.acquire(timeout=3):
            raise HTTPException(429, "Voz ocupada. Aguarde a leitura atual.")
        try:
            return Response(chosen.speak(body.text), media_type="audio/wav")
        finally:
            synthesis.release()

    @app.get("/api/memories")
    def memories(
        limit: int = Query(50, ge=1, le=100), before: int | None = Query(None, gt=0, le=2**63 - 1)
    ):
        return memory.list(limit, before)

    @app.post("/api/memories/search")
    def search(body: MemorySearch):
        if body.before is not None and not 1 <= body.before < 2**63:
            raise HTTPException(422, "Identificador inválido.")
        return memory.list(20, body.before, body.query, body.kind, body.pinned)

    @app.put("/api/memories/{ident}/pin")
    def pin(ident: Ident, body: Pin):
        if not memory.pin(ident, body.enabled):
            raise HTTPException(404, "Memória não encontrada.")
        return {"ok": True}

    @app.patch("/api/memories/{ident}")
    def correct(ident: Ident, body: Body):
        if not memory.correct(ident, body.text):
            raise HTTPException(404, "Memória não encontrada.")
        return {"ok": True}

    @app.delete("/api/memories/{ident}")
    def delete(ident: Ident):
        if not memory.delete(ident):
            raise HTTPException(404, "Memória não encontrada.")
        return {"ok": True}

    @app.delete("/api/memories")
    def clear(confirm: Literal["APAGAR"]):
        return {"deleted": memory.delete()}

    @app.get("/api/reminders/due")
    def due():
        return assistant.due()

    @app.get("/api/usage")
    def usage():
        return assistant.brain.budget.summary()

    app.mount("/static", StaticFiles(directory=WEB), name="static")
    return app
