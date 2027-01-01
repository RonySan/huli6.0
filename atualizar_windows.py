"""Migração da cópia local. Execute a partir da pasta NOVA extraída do GitHub."""

import os
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

TARGET = Path(r"C:\huli-estudo-v1\huli-estudo-v1")
SOURCE = Path(__file__).resolve().parent


def files(root):
    for pattern in (
        "*.py",
        "*.md",
        "*.bat",
        "requirements*.txt",
        ".env.example",
        ".gitignore",
        "huli/**/*.py",
        "huli/web/*.js",
        "huli/web/*.html",
        "huli/web/*.css",
        "deploy/*.service",
        "deploy/*.timer",
        "deploy/*.sh",
        "tests/*.py",
    ):
        for path in root.glob(pattern):
            if path.is_file() and not path.is_symlink():
                yield path.relative_to(root)


def replace_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        tmp = Path(temp.name)
    try:
        shutil.copy2(source, tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def update(source, target, backup):
    changed = []
    old_js = Path("huli/web/app.js.txt")
    paths = list(files(source))
    if not (target / "personalidade.json").exists():
        paths.append(Path("personalidade.json"))
    if (target / old_js).is_file():
        paths.append(old_js)
    for name in paths:
        dest = target / name
        if not dest.resolve().is_relative_to(target.resolve()) or dest.is_symlink():
            raise RuntimeError(f"Confira o caminho local de {name}.")
        if dest.exists():
            replace_file(dest, backup / name)
    try:
        for name in paths:
            if name == old_js:
                (target / name).unlink()
            else:
                replace_file(source / name, target / name)
            changed.append(name)
    except BaseException:
        for name in reversed(changed):
            if (backup / name).is_file():
                replace_file(backup / name, target / name)
            else:
                (target / name).unlink(missing_ok=True)
        raise


def read_env(path, name, default=""):
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.split(" #", 1)[0].strip().strip("\"'")
    return default


def install_voice(python, target):
    subprocess.run(
        [python, "-I", "instalar_helena.py", "--padrao"], cwd=target, check=True
    )


def model_download(target, model=None):
    model = model or read_env(target / ".env", "HULI_OLLAMA_MODEL", "qwen3:8b")
    if not re.fullmatch(r"[a-zA-Z0-9][\w./:-]{0,120}", model) or "cloud" in model.lower():
        print("Confira HULI_OLLAMA_MODEL para baixar um modelo local.")
        return
    ollama = shutil.which("ollama")
    if not ollama:
        print(
            "Instale o Ollama em https://ollama.com/download/windows e execute ollama pull", model
        )
        return
    env = dict(
        os.environ,
        OLLAMA_HOST="127.0.0.1:" + read_env(target / ".env", "HULI_OLLAMA_PORT", "11434"),
    )
    if subprocess.run([ollama, "show", model], env=env, stdout=subprocess.DEVNULL).returncode:
        if subprocess.run([ollama, "pull", model], env=env).returncode:
            print("Abra o Ollama e tente de novo com ollama pull", model)


def main():
    if SOURCE == TARGET.resolve() or not (TARGET / "servidor.py").is_file():
        raise SystemExit(f"Extraia o ZIP em outra pasta e confira o destino {TARGET}.")
    env = TARGET / ".env"
    port = int(read_env(env, "HULI_PORT", "8000"))
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit("Pare a HULI com Ctrl+C e abra o atualizador novamente.")
    python = TARGET / ".venv/Scripts/python.exe"
    if not python.exists():
        subprocess.run([sys.executable, "-I", "-m", "venv", str(TARGET / ".venv")], check=True)
    subprocess.run(
        [python, "-m", "pip", "install", "-r", "requirements-dev.txt"], cwd=SOURCE, check=True
    )
    subprocess.run([python, "-m", "pytest", "-q", "tests"], cwd=SOURCE, check=True)
    backup = TARGET.parent / datetime.now().strftime("_backup_huli_%Y%m%d_%H%M%S_%f")
    backup.mkdir()
    if env.exists():
        replace_file(env, backup / ".env")
    database = TARGET / read_env(env, "HULI_DB", "data/huli.sqlite3")
    if database.is_file():
        subprocess.run(
            [python, str(SOURCE / "backup.py"), str(backup)],
            cwd=TARGET,
            env=dict(os.environ, HULI_DB=str(database)),
            check=True,
        )
    update(SOURCE, TARGET, backup)
    print("HULI 6.4.0 atualizada. Cópia privada em", backup)
    if not env.exists():
        subprocess.run([python, "preparar.py"], cwd=TARGET, check=True)
    try:
        install_voice(python, TARGET)
    except (subprocess.CalledProcessError, OSError):
        print("Voz opcional pendente. Consulte a seção de voz do README.")
    try:
        subprocess.run(
            [python, "-m", "pip", "install", "-r", "requirements-escuta.txt"],
            cwd=TARGET,
            check=True,
        )
        if not read_env(env, "HULI_ESCUTA"):
            subprocess.run([python, "instalar_escuta.py"], cwd=TARGET, check=True)
    except (subprocess.CalledProcessError, OSError):
        print("Escuta contínua pendente. Confira a seção de voz do README.")
    model_download(TARGET)
    print("Abra INICIAR_HULI.bat na pasta", TARGET)


if __name__ == "__main__":
    if sys.argv[1:] == ["--modelo-leve"]:
        model_download(SOURCE, "qwen3:4b-instruct")
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit("Opção desconhecida.")
