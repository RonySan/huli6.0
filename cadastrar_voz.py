"""Cadastro local de amostra própria ou autorizada. Não envia áudio pela rede."""

import argparse
import hashlib
import json
import os
import wave
from pathlib import Path
from tempfile import NamedTemporaryFile

from huli.config import load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nome")
    parser.add_argument("amostra", type=Path, nargs="?")
    parser.add_argument("--remover", action="store_true")
    args = parser.parse_args()
    name = args.nome.strip()
    if not 1 <= len(name) <= 40 or not name.isprintable():
        parser.error("Informe um nome de 1 a 40 caracteres.")
    cfg = load()
    file = Path(cfg.profiles).resolve()
    file.parent.mkdir(parents=True, exist_ok=True)
    profiles = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if args.remover:
        profiles.pop(name, None)
    else:
        if not args.amostra or not args.amostra.is_file():
            parser.error("Informe o caminho de um arquivo WAV.")
        sample = args.amostra.resolve()
        if (
            sample.suffix.lower() != ".wav"
            or sample.stat().st_size > 10_000_000
            or sample.is_relative_to(cfg.workspace.resolve())
        ):
            parser.error("Use um WAV privado de até 10 MB, fora da área de trabalho.")
        with wave.open(str(sample), "rb") as wav:
            if not 3 <= wav.getnframes() / wav.getframerate() <= 30:
                parser.error("Use uma amostra nítida de 3 a 30 segundos.")
        print(f"Perfil {name}. Amostra local {sample}.")
        if (
            input(
                "Com autorização da pessoa gravada, digite AUTORIZO para usar essa voz na HULI: "
            ).strip()
            != "AUTORIZO"
        ):
            raise SystemExit("Cadastro cancelado.")
        with sample.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        profiles[name] = {"consent": True, "wav": str(sample), "sha256": digest}
    with NamedTemporaryFile("w", encoding="utf-8", dir=file.parent, delete=False) as tmp:
        json.dump(profiles, tmp, ensure_ascii=False, indent=2)
    os.replace(tmp.name, file)
    print(
        "Perfis atualizados. Entre de novo no painel para atualizar a lista. O WAV original fica sob seu controle."
    )


if __name__ == "__main__":
    main()
