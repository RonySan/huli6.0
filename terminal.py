"""Cliente independente. Somente a biblioteca padrão é necessária em outro computador."""

import argparse
import getpass
import json
import os
import threading
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser(description="Converse com seu servidor HULI.")
    parser.add_argument("--url", default=os.getenv("HULI_URL", "http://127.0.0.1:8000"))
    url = parser.parse_args().url.rstrip("/")
    address = urlsplit(url)
    if (
        not address.hostname
        or address.username
        or address.query
        or address.fragment
        or address.path
    ):
        parser.error("Use o endereço base da HULI.")
    if address.scheme != "https" and not (
        address.scheme == "http" and address.hostname in ("127.0.0.1", "localhost", "::1")
    ):
        parser.error("Para um servidor remoto, use HTTPS.")
    token = os.getenv("HULI_TOKEN") or getpass.getpass("Token da HULI: ")

    def api(path, data=None):
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        body = json.dumps(data).encode() if data is not None else None
        request = Request(url + "/api/" + path, body, headers)
        try:
            with build_opener(ProxyHandler({}), NoRedirect()).open(
                request, timeout=330
            ) as response:
                return json.load(response)
        except HTTPError as exc:
            with exc:
                raise RuntimeError(
                    f"HTTP {exc.code}. Confira o token e os dados enviados."
                ) from None
        except (OSError, ValueError):
            raise RuntimeError("Servidor indisponível. Confira o endereço e a conexão.") from None

    info = api("health")
    print(
        f"{info['name']} · /assunto nome · /assuntos · /privado texto · /trabalho texto · /uso · ajuda · sair"
    )
    topic = ""
    stop = threading.Event()

    def alerts():
        seen = set()
        while not stop.is_set():
            try:
                due = api("reminders/due")
                for item in due:
                    if item["id"] not in seen:
                        kind = item.get("kind", "lembrete")
                        print(
                            f"\n\a{kind} {item['id']}: {item['text']} | dispensar {kind} {item['id']}"
                        )
                seen = {item["id"] for item in due}
            except RuntimeError:
                pass
            stop.wait(15)

    threading.Thread(target=alerts, daemon=True).start()
    try:
        while True:
            text = input("Você: ").strip()
            if text.lower() in {"sair", "/sair"}:
                break
            if not text:
                continue
            try:
                if text == "/uso":
                    print(api("usage"))
                    continue
                if text == "/assuntos":
                    for item in api("topics"):
                        print(item["topic"] or "Geral", "·", item["turns"], "trocas")
                    continue
                if text == "/assunto" or text.startswith("/assunto "):
                    choice = text.removeprefix("/assunto").strip()
                    if len(choice) > 48:
                        print("Use até 48 caracteres.")
                        continue
                    topic = "" if choice.lower() == "geral" else choice
                    print("Assunto atual", topic or "Geral")
                    continue
                scope = "local"
                for prefix, mode in (("/privado ", "private"), ("/trabalho ", "work")):
                    if text.startswith(prefix):
                        text, scope = text[len(prefix) :], mode
                        break
                result = api("chat", {"text": text, "scope": scope, "topic": topic})
                if "proposal" in result:
                    proposal = result["proposal"]
                    print(result["text"], proposal["model"], f"US$ {proposal['reserve_usd']:.6f}")
                    print("Prévia:", repr(proposal["preview"]))
                    option = input(
                        "Digite PÚBLICO para usar créditos, L para local ou Enter para cancelar: "
                    )
                    action = {"PÚBLICO": "public_work_confirmed", "L": "local"}.get(
                        option, "cancel"
                    )
                    result = api("decision", {"ticket": proposal["ticket"], "action": action})
                while "hand_proposal" in result:
                    proposal = result["hand_proposal"]
                    print(result["text"])
                    print("Prévia:", proposal["preview"])
                    option = input("Digite APROVAR para executar ou Enter para recusar: ")
                    action = "approve" if option.strip().upper() == "APROVAR" else "refuse"
                    result = api("hands/decision", {"ticket": proposal["ticket"], "action": action})
                print(f"{info['name']} ({result['source']}): {result['text']}")
            except RuntimeError as exc:
                print(exc)
    finally:
        stop.set()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
    except RuntimeError as exc:
        raise SystemExit(str(exc))
