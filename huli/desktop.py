"""Ações do computador que hospeda a HULI, sempre com prévia e aprovação."""

import json
import os
import re
import subprocess
import threading
import unicodedata
from pathlib import Path

from .hands import HandError

CATEGORIES = {
    "Documentos": "pdf doc docx odt txt md rtf csv xls xlsx ods ppt pptx",
    "Imagens": "jpg jpeg png gif bmp webp heic svg",
    "Áudio": "wav ogg mp3 flac m4a",
    "Vídeos": "mp4 mov mkv avi webm",
    "Compactados": "zip rar 7z tar gz",
}
ALIASES = {
    "vscode": "visual studio code",
    "vs code": "visual studio code",
    "visual studio code": "visual studio code",
    "chrome": "google chrome",
    "notepad": "bloco de notas",
    "explorador": "explorador de arquivos",
}
MOVES = threading.Lock()


def normalize(text):
    plain = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in plain if not unicodedata.combining(c)).split())


def windows():
    return Path(os.environ.get("SystemRoot", r"C:\Windows"))


def installed():
    if os.name != "nt":
        raise HandError("Abra a HULI no PC Windows para controlar os programas desse computador.")
    # A consulta é fixa. O nome digitado nunca é interpolado em PowerShell.
    ps = windows() / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = (
        "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
        "ConvertTo-Json -Compress -InputObject @(Get-StartApps | Select-Object Name,AppID)"
    )
    apps = {}
    try:
        raw = subprocess.check_output(
            [str(ps), "-NoProfile", "-NonInteractive", "-Command", script],
            timeout=12,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stderr=subprocess.DEVNULL,
        )
        for row in json.loads(raw.decode("utf-8-sig")):
            name, identity = row["Name"], row["AppID"]
            if name and identity and not re.search(r'[\r\n"\x00]', identity):
                apps.setdefault(name, ("start", identity))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        pass
    # Registros App Paths incluem executáveis instalados sem entrada no menu Iniciar.
    import winreg

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(
                    hive,
                    r"Software\Microsoft\Windows\CurrentVersion\App Paths",
                    0,
                    winreg.KEY_READ | view,
                ) as key:
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        try:
                            item = winreg.EnumKey(key, i)
                            path = Path(os.path.expandvars(winreg.QueryValue(key, item).strip('"')))
                            if (
                                path.drive
                                and not path.drive.startswith("\\")
                                and path.is_absolute()
                                and path.suffix.lower() == ".exe"
                                and path.is_file()
                            ):
                                apps.setdefault(Path(item).stem, ("exe", str(path)))
                        except (ValueError, OSError):
                            continue
            except OSError:
                continue
    for label, filename in {
        "Calculadora": "System32/calc.exe",
        "Bloco de Notas": "System32/notepad.exe",
        "Explorador de Arquivos": "explorer.exe",
    }.items():
        path = windows() / filename
        if path.is_file():
            apps.setdefault(label, ("exe", str(path)))
    return apps


def open_app(hands, requested):
    apps = installed()
    target = normalize(requested.strip(" .!?"))
    alias = ALIASES.get(target, target)
    if not target:
        return "Informe o nome de um programa."
    matches = [name for name in apps if normalize(name) == alias]
    if not matches:
        matches = [name for name in apps if normalize(name) == target]
    if not matches:
        matches = [name for name in apps if alias in normalize(name)]
    if not matches:
        return "Programa não encontrado. Use ‘listar programas’ para ver os nomes disponíveis."
    if len(matches) > 1:
        return "Especifique o nome completo:\n" + "\n".join(matches[:15])
    name = matches[0]
    kind, identity = apps[name]

    def launch():
        if installed().get(name) != (kind, identity):
            raise HandError("O registro do programa mudou. Peça uma nova prévia.")
        args = (
            [str(windows() / "explorer.exe"), "shell:AppsFolder\\" + identity]
            if kind == "start"
            else [identity]
        )
        # Não repassar as chaves carregadas pelo servidor ao programa.
        env = {
            k: v for k, v in os.environ.items() if not k.upper().startswith(("HULI_", "OPENAI_"))
        }
        try:
            process = subprocess.Popen(args, shell=False, cwd=str(Path.home()), env=env)
        except OSError:
            raise HandError("O Windows não conseguiu iniciar o programa.") from None
        if not process or not process.pid:
            raise HandError("Não consegui confirmar a criação do processo.")
        status = process.poll()
        if status is not None:
            return f"Processo {process.pid} encerrado com código {status}. Abertura de {name} não confirmada."
        if kind == "start":
            return f"O Windows recebeu a solicitação para {name} pelo Explorer (PID {process.pid}). Janela não verificada."
        return f"Processo de {name} em execução (PID {process.pid}). Janela não verificada."

    return hands.external(
        "abrir_programa", f"Abrir no Windows que executa a HULI\n{name}\n{identity}", launch
    )


def safe_path(hands, relative):
    path = Path(relative.strip().strip('"'))
    if not path.parts or any(p.startswith(".") or ":" in p for p in path.parts):
        raise HandError("Use um caminho relativo e visível da área de trabalho.")
    target = hands.resolve(str(path))
    if target != hands.root.resolve() / path or target.is_symlink():
        raise HandError("Atalhos não participam da organização.")
    return target


def move_plan(hands, pairs):
    plan = []
    for old, new in pairs:
        src, dst = safe_path(hands, old), safe_path(hands, new)
        if not src.is_file() or dst.exists() or dst.is_symlink():
            raise HandError(f"Confira a origem e escolha um destino livre para {old}.")
        info = src.stat()
        plan.append((old, new, info.st_ino, info.st_size, info.st_mtime_ns))
    if not plan:
        return "Nenhum arquivo para organizar nessa pasta."
    preview = "Mover dentro da área de trabalho\n" + "\n".join(f"{a} → {b}" for a, b, *_ in plan)

    def run():
        with MOVES:
            done = []
            try:
                for old, new, inode, size, mtime in plan:
                    src, dst = safe_path(hands, old), safe_path(hands, new)
                    info = src.stat()
                    if not src.is_file() or (info.st_ino, info.st_size, info.st_mtime_ns) != (
                        inode,
                        size,
                        mtime,
                    ):
                        raise HandError("Arquivo alterado desde a prévia.")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    # Link exclusivo no mesmo volume impede substituir um arquivo concorrente.
                    os.link(src, dst)
                    try:
                        src.unlink()
                    except OSError:
                        dst.unlink()
                        raise
                    done.append((src, dst))
                    if src.exists() or not dst.is_file() or dst.stat().st_ino != inode:
                        raise HandError("Movimento não confirmado.")
            except (OSError, HandError):
                failed = []
                for src, dst in reversed(done):
                    try:
                        os.link(dst, src)
                        dst.unlink()
                    except OSError:
                        failed.append(str(dst.relative_to(hands.root.resolve())))
                if failed:
                    raise HandError(
                        "Revise os arquivos que ficaram no destino: " + ", ".join(failed)
                    ) from None
                raise HandError(
                    "Movimentação cancelada. Verifique alterações, permissões e suporte a links do volume."
                ) from None
        return f"Arquivos movidos: {len(done)}."

    return hands.external("organizar", preview, run)


def route(hands, text):
    try:
        if re.fullmatch(
            r"(?:liste|listar|meus) (?:os )?(?:programas|aplicativos)(?: instalados)?[.!?]?",
            text,
            re.I,
        ):
            return "\n".join(sorted(installed(), key=normalize))
        match = re.fullmatch(
            r"(?:abra|abrir|inicie) (?:o |a )?(?:programa |aplicativo )?(.+)", text, re.I
        )
        if (
            match
            and "://" not in text
            and not text.lower().startswith(("abra o site ", "abra a página "))
        ):
            return open_app(hands, match[1])
        match = re.fullmatch(
            r"(?:mova|mover|renomeie|renomear) (?:o )?(?:arquivo )?(.+?) para (.+)", text, re.I
        )
        if match:
            return move_plan(hands, [(match[1], match[2])])
        match = re.fullmatch(
            r"organiz(?:e|ar) (?:os )?arquivos(?: (?:da pasta|em) (.+))?", text, re.I
        )
        if match:
            folder = safe_path(hands, match[1]) if match[1] else hands._base()
            pairs = []
            for file in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
                if file.name.startswith(".") or file.is_symlink() or not file.is_file():
                    continue
                for category, extensions in CATEGORIES.items():
                    if file.suffix[1:].lower() in extensions.split():
                        pairs.append(
                            (hands._relative(file), hands._relative(folder / category / file.name))
                        )
                        break
                if len(pairs) == 50:
                    break
            return move_plan(hands, pairs)
    except OSError:
        raise HandError("Confira o caminho e a permissão da pasta de trabalho.") from None
    return None
