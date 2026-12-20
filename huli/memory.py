"""Persistência local. Cada operação abre sua própria conexão SQLite."""

import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import UTC, datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, text TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, text TEXT NOT NULL,
    due TEXT, done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT, month TEXT NOT NULL, micros INTEGER NOT NULL,
    status TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER
);
CREATE INDEX IF NOT EXISTS memory_kind ON memory(kind, id);
CREATE INDEX IF NOT EXISTS usage_month ON usage(month);
CREATE INDEX IF NOT EXISTS item_status ON items(kind, done, due);
"""


def words(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in normalized if not unicodedata.combining(c))
    return set(re.findall(r"\b[a-z0-9]{3,}\b", plain)) - {
        "como",
        "sobre",
        "qual",
        "para",
        "que",
        "com",
        "uma",
        "isso",
        "tem",
        "mais",
    }


class Memory:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
            # Migração in situ, inclusive para uma base copiada do notebook.
            db.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(memory)")}
            for field in ("question", "answer"):
                if field not in columns:
                    db.execute(f"ALTER TABLE memory ADD COLUMN {field} TEXT")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, kind, text):
        with self.connect() as db:
            return db.execute(
                "INSERT INTO memory(kind,text,created) VALUES (?,?,?)",
                (kind, text, datetime.now(UTC).isoformat()),
            ).lastrowid

    def exchange(self, question, name, answer):
        # A representação legível continua compatível com a tela de memórias.
        display = f"Usuário: {question}\n{name}: {answer}"
        with self.connect() as db:
            db.execute(
                "INSERT INTO memory(kind,text,created,question,answer) VALUES ('conversa',?,?,?,?)",
                (display, datetime.now(UTC).isoformat(), question, answer),
            )

    def list(self, limit=50, before=None):
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,kind,text,created FROM memory WHERE (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?",
                (before, before, limit),
            )
            return [dict(row) for row in rows]

    def correct(self, ident, text):
        with self.connect() as db:
            return bool(db.execute("UPDATE memory SET text=?,question=NULL,answer=NULL WHERE id=?", (text, ident)).rowcount)

    def delete(self, ident=None):
        with self.connect() as db:
            if ident is None:
                return db.execute("DELETE FROM memory").rowcount
            return db.execute("DELETE FROM memory WHERE id=?", (ident,)).rowcount

    def history(self, exchanges=5):
        """Últimas trocas como mensagens de conversa, para o motor local.

        Só entram conversas gravadas no modo local (o Assistant não grava
        modo privado nem trabalho); nada disto é enviado à nuvem.
        """
        with self.connect() as db:
            rows = db.execute(
                "SELECT text,question,answer FROM memory WHERE kind='conversa' ORDER BY id DESC LIMIT ?",
                (exchanges,),
            ).fetchall()
        messages = []
        for row in reversed(rows):
            question, answer = row["question"], row["answer"]
            if question is None:
                # Importação de textos antigos ou editados. Priorize o rótulo conhecido.
                text = row["text"]
                if not text.startswith("Usuário: "):
                    continue
                question, separator, answer = text.removeprefix("Usuário: ").partition("\nHULI: ")
                if not separator:
                    match = re.fullmatch(r"Usuário: (.*?)\n[^:\n]{1,40}: (.*)", text, re.DOTALL)
                    if not match:
                        continue
                    question, answer = match.groups()
            messages.append({"role": "user", "content": question[:1000]})
            messages.append({"role": "assistant", "content": answer[:1000]})
        return messages

    def context(self, query):
        # Busca lexical simples e limitada. Apenas o motor local usa este resultado.
        # Fatos e preferências vão no prompt de sistema; a conversa recente
        # vai como histórico de verdade (history), não misturada aqui.
        with self.connect() as db:
            rows = []
            for kind, limit in (("preferência", 80), ("fato", 150)):
                rows.extend(
                    db.execute(
                        """SELECT id, kind, substr(text,1,600) AS text FROM memory
                       WHERE kind=? ORDER BY id DESC LIMIT ?""",
                        (kind, limit),
                    ).fetchall()
                )
        keys = words(query)
        ranked = sorted(rows, key=lambda row: len(keys & words(row["text"])), reverse=True)
        hits = [row for row in ranked if keys & words(row["text"])][:5]
        preferences = [row for row in rows if row["kind"] == "preferência"][:2]
        selected = {row["id"]: row for row in hits + preferences}
        return "\n".join(
            f"{row['kind']}: {row['text'][:600]}"
            for row in sorted(selected.values(), key=lambda row: row["id"])
        )

    def add_item(self, kind, text, due=None):
        with self.connect() as db:
            return db.execute(
                "INSERT INTO items(kind,text,due) VALUES (?,?,?)",
                (kind, text, due),
            ).lastrowid

    def items(self, kind, due=None):
        with self.connect() as db:
            rows = db.execute(
                """SELECT id,text,due FROM items WHERE kind=? AND done=0
                   AND (? IS NULL OR due <= ?) ORDER BY due,id LIMIT 30""",
                (kind, due, due),
            )
            return [dict(row) for row in rows]

    def finish(self, kind, ident):
        with self.connect() as db:
            if kind == "nota":
                return bool(
                    db.execute(
                        "DELETE FROM items WHERE kind=? AND id=?",
                        (kind, ident),
                    ).rowcount
                )
            return bool(
                db.execute(
                    "UPDATE items SET done=1 WHERE kind=? AND id=? AND done=0",
                    (kind, ident),
                ).rowcount
            )
