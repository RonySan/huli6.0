"""Inicializador complementar para a HULI 6.4.0, usando apenas a biblioteca padrão."""
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

BASE = Path(r"C:\huli-estudo-v1")
HERE = Path(__file__).resolve().parent


def find_project(base=BASE, here=HERE):
    for folder in (here, here / "huli-estudo-v1", base, base / "huli-estudo-v1"):
        files = ("servidor.py", "preparar.py", "requirements.txt", ".env.example", "huli/api.py")
        if all((folder / name).is_file() for name in files):
            return folder
    raise RuntimeError(
        "Não encontrei a HULI 6.4.0. Coloque os dois arquivos deste ZIP "
        "na mesma pasta que servidor.py e execute novamente."
    )


def setup(root):
    env = root / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        print("Criando o ambiente da HULI com Python", sys.version.split()[0], flush=True)
        subprocess.run([sys.executable, "-I", "-m", "venv", str(env)], check=True)
    check = (
        "import sys; sys.exit(0 if sys.prefix != sys.base_prefix "
        "and (3,11) <= sys.version_info[:2] <= (3,14) else 1)"
    )
    if subprocess.run([str(python), "-I", "-c", check]).returncode:
        raise RuntimeError("A pasta .venv existente precisa de revisão. Confira a versão do Python.")
    print("Conferindo as dependências. A primeira instalação requer internet.", flush=True)
    subprocess.run([str(python), "-m", "pip", "install", "--disable-pip-version-check",
                    "--quiet", "-r", "requirements.txt"], cwd=root, check=True)
    if not (root / ".env").exists():
        subprocess.run([str(python), "preparar.py"], cwd=root, check=True)
    else:
        print("Para entrar, consulte o valor HULI_TOKEN em", root / ".env")
    if os.environ.get("HULI_INICIO_LEVE") == "1":
        subprocess.run([str(python), "-I", "atualizar_windows.py", "--modelo-leve"],
                       cwd=root, check=True)
    return python


def start(root, python, open_page=webbrowser.open):
    # Obtém apenas a porta. O token não vai para a URL nem para a linha de comando.
    port = int(subprocess.check_output(
        [str(python), "-c", "from dotenv import load_dotenv; import os; "
         "load_dotenv('.env'); print(os.getenv('HULI_PORT','8000'))"],
        cwd=root, text=True,
    ).strip())
    url = f"http://127.0.0.1:{port}"
    print("Deixe esta janela aberta. Acesso pelo navegador:", url, flush=True)
    server = subprocess.Popen([str(python), "servidor.py"], cwd=root)
    try:
        client = build_opener(ProxyHandler({}))
        for _ in range(80):
            if server.poll() is not None:
                raise RuntimeError("O servidor encerrou. Confira a mensagem acima e a porta configurada.")
            try:
                with client.open(url, timeout=1) as response:
                    if b'id="token"' in response.read(65536):
                        open_page(url)
                        break
            except (URLError, OSError):
                pass
            time.sleep(0.25)
        else:
            print("Confira os avisos do servidor e tente abrir o endereço acima no Chrome.")
        return server.wait()
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait()


def main():
    root = find_project()
    print("Projeto encontrado:", root, flush=True)
    python = setup(root)
    return start(root, python)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("HULI encerrada.")
    except (RuntimeError, OSError, subprocess.CalledProcessError, ValueError) as exc:
        print("Falha na inicialização:", exc)
        sys.exit(1)
