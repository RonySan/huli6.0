"""Um POST JSON limitado, sem proxy, redirecionamento ou repetição automática."""

import json
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class TransportError(Exception):
    def __init__(self, status=0):
        self.status = status
        super().__init__("Falha na comunicação com o motor.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post(url, payload, timeout, key=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    request = Request(url, json.dumps(payload, ensure_ascii=False).encode(), headers)
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(
            request, timeout=timeout
        ) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise TransportError()
        result = json.loads(raw)
        if not isinstance(result, dict) or result.get("error"):
            raise TransportError()
        return result
    except HTTPError as exc:
        exc.close()
        raise TransportError(exc.code) from None
    except (OSError, HTTPException, ValueError, RecursionError):
        raise TransportError() from None
