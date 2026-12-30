"""Baixa o modelo de português multilíngue uma única vez e verifica cada arquivo."""

import hashlib
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

REVISION = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
FILES = {
    "model.bin": "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
    "config.json": "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def download(target):
    if target.exists() and all((target / name).is_file() for name in FILES):
        print("Modelo de escuta já presente.")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        for name, digest in FILES.items():
            print("Baixando", name, flush=True)
            path = Path(tmp) / name
            url = f"https://huggingface.co/Systran/faster-whisper-base/resolve/{REVISION}/{name}"
            with urlopen(url, timeout=90) as response, path.open("wb") as output:
                shutil.copyfileobj(response, output)
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError("O download não passou na verificação de integridade.")
        target.mkdir(exist_ok=True)
        for name in FILES:
            os.replace(Path(tmp) / name, target / name)
    print("Escuta instalada.")


if __name__ == "__main__":
    download(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/whisper-base"))
