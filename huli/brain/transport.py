"""Um POST JSON limitado, sem proxy, redirecionamento ou repetição automática."""

import json
import socket
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from http.client import HTTPConnection, HTTPException
from time import monotonic
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class TransportError(Exception):
    def __init__(self, status=0, reason="connection"):
        self.status = status
        self.reason = reason
        super().__init__("Falha na comunicação com o motor.")


class Cancelled(Exception):
    pass


class Generation:
    """O cancelamento interrompe até a espera pelos cabeçalhos do Ollama local."""

    def __init__(self):
        self.lock = threading.Lock()
        self.sock = None
        self.stopped = False
        self.complete = False

    def check(self):
        if self.stopped:
            raise Cancelled()

    def finish(self):
        with self.lock:
            self.check()
            self.complete = True

    def cancel(self):
        with self.lock:
            if self.complete:
                return False
            self.stopped = True
            if self.sock:
                try:
                    self.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            return True

    @contextmanager
    def response(self, request, timeout):
        target = urlsplit(request.full_url)
        self.check()
        conn = HTTPConnection("127.0.0.1", target.port, timeout=timeout)
        try:
            conn.connect()
            with self.lock:
                self.check()
                self.sock = conn.sock
            conn.request("POST", target.path, request.data, dict(request.header_items()))
            with conn.getresponse() as response:
                if response.status != 200:
                    raise TransportError(response.status)
                yield response
        finally:
            with self.lock:
                self.sock = None
            conn.close()
            self.check()


current = ContextVar("generation", default=None)


def finish_generation():
    generation = current.get()
    if generation:
        generation.finish()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _decode(raw):
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise TransportError(reason="invalid")
    if result.get("error"):
        raise TransportError(reason="model")
    return result


def _read_chat(response, on_delta=None):
    """A tela pode acompanhar o texto. Só um turno completo chega à memória."""
    remaining = 4_000_000
    deadline = monotonic() + 300
    chunks = []
    while True:
        line = response.readline(remaining + 1)
        if monotonic() > deadline:
            raise TransportError(reason="deadline")
        if not line:
            raise TransportError(reason="interrupted")
        remaining -= len(line)
        if remaining < 0:
            raise TransportError(reason="invalid")
        if not line.strip():
            continue
        frame = _decode(line)
        message = frame.get("message", {})
        if not isinstance(message, dict) or not isinstance(message.get("content", ""), str):
            raise TransportError(reason="invalid")
        chunks.append(message.get("content", ""))
        if on_delta and chunks[-1]:
            on_delta(chunks[-1])
        if frame.get("done") is True:
            frame["message"] = {"role": "assistant", "content": "".join(chunks)}
            return frame


def post(url, payload, timeout, key=None, *, on_delta=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    request = Request(url, json.dumps(payload, ensure_ascii=False).encode(), headers)
    try:
        generation = current.get()
        if generation and request.host.startswith("127.0.0.1:") and not key:
            channel = generation.response(request, timeout)
        else:
            channel = build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout)
        with channel as response:
            if payload.get("stream") is True:
                return _read_chat(response, on_delta)
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise TransportError(reason="invalid")
        return _decode(raw)
    except HTTPError as exc:
        exc.close()
        raise TransportError(exc.code) from None
    except URLError as exc:
        reason = "timeout" if isinstance(exc.reason, TimeoutError) else "connection"
        raise TransportError(reason=reason) from None
    except TimeoutError:
        raise TransportError(reason="timeout") from None
    except (HTTPException, ConnectionResetError):
        raise TransportError(reason="interrupted") from None
    except (ValueError, RecursionError):
        raise TransportError(reason="invalid") from None
    except OSError:
        raise TransportError() from None
