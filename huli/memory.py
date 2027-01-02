"""Persistência local. Cada operação abre sua própria conexão SQLite."""

import re
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime

from . import changes, recall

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
CREATE TABLE IF NOT EXISTS ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT, month TEXT NOT NULL, cents INTEGER NOT NULL,
    description TEXT NOT NULL, created TEXT NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ledger_month ON ledger(month,cancelled);
CREATE TABLE IF NOT EXISTS limits_monthly (month TEXT PRIMARY KEY, cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS recurring (
    id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, clock TEXT NOT NULL,
    next_due TEXT NOT NULL, UNIQUE(text, clock)
);
CREATE TABLE IF NOT EXISTS focus_memory (
    topic TEXT PRIMARY KEY, record INTEGER NOT NULL, expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS focus_item (
    topic TEXT PRIMARY KEY, item INTEGER NOT NULL, expires TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS memory_kind ON memory(kind, id);
CREATE INDEX IF NOT EXISTS usage_month ON usage(month);
CREATE INDEX IF NOT EXISTS item_status ON items(kind, done, due);
"""


def words(text):
    return set(recall.terms(text))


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
            for field, spec in {
                "question": "TEXT",
                "answer": "TEXT",
                "slot": "TEXT",
                "pinned": "INTEGER NOT NULL DEFAULT 0",
                "topic": "TEXT NOT NULL DEFAULT ''",
            }.items():
                if field not in columns:
                    db.execute(f"ALTER TABLE memory ADD COLUMN {field} {spec}")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS profile_key ON memory(slot)")
            db.execute("CREATE INDEX IF NOT EXISTS topic_idx ON memory(kind,topic,id)")
            db.execute("CREATE INDEX IF NOT EXISTS topic_day ON memory(kind,topic,created)")
            item_columns = {row["name"] for row in db.execute("PRAGMA table_info(items)")}
            if "priority" not in item_columns:
                db.execute("ALTER TABLE items ADD COLUMN priority INTEGER NOT NULL DEFAULT 0")
            if "duration" not in item_columns:
                db.execute("ALTER TABLE items ADD COLUMN duration INTEGER NOT NULL DEFAULT 60")
            self.indexed = recall.prepare(db)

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

    def add(self, kind, text, topic=""):
        changes.authorize(f"Guardar {kind} · {topic or 'Geral'}\n{text}")
        with self.connect() as db:
            ident = db.execute(
                "INSERT INTO memory(kind,text,created,topic) VALUES (?,?,?,?)",
                (kind, text, datetime.now(UTC).isoformat(), topic),
            ).lastrowid
            changes.verify(db, "memory", ident, kind=kind, text=text, topic=topic)
        return ident

    def exchange(self, question, name, answer, topic=""):
        # A representação legível continua compatível com a tela de memórias.
        display = f"Usuário: {question}\n{name}: {answer}"
        with self.connect() as db:
            db.execute("DELETE FROM focus_memory WHERE topic=?", (topic,))
            db.execute(
                "INSERT INTO memory(kind,text,created,question,answer,topic) VALUES ('conversa',?,?,?,?,?)",
                (display, datetime.now(UTC).isoformat(), question, answer, topic),
            )

    def list(self, limit=50, before=None, query="", kind=None, pinned=False):
        return recall.search(
            self, query, before=before, limit=limit, kind=kind, pinned=pinned, all_terms=True
        )

    def _edit(self, ident, action, **values):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM memory WHERE id=?", (ident,)).fetchone()
            if not old:
                return False
            changes.authorize(
                f"{action}\nMemória {ident} · {old['kind']} · {old['topic'] or 'Geral'}\n{old['text']}"
            )
            if values:
                fields = ", ".join(f"{key}=?" for key in values)
                db.execute(f"UPDATE memory SET {fields} WHERE id=?", (*values.values(), ident))
                changes.verify(db, "memory", ident, **(dict(old) | values))
            else:
                db.execute("DELETE FROM focus_memory WHERE record=?", (ident,))
                db.execute("DELETE FROM memory WHERE id=?", (ident,))
                changes.absent(db, "memory", ident)
        return True

    def pin(self, ident, enabled):
        return self._edit(ident, "Fixar" if enabled else "Desafixar", pinned=int(enabled))

    def set_profile(self, slot, text, topic=""):
        return self.set_profiles({slot: text}, topic)[slot]

    def set_profiles(self, records, topic=""):
        """Salva os fatos da mesma mensagem numa única transação, com ID estável."""
        created = datetime.now(UTC).isoformat()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            plan = [f"Atualizar perfil · {topic or 'Geral'}"]
            for slot, text in records.items():
                old = db.execute("SELECT text FROM memory WHERE slot=?", (slot,)).fetchone()
                if old:
                    plan.append("Anterior · " + old[0])
                plan.append("Guardar · " + text)
            changes.authorize("\n".join(plan))
            db.executemany(
                """INSERT INTO memory(kind,text,created,slot,topic) VALUES('fato',?,?,?,?)
                ON CONFLICT(slot) DO UPDATE SET text=excluded.text,created=excluded.created,topic=excluded.topic
                WHERE memory.text<>excluded.text""",
                [(text, created, slot, topic) for slot, text in records.items()],
            )
            saved = {}
            for slot, text in records.items():
                row = db.execute("SELECT id,kind,text FROM memory WHERE slot=?", (slot,)).fetchone()
                changes.require(row and row["kind"] == "fato" and row["text"] == text)
                saved[slot] = row["id"]
        return saved

    def profile(self, slot):
        with self.connect() as db:
            row = db.execute("SELECT text FROM memory WHERE slot=?", (slot,)).fetchone()
            return row[0] if row else ""

    def topics(self):
        with self.connect() as db:
            rows = db.execute("""SELECT topic, count(*) AS turns, max(id) AS latest FROM memory
                WHERE kind='conversa' GROUP BY topic ORDER BY latest DESC""")
            return [dict(row) for row in rows]

    def correct(self, ident, text):
        return self._edit(
            ident,
            f"Substituir o conteúdo por\n{text}\n\nRegistro atual",
            text=text,
            question=None,
            answer=None,
        )

    def delete(self, ident=None):
        if ident is not None:
            return int(self._edit(ident, "Apagar esta memória"))
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT count(*) FROM memory").fetchone()[0]
            changes.authorize(
                f"Apagar todas as {count} memórias, incluindo perfil, preferências, projetos e histórico de todos os assuntos."
            )
            db.execute("DELETE FROM focus_item")
            db.execute("DELETE FROM focus_memory")
            db.execute("DELETE FROM memory")
            changes.require(not db.execute("SELECT 1 FROM memory LIMIT 1").fetchone())
        return count

    def history(self, exchanges=12, topic="", budget=7000, display=False, *, compact=False):
        """Últimas trocas como mensagens de conversa, para o motor local.

        Só entram conversas gravadas no modo local (o Assistant não grava
        modo privado nem trabalho); nada disto é enviado à nuvem.
        """
        with self.connect() as db:
            rows = db.execute(
                "SELECT text,question,answer FROM memory WHERE kind='conversa' AND topic=? ORDER BY id DESC LIMIT ?",
                (topic, exchanges),
            ).fetchall()
        messages = []
        previous = None
        for row in rows:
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
            if not question or not answer:
                continue
            # Descarte repetições consecutivas antes de cortar o par mais antigo.
            # O histórico integral continua disponível na interface.
            if compact and previous == (question, answer):
                continue
            previous = (question, answer)
            # A troca mais recente recebe mais espaço para uma continuação ou revisão.
            cap = budget if display else min(4400 if not messages else 1600, budget)
            if compact and not display:
                cap = min(cap, 420 if not messages else 280)
            q = question[: max(cap // 2, cap - len(answer))]
            a = answer[: cap - len(q)]
            if not a:
                break
            messages[0:0] = [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
            budget -= len(q) + len(a)
            if budget < 200:
                break
        return messages

    def context(self, query):
        return recall.facts(self, query)

    def add_item(self, kind, text, due=None, *, preview=None):
        changes.authorize(
            preview or f"Criar {kind}\n{text}" + (f"\nHorário (UTC) · {due}" if due else "")
        )
        with self.connect() as db:
            ident = db.execute(
                "INSERT INTO items(kind,text,due) VALUES (?,?,?)", (kind, text, due)
            ).lastrowid
            changes.verify(db, "items", ident, kind=kind, text=text, due=due, done=0)
        return ident

    def items(self, kind, due=None):
        with self.connect() as db:
            rows = db.execute(
                """SELECT id,text,due,priority FROM items WHERE kind=? AND done=0
                   AND (? IS NULL OR due <= ?) ORDER BY priority DESC,due IS NULL,due,id LIMIT 30""",
                (kind, due, due),
            )
            return [dict(row) for row in rows]

    def finish(self, kind, ident):
        actions = {
            "tarefa": "Concluir tarefa",
            "nota": "Apagar nota",
            "lembrete": "Cancelar lembrete",
            "compra": "Marcar como comprado",
            "aviso": "Dispensar aviso",
        }
        with self.connect() as db:
            return changes.modify_item(
                db, kind, ident, actions[kind], remove=kind == "nota", done=1
            )
