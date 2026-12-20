"""Inicie a partir da raiz. Um processo mantém a fila de confirmação em memória."""

import logging
import os
from pathlib import Path

import uvicorn

from huli.api import create_app
from huli.config import load


def main():
    os.chdir(Path(__file__).resolve().parent)
    os.umask(0o077)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load()
    uvicorn.run(
        create_app(cfg),
        host=os.getenv("HULI_HOST", "127.0.0.1"),
        port=int(os.getenv("HULI_PORT", "8000")),
        access_log=False,
        proxy_headers=False,
        limit_concurrency=24,
    )


if __name__ == "__main__":
    main()
