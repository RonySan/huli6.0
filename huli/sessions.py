"""Sessão do navegador em duas partes. O token permanente só autentica a entrada."""

import secrets
import threading
from time import monotonic

COOKIE = "huli_session"
HEADER = "X-Huli-Session"
LIFETIME = 8 * 3600


def secure_origin(request):
    # Se o HTTPS terminar no proxy local, o navegador ainda envia sua origem HTTPS.
    # Não confiamos em cabeçalhos de encaminhamento para conceder autenticação.
    return request.url.scheme == "https" or (
        request.headers.get("origin") == "https://" + request.headers.get("host", "")
        and request.client is not None
        and request.client.host in {"127.0.0.1", "::1"}
    )


class Sessions:
    def __init__(self):
        self.active = {}
        self.lock = threading.Lock()

    def create(self, request, response):
        cookie = secrets.token_urlsafe(32)
        proof = secrets.token_urlsafe(32)
        with self.lock:
            now = monotonic()
            self.active = {k: v for k, v in self.active.items() if v[1] > now}
            self.active.pop(request.cookies.get(COOKIE), None)
            if len(self.active) >= 16:
                self.active.pop(next(iter(self.active)))
            self.active[cookie] = (proof, now + LIFETIME)
        response.set_cookie(
            COOKIE,
            cookie,
            path="/api",
            httponly=True,
            secure=secure_origin(request),
            samesite="strict",
        )
        return {"proof": proof}

    def valid(self, request):
        # O cookie isolado não autoriza requisições de outra página ou porta.
        if request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
            return False
        proof = request.headers.get(HEADER, "").encode()
        cookie = request.cookies.get(COOKIE)
        with self.lock:
            entry = self.active.get(cookie)
            if not entry or entry[1] <= monotonic():
                self.active.pop(cookie, None)
                return False
            return secrets.compare_digest(proof, entry[0].encode())

    def revoke(self, request, response):
        with self.lock:
            self.active.pop(request.cookies.get(COOKIE), None)
        response.delete_cookie(
            COOKIE, path="/api", httponly=True, samesite="strict", secure=secure_origin(request)
        )
