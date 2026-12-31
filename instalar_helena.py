"""Instala a voz brasileira Helena no ambiente virtual da HULI."""

import hashlib
import os
import shutil
import subprocess
import sys
import time
import wave
from dataclasses import replace
from datetime import datetime
from http.client import HTTPException
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

# Arquivos publicados por brunodbarros (licença MIT), fixados na revisão testada.
MODEL = "pt_BR-helena-medium.onnx"
BASE = (
    "https://huggingface.co/brunodbarros/piper-tts-pt_BR-helena-medium/"
    "resolve/6788f423a3b8af669f19b7155b5070df3d35c00e/"
)
FILES = {
    MODEL: (63516051, "4b0c1da4abe96fdecbf3c581d4f14d6411fdc0600838b824453680387b36a5e4"),
    MODEL + ".json": (5952, "092da5f6762e5533e3eea407ed5e8c5e21a589f5a11f2bcc4ef1455ffd1981d0"),
}


def verified(path):
    size, digest = FILES[path.name]
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def download(path):
    expected, _ = FILES[path.name]
    request = Request(BASE + path.name, headers={"User-Agent": "HULI-Helena/1.0"})
    print("Baixando", path.name, flush=True)
    for attempt in range(3):
        try:
            with urlopen(request, timeout=90) as source, path.open("wb") as target:
                while chunk := source.read(256 * 1024):
                    if target.tell() + len(chunk) > expected:
                        raise OSError("Tamanho inesperado.")
                    target.write(chunk)
            if verified(path):
                return
        except (OSError, HTTPException):
            pass
        if attempt < 2:
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("Falha ao baixar ou validar a voz. Confira a internet e tente novamente.")


def prepare_voice(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        for name in FILES:
            destination = folder / name
            if verified(destination):
                continue
            if destination.exists():
                raise RuntimeError(
                    f"Mova o arquivo diferente para outra pasta e tente de novo: {destination}"
                )
            download(Path(tmp) / name)
        for source in Path(tmp).iterdir():
            os.replace(source, folder / source.name)
    return folder / MODEL


def activate(env_path, model, sample):
    """A configuração só entra em vigor se o Piper produziu um WAV audível."""
    from dotenv import dotenv_values, set_key

    with wave.open(BytesIO(sample), "rb") as wav:
        if wav.getnframes() < wav.getframerate() // 4 or not any(wav.readframes(wav.getnframes())):
            raise RuntimeError("A voz de teste ficou vazia.")
    values = {
        "HULI_PIPER_MODEL": model.as_posix(),
        "HULI_PIPER_BIN": "piper",
        "HULI_VOICE_SAMPLE": "",
    }
    before = env_path.read_bytes()
    current = dotenv_values(stream=StringIO(before.decode("utf-8-sig")), interpolate=False)
    if all(current.get(key, "") == value for key, value in values.items()):
        return
    with TemporaryDirectory(dir=env_path.parent) as temp:
        pending = Path(temp) / ".env"
        pending.write_text(before.decode("utf-8-sig"), encoding="utf-8")
        for key, value in values.items():
            set_key(pending, key, value, quote_mode="never", encoding="utf-8")
        updated = dotenv_values(pending, interpolate=False)
        if updated != {**current, **values} or before != env_path.read_bytes():
            raise RuntimeError("A configuração mudou durante a instalação. Confira o arquivo .env.")
        backup = env_path.with_name(datetime.now().strftime(".env.antes-helena-%Y%m%d-%H%M%S-%f"))
        shutil.copy2(env_path, backup)
        os.replace(pending, env_path)
        print("Configuração anterior guardada em", backup)


def main():
    root = Path.cwd()
    env_path = root / ".env"
    if not env_path.is_file() or not (root / "huli/voice.py").is_file():
        raise RuntimeError("Abra o instalador na HULI já configurada.")
    if sys.prefix == sys.base_prefix:
        raise RuntimeError("Use o Python da pasta .venv da HULI.")
    sys.path.insert(0, str(root))
    from huli.config import load
    from huli.voice import LocalVoice, VoiceError

    cfg = load()
    if "--padrao" in sys.argv and (
        cfg.voice_sample
        or (
            cfg.piper_model and Path(cfg.piper_model).name not in (MODEL, "pt_BR-faber-medium.onnx")
        )
    ):
        return
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--disable-pip-version-check",
            "-r",
            "requirements-voz.txt",
        ],
        check=True,
    )
    model = prepare_voice(Path("data/vozes"))
    print("Testando a síntese em português do Brasil...", flush=True)
    test = replace(cfg, piper_model=model.as_posix(), piper_bin="piper", voice_sample="")
    try:
        sample = LocalVoice(test).speak("Olá! Eu sou a Húli. Como posso te ajudar hoje?")
    except VoiceError as error:
        raise RuntimeError(str(error)) from error
    activate(env_path, model, sample)
    print("Helena ativada. Abra INICIAR_HULI.bat e marque Ouvir respostas no navegador.")
    if os.name == "nt" and "--padrao" not in sys.argv:
        import winsound

        try:
            winsound.PlaySound(sample, winsound.SND_MEMORY)
        except RuntimeError:
            print("Confira o volume do Windows e teste a voz na conversa.")


if __name__ == "__main__":
    try:
        main()
    except (
        EOFError,
        ImportError,
        OSError,
        RuntimeError,
        ValueError,
        wave.Error,
        subprocess.CalledProcessError,
    ) as error:
        print("Falha na configuração do Piper:", error)
        sys.exit(1)
