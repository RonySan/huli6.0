"""Primeiras mãos da HULI: arquivos e comandos com aprovação do dono.

Regra de ouro, no mesmo espírito da confirmação antes de gastar créditos:
ler é livre; escrever, apagar e rodar comando só acontecem depois que o
dono aprova, vendo exatamente o que será feito.

As operações de arquivos resolvem caminhos na área de trabalho. Comandos
passam por uma lista de permitidos. O pytest executa o código do projeto
com as permissões do servidor. Apagar move para uma lixeira interna, nunca apaga
de forma definitiva.
"""

import logging
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

log = logging.getLogger("huli")

NAME = "mãos"
DESCRIPTION = (
    "Arquivos e comandos na área de trabalho: ler é livre; "
    "escrever, apagar e rodar comando pedem sua aprovação"
)
EXAMPLE = (
    "Liste os arquivos • Leia o arquivo notas.txt • "
    "Crie o arquivo teste.txt com olá • Rode os testes"
)

READ_TOOLS = {"list_files", "read_file", "search_text"}
WRITE_TOOLS = {"write_file", "edit_file", "make_folder", "trash_file", "run_command"}
TRASH = ".lixeira"
MAX_READ_CHARS = 20_000
MAX_WRITE_CHARS = 100_000
MAX_OUTPUT_CHARS = 8_000
MAX_SEARCH_HITS = 50
APPROVAL_SECONDS = 600

SECRET_NAMES = {
    ".env",
    ".netrc",
    ".htpasswd",
    "credentials",
    "credentials.json",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
}
SECRET_SUFFIXES = (".pem", ".key", ".pfx", ".p12", ".keystore", ".sqlite", ".sqlite3", ".db")


class HandError(Exception):
    """Mensagem segura para exibir ao usuário."""


def _is_secret(name):
    lower = name.casefold()
    return (
        lower in SECRET_NAMES
        or lower.startswith(".env.")
        or lower.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "credentials"))
        or lower.endswith(SECRET_SUFFIXES)
    )


class Hands:
    """Ferramentas confinadas à área de trabalho, com fila de aprovação."""

    def __init__(self, root, timeout=60):
        self.root = Path(root)
        self.timeout = timeout
        self.pending = {}
        self.lock = threading.Lock()
        self.file_lock = threading.Lock()

    # -- confinamento -----------------------------------------------------

    def _base(self):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise HandError("Confira a pasta HULI_WORKSPACE e sua permissão de escrita.") from None
        return self.root.resolve()

    def resolve(self, relative, allow_root=False):
        """Resolve um caminho relativo garantindo que fica na área de trabalho."""
        if not isinstance(relative, str):
            raise HandError("Informe o caminho do arquivo.")
        text = relative.strip().strip("\"'")
        if text in ("", "."):
            if allow_root:
                return self._base()
            raise HandError("Informe o caminho do arquivo.")
        if "\x00" in text or Path(text).is_absolute() or re.match(r"^[a-zA-Z]:", text):
            raise HandError("Use um caminho dentro da área de trabalho.")
        parts = [part for part in re.split(r"[/\\]+", text) if part not in ("", ".")]
        if not parts or ".." in parts:
            raise HandError("Caminho fora da área de trabalho recusado.")
        if TRASH in parts:
            raise HandError("A lixeira interna não é acessível pelas mãos.")
        if ".git" in parts:
            raise HandError("A pasta .git não é acessível pelas mãos.")
        if _is_secret(parts[-1]):
            raise HandError("Arquivos de segredo ou banco de dados são bloqueados.")
        base = self._base()
        target = base.joinpath(*parts).resolve()
        if target != base and base not in target.parents:
            raise HandError("Caminho fora da área de trabalho recusado.")
        return target

    def _relative(self, target):
        return target.relative_to(self._base()).as_posix()

    # -- leitura livre ----------------------------------------------------

    def list_files(self, path=""):
        folder = self.resolve(path or ".", allow_root=True)
        if not folder.is_dir():
            raise HandError("Essa pasta não existe na área de trabalho.")
        entries = []
        for item in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold())):
            if item.name == TRASH or _is_secret(item.name):
                continue
            if item.is_dir():
                entries.append(f"[pasta] {item.name}/")
            else:
                entries.append(f"{item.name} ({item.stat().st_size} bytes)")
            if len(entries) >= 200:
                entries.append("… lista cortada em 200 itens.")
                break
        where = self._relative(folder) if folder != self._base() else "área de trabalho"
        if not entries:
            return f"A {where} está vazia."
        return f"Arquivos em {where}:\n" + "\n".join(entries)

    def read_file(self, path):
        target = self.resolve(path)
        if not target.is_file():
            raise HandError("Esse arquivo não existe na área de trabalho.")
        try:
            text = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise HandError("Esse arquivo não é texto legível.") from None
        except OSError:
            raise HandError("Não consegui ler esse arquivo.") from None
        if len(text) > MAX_READ_CHARS:
            text = text[:MAX_READ_CHARS] + "\n… leitura cortada no limite de segurança."
        return f"Conteúdo de {self._relative(target)}:\n{text}"

    def search_text(self, query, path=""):
        if not isinstance(query, str) or not query.strip():
            raise HandError("Informe o texto para buscar.")
        folder = self.resolve(path or ".", allow_root=True)
        needle = query.strip().casefold()
        hits = []
        for item in sorted(folder.rglob("*")):
            if len(hits) >= MAX_SEARCH_HITS:
                break
            if not item.is_file() or item.is_symlink():
                continue
            if TRASH in item.parts or ".git" in item.parts or "__pycache__" in item.parts:
                continue
            if _is_secret(item.name) or item.stat().st_size > 512_000:
                continue
            try:
                lines = item.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for number, line in enumerate(lines, 1):
                if needle in line.casefold():
                    hits.append(f"{self._relative(item)}:{number}: {line.strip()[:200]}")
                    if len(hits) >= MAX_SEARCH_HITS:
                        break
        if not hits:
            return f"Nada encontrado para “{query.strip()}” na área de trabalho."
        return "Resultados da busca:\n" + "\n".join(hits)

    # -- escrita e comandos, só com aprovação ------------------------------

    def _write_file(self, path, content):
        if not isinstance(content, str) or len(content) > MAX_WRITE_CHARS:
            raise HandError("Conteúdo ausente ou grande demais para escrever de uma vez.")
        target = self.resolve(path)
        if target.is_dir():
            raise HandError("Esse caminho é uma pasta.")
        target.parent.mkdir(parents=True, exist_ok=True)
        # A pasta pode ter sido criada agora; reconfere o confinamento.
        target = self.resolve(path)
        existed = target.exists()
        self._replace(target, content)
        state = "Arquivo atualizado" if existed else "Arquivo criado"
        return f"{state} · {self._relative(target)} escrito e conferido ({len(content)} caracteres)."

    @staticmethod
    def _replace(target, text):
        data = text.encode("utf-8")
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
            temporary = Path(out.name)
        try:
            temporary.write_bytes(data)
            os.replace(temporary, target)
            if not target.is_file() or target.read_bytes() != data:
                raise HandError("O conteúdo relido é diferente. Confira o arquivo.")
        finally:
            temporary.unlink(missing_ok=True)

    def _edit_file(self, path, old, new):
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise HandError("Informe o trecho atual e o trecho novo.")
        target = self.resolve(path)
        if not target.is_file():
            raise HandError("Esse arquivo não existe na área de trabalho.")
        try:
            text = target.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            raise HandError("Esse arquivo não é texto editável.") from None
        count = text.count(old)
        if count == 0:
            raise HandError("Não encontrei esse trecho no arquivo.")
        if count > 1:
            raise HandError("Esse trecho aparece mais de uma vez; dê mais contexto.")
        self._replace(target, text.replace(old, new, 1))
        return f"Arquivo {self._relative(target)} editado."

    def _make_folder(self, path):
        target = self.resolve(path)
        if target.exists():
            raise HandError("Essa pasta já existe.")
        target.mkdir(parents=True)
        if not target.is_dir():
            raise HandError("Não consegui confirmar a criação da pasta.")
        return f"Pasta {self._relative(target)}/ criada."

    def _trash_file(self, path):
        target = self.resolve(path)
        if target == self._base() or not target.exists():
            raise HandError("Não encontrei isso na área de trabalho.")
        trash = self._base() / TRASH
        trash.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        destination = trash / f"{stamp}-{target.name}"
        counter = 1
        while destination.exists():
            counter += 1
            destination = trash / f"{stamp}-{counter}-{target.name}"
        if trash.is_symlink() or trash.resolve().parent != self._base():
            raise HandError("Confira o local da lixeira interna.")
        shutil.move(str(target), str(destination))
        if target.exists() or not destination.exists():
            raise HandError("Não consegui confirmar a movimentação para a lixeira.")
        return (
            f"{self._relative(target)} movido para a lixeira interna "
            f"({TRASH}/{destination.name}). Nada foi apagado de forma definitiva."
        )

    def _command_argv(self, command):
        """Valida o comando contra a lista de permitidos e devolve o argv."""
        if not isinstance(command, str) or not command.strip() or len(command) > 500:
            raise HandError("Informe um comando curto.")
        if re.search(r"[;|&><`$\n\r]", command):
            raise HandError("Comandos compostos ou com redireção não são permitidos.")
        try:
            tokens = shlex.split(command)
        except ValueError:
            raise HandError("Não entendi esse comando.") from None
        if not tokens:
            raise HandError("Informe um comando.")
        program, args = tokens[0].casefold(), tokens[1:]

        if program in ("ls", "dir"):
            return ("__list__", args[0] if args else "")
        if program in ("python", "python3", "py"):
            if args in (["--version"], ["-V"]):
                return [sys.executable, "--version"]
            if args[:2] == ["-m", "pytest"]:
                return [sys.executable, "-m", "pytest", *self._pytest_args(args[2:])]
            if args[:2] == ["-m", "py_compile"] and args[2:]:
                files = [str(self.resolve(arg)) for arg in args[2:]]
                return [sys.executable, "-m", "py_compile", *files]
            raise HandError(
                "Do Python, só permito --version, -m pytest e -m py_compile em arquivos da área."
            )
        if program == "pytest":
            return [sys.executable, "-m", "pytest", *self._pytest_args(args)]
        if program == "git":
            return self._git_argv(args)
        raise HandError(
            "Comando fora da lista de permitidos. Nesta fase: python --version, "
            "pytest, py_compile, git de leitura (status, diff, log, branch) e listar arquivos."
        )

    def _pytest_args(self, args):
        allowed_flags = {"-q", "-x", "-v", "-ra", "--tb=short", "--tb=line", "--tb=no"}
        checked = []
        index = 0
        while index < len(args):
            arg = args[index]
            if arg in allowed_flags:
                checked.append(arg)
            elif arg == "-k" and index + 1 < len(args) and re.fullmatch(
                r"[\w .()\-]+", args[index + 1]
            ):
                checked.extend([arg, args[index + 1]])
                index += 1
            elif not arg.startswith("-"):
                path, _, node = arg.partition("::")
                target = self.resolve(path)
                if not target.exists():
                    raise HandError("Esse caminho de testes não existe na área de trabalho.")
                checked.append(str(target) + ("::" + node if node else ""))
            else:
                raise HandError("Essa opção do pytest não é permitida nesta fase.")
            index += 1
        return checked

    def _git_argv(self, args):
        if not args or args[0] not in {"status", "diff", "log", "branch"}:
            raise HandError("Do git, só permito leitura: status, diff, log e branch.")
        subcommand, rest = args[0], args[1:]
        checked = []
        for arg in rest:
            if arg in {"--short", "--stat", "--oneline", "--list"}:
                checked.append(arg)
            elif subcommand == "log" and re.fullmatch(r"-\d{1,3}|--max-count=\d{1,3}", arg):
                checked.append(arg)
            elif not arg.startswith("-") and subcommand in {"diff", "log"}:
                checked.append(str(self.resolve(arg)))
            else:
                raise HandError("Essa opção do git não é permitida nesta fase.")
        git = shutil.which("git")
        if not git:
            raise HandError("O git não está instalado neste computador.")
        return [git, subcommand, *checked]

    def _run_command(self, command):
        argv = self._command_argv(command)
        if isinstance(argv, tuple):  # listar é leitura, nem precisa de processo
            return self.list_files(argv[1])
        # Ambiente mínimo: o processo não enxerga token nem chaves do servidor.
        env = {
            key: os.environ[key]
            for key in ("PATH", "HOME", "USERPROFILE", "TEMP", "TMP", "SystemRoot", "LANG")
            if key in os.environ
        }
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            done = subprocess.run(
                argv,
                cwd=self._base(),
                env=env,
                shell=False,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired:
            raise HandError(
                f"O comando passou do limite de {self.timeout} segundos e foi interrompido."
            ) from None
        except OSError:
            raise HandError("Não consegui executar esse comando.") from None
        output = (done.stdout + done.stderr).strip()
        if len(output) > MAX_OUTPUT_CHARS:
            output = output[:MAX_OUTPUT_CHARS] + "\n… saída cortada no limite de segurança."
        return f"Comando: {command.strip()}\nCódigo de saída: {done.returncode}\n{output}".rstrip()

    # -- despacho, prévia e aprovação --------------------------------------

    def run_read(self, tool, args):
        if tool == "list_files":
            return self.list_files(args.get("path", ""))
        if tool == "read_file":
            return self.read_file(args.get("path", ""))
        if tool == "search_text":
            return self.search_text(args.get("query", ""), args.get("path", ""))
        raise HandError("Ferramenta de leitura desconhecida.")

    def _execute(self, tool, args):
        if tool == "write_file":
            return self._write_file(args.get("path", ""), args.get("content", ""))
        if tool == "edit_file":
            return self._edit_file(args.get("path", ""), args.get("old", ""), args.get("new", ""))
        if tool == "make_folder":
            return self._make_folder(args.get("path", ""))
        if tool == "trash_file":
            return self._trash_file(args.get("path", ""))
        if tool == "run_command":
            return self._run_command(args.get("command", ""))
        raise HandError("Ferramenta desconhecida.")

    def preview(self, tool, args):
        """Valida a ação e descreve exatamente o que será feito."""
        if tool == "write_file":
            target = self.resolve(args.get("path", ""))
            content = args.get("content", "")
            if not isinstance(content, str) or len(content) > MAX_WRITE_CHARS:
                raise HandError("Conteúdo ausente ou grande demais para escrever de uma vez.")
            state = (
                f"sobrescrever o arquivo atual ({target.stat().st_size} bytes)"
                if target.is_file()
                else "criar um arquivo novo"
            )
            return (
                f"Escrever em {self._relative(target)} ({state}, "
                f"{len(content)} caracteres):\n---\n{content}\n---"
            )
        if tool == "edit_file":
            target = self.resolve(args.get("path", ""))
            if not target.is_file():
                raise HandError("Esse arquivo não existe na área de trabalho.")
            old, new = args.get("old", ""), args.get("new", "")
            if not isinstance(old, str) or not old or not isinstance(new, str):
                raise HandError("Informe o trecho atual e o trecho novo.")
            if max(len(old), len(new)) > MAX_WRITE_CHARS:
                raise HandError("Divida a edição em trechos de até 100.000 caracteres.")
            try:
                count = target.read_text(encoding="utf-8").count(old)
            except (UnicodeDecodeError, OSError):
                raise HandError("Esse arquivo não é texto editável.") from None
            if count == 0:
                raise HandError("Não encontrei esse trecho no arquivo.")
            if count > 1:
                raise HandError("Esse trecho aparece mais de uma vez; dê mais contexto.")
            return (
                f"Editar {self._relative(target)}:\ntrocar ({len(old)} caracteres):\n{old}"
                f"\npor ({len(new)} caracteres):\n{new}"
            )
        if tool == "make_folder":
            target = self.resolve(args.get("path", ""))
            return f"Criar a pasta {self._relative(target)}/ na área de trabalho."
        if tool == "trash_file":
            target = self.resolve(args.get("path", ""))
            if not target.exists():
                raise HandError("Não encontrei isso na área de trabalho.")
            return (
                f"Mover {self._relative(target)} para a lixeira interna da área "
                "de trabalho. Nada é apagado de forma definitiva."
            )
        if tool == "run_command":
            self._command_argv(args.get("command", ""))  # valida antes de propor
            return (
                f"Rodar na área de trabalho, sem shell e com limite de "
                f"{self.timeout} segundos:\n{args.get('command', '').strip()}"
            )
        raise HandError("Ferramenta desconhecida.")

    def propose(self, tool, args, context=None):
        """Registra um pedido pendente. Nada executa sem aprovação."""
        if tool not in WRITE_TOOLS:
            raise HandError("Essa ação não precisa de aprovação.")
        if "path" in args:
            target = self.resolve(args["path"])
            context = self._version(target)
        preview = self.preview(tool, args)
        return self._queue(tool, preview, args, context)

    @staticmethod
    def _version(target):
        if not target.exists():
            return (str(target), None)
        info = target.stat()
        return str(target), info.st_ino, info.st_size, info.st_mtime_ns

    def external(self, tool, preview, execute):
        # Só o roteador de comandos explícitos registra estas funções. A interface
        # do modelo aceita exclusivamente os nomes e argumentos da fase 1.
        return self._queue(tool, preview, {}, None, execute)

    def _queue(self, tool, preview, args, context, execute=None):
        ticket = secrets.token_urlsafe(24)
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v["expires"] > now}
            if len(self.pending) >= 16:
                self.pending.pop(next(iter(self.pending)))
            self.pending[ticket] = {
                "expires": now + APPROVAL_SECONDS,
                "tool": tool,
                "execute": execute,
                "args": dict(args),
                "preview": preview,
                "context": context,
            }
        log.info("acao=maos_proposta ferramenta=%s", tool)
        return {"ticket": ticket, "tool": tool, "preview": preview}

    def pending_list(self):
        with self.lock:
            now = time.monotonic()
            return [
                {"ticket": ticket, "tool": entry["tool"], "preview": entry["preview"]}
                for ticket, entry in self.pending.items()
                if entry["expires"] > now
            ]

    def decide(self, ticket, approve):
        """Aprova e executa, ou recusa sem executar. Uso único."""
        with self.lock:
            entry = self.pending.pop(ticket, None)
        if not entry or entry["expires"] <= time.monotonic():
            raise ValueError("Aprovação expirada ou já usada. Peça de novo.")
        if not approve:
            log.info("acao=maos_recusada ferramenta=%s", entry["tool"])
            return "Tudo bem, não fiz nada.", entry["context"], entry["tool"]
        try:
            if entry["execute"]:
                result = entry["execute"]()
            elif "path" in entry["args"]:
                # Duas aprovações simultâneas não podem validar o mesmo estado anterior.
                with self.file_lock:
                    target = self.resolve(entry["args"]["path"])
                    if (self._version(target) != entry["context"]
                            or self.preview(entry["tool"], entry["args"]) != entry["preview"]):
                        raise HandError("O arquivo mudou desde a prévia. Confira e peça novamente.")
                    result = self._execute(entry["tool"], entry["args"])
            else:
                result = self._execute(entry["tool"], entry["args"])
        except HandError as error:
            log.warning("acao=maos_falhou ferramenta=%s", entry["tool"])
            return f"Não consegui: {error}", None, entry["tool"]
        except (OSError, UnicodeError):
            log.warning("acao=maos_sem_confirmacao ferramenta=%s",entry["tool"])
            return "Não consegui confirmar a operação. Confira o destino antes de repetir.", None, entry["tool"]
        log.info("acao=maos_decisao_processada ferramenta=%s", entry["tool"])
        return result, entry["context"], entry["tool"]

    def schemas(self):
        """Definições de ferramentas para o modelo local (tool calling)."""

        def tool(name, description, properties, required):
            return {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
                    },
                },
            }

        path = {"type": "string", "description": "Caminho relativo dentro da área de trabalho"}
        return [
            tool("list_files", "Lista arquivos de uma pasta da área de trabalho (leitura livre).",
                 {"path": path}, []),
            tool("read_file", "Lê um arquivo de texto da área de trabalho (leitura livre).",
                 {"path": path}, ["path"]),
            tool("search_text", "Busca um texto nos arquivos da área de trabalho (leitura livre).",
                 {"query": {"type": "string"}, "path": path}, ["query"]),
            tool("write_file", "Cria ou sobrescreve um arquivo. Exige aprovação do dono.",
                 {"path": path, "content": {"type": "string"}}, ["path", "content"]),
            tool("edit_file", "Troca um trecho único de um arquivo. Exige aprovação do dono.",
                 {"path": path, "old": {"type": "string"}, "new": {"type": "string"}},
                 ["path", "old", "new"]),
            tool("make_folder", "Cria uma pasta. Exige aprovação do dono.",
                 {"path": path}, ["path"]),
            tool("trash_file", "Move arquivo ou pasta para a lixeira interna. Exige aprovação.",
                 {"path": path}, ["path"]),
            tool(
                "run_command",
                "Roda um comando da lista de permitidos (python --version, pytest, "
                "py_compile, git de leitura). Exige aprovação do dono.",
                {"command": {"type": "string"}},
                ["command"],
            ),
        ]


def _clean_path(text):
    return text.strip().strip("\"'").rstrip("?.").strip()


def file_search(text):
    """Buscas na área local têm prioridade sobre a pesquisa pública."""
    command = re.fullmatch(
        r"(?:busque|buscar|procure|procurar|pesquise|pesquisar|encontre)"
        r"\s+(?:(?:por|o texto|a palavra|o termo)\s+)?(.+)",
        text.strip(), re.I,
    )
    if not command:
        return None
    value = command[1].strip()
    scope = r"(?:(?:nos|em|em meus|nos meus) arquivos|na [áa]rea de trabalho)"
    prefix = re.fullmatch(
        r"(?:texto )?" + scope + r"(?:[: ]+(?:(?:por|o texto|a palavra|o termo) )?(.*))?",
        value, re.I,
    )
    suffix = re.fullmatch(r"(.+?)\s+" + scope + r"[.?!]?", value, re.I)
    if prefix or suffix:
        query = (prefix or suffix)[1] or ""
    elif re.fullmatch(r"(?:busque|buscar|procure|procurar)\s+(?:por\s+)?[\"'].+[\"']", text, re.I):
        query = value
    elif re.search(r"\b(?:nos?|em|na|dos?) (?:meus? )?arquivos?\b", value, re.I):
        # Uma busca local incompleta também deve parar antes da pesquisa pública.
        query = ""
    else:
        return None
    return "search_text", {"query": query.strip().strip("\"'“”")}


def parse(text):
    """Reconhece pedidos diretos em português. Devolve (ferramenta, argumentos)."""
    if search := file_search(text):
        return search
    patterns = [
        (r"(?:rode|rodar|execute|executar)\s+(?:os\s+)?testes(?:\s+em\s+(\S+))?",
         lambda m: ("run_command", {"command": "python -m pytest -q" + (f" {m[1]}" if m[1] else "")})),
        (r"(?:rode|rodar|execute|executar)\s+(?:o\s+)?comando[: ]+(.+)",
         lambda m: ("run_command", {"command": m[1].strip()})),
        (r"(?:liste|listar|mostre|mostrar)\s+(?:os\s+)?arquivos"
         r"(?:\s+(?:em|de|da pasta|na pasta)\s+(.+))?",
         lambda m: ("list_files", {"path": _clean_path(m[1]) if m[1] else ""})),
        (r"arquivos", lambda m: ("list_files", {"path": ""})),
        (r"(?:leia|ler|abra|abrir|mostre|mostrar)\s+(?:o\s+)?arquivo\s+(.+)",
         lambda m: ("read_file", {"path": _clean_path(m[1])})),
        (r"(?:crie|criar|escreva|escrever)\s+(?:um\s+|o\s+)?arquivo\s+(?:chamado\s+)?(\S+)"
         r"(?:\s+com(?:\s+o)?(?:\s+conteúdo|\s+texto)?[: ]\s*(.+))?",
         lambda m: ("write_file", {"path": _clean_path(m[1]), "content": (m[2] or "").strip()})),
        (r"(?:edite|editar)\s+(?:o\s+)?arquivo\s+(\S+)\s+trocando\s+[\"'](.+?)[\"']"
         r"\s+por\s+[\"'](.*)[\"']",
         lambda m: ("edit_file", {"path": _clean_path(m[1]), "old": m[2], "new": m[3]})),
        (r"(?:crie|criar)\s+(?:a\s+|uma\s+)?pasta\s+(.+)",
         lambda m: ("make_folder", {"path": _clean_path(m[1])})),
        (r"(?:apague|apagar|exclua|excluir)\s+(?:o\s+|a\s+)?(?:arquivo\s+|pasta\s+)?(.+)",
         lambda m: ("trash_file", {"path": _clean_path(m[1])})),
    ]
    for pattern, build in patterns:
        match = re.fullmatch(pattern, text.strip(), re.IGNORECASE | re.DOTALL)
        if match:
            tool, args = build(match)
            # Notas e memórias têm comandos próprios; as mãos não os roubam.
            if tool == "trash_file" and re.fullmatch(
                r"(?:nota|mem[oó]ria|tarefa|lembrete)\s+\d+", args["path"], re.IGNORECASE
            ):
                return None
            return tool, args
    return None
