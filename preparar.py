"""Gera uma credencial aleatória uma única vez, fora do código."""

import os
import secrets
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    example = (root / ".env.example").read_text(encoding="utf-8")
    token = secrets.token_urlsafe(32)
    try:
        fd = os.open(root / ".env", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        print("Configuração já existente. Consulte HULI_TOKEN no arquivo .env.")
        return
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(example.replace("HULI_TOKEN=", "HULI_TOKEN=" + token, 1))
    print("Copie o token abaixo para entrar na HULI. Guarde-o em local privado.")
    print(token)


if __name__ == "__main__":
    main()
