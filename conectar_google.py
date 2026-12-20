"""Execute no notebook com navegador. O servidor recebe só o arquivo de autorização."""

import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def main():
    from google_auth_oauthlib.flow import InstalledAppFlow

    parser = argparse.ArgumentParser(description="Autorizar o Google para a HULI")
    parser.add_argument("client", type=Path, help="JSON do cliente OAuth para computador")
    parser.add_argument("--agenda", action="store_true")
    parser.add_argument("--gmail", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("data/google-token.json"))
    args = parser.parse_args()
    scopes = []
    if args.agenda:
        scopes.append("calendar.events")
    if args.gmail:
        scopes.extend(["gmail.readonly", "gmail.compose"])
    if not scopes:
        parser.error("Selecione --agenda, --gmail ou ambos.")
    flow = InstalledAppFlow.from_client_secrets_file(
        str(args.client), ["https://www.googleapis.com/auth/" + item for item in scopes]
    )
    credentials = flow.run_local_server(
        host="127.0.0.1", port=0, prompt="consent", access_type="offline", timeout_seconds=300
    )
    if not credentials.refresh_token:
        raise SystemExit("Autorize o acesso offline e tente novamente.")
    target = args.output.resolve()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = {
        key: getattr(credentials, key) for key in ("client_id", "client_secret", "refresh_token")
    }
    data["services"] = [name for name in ("gmail", "agenda") if getattr(args, name)]
    with NamedTemporaryFile("w", dir=target.parent, delete=False, encoding="utf-8") as file:
        json.dump(data, file)
    os.replace(file.name, target)
    print("Autorização salva. Defina HULI_GOOGLE_FILE no .env, depois reinicie a HULI.")
    print(target)


if __name__ == "__main__":
    main()
