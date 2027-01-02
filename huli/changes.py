"""Uma prévia por solicitação. A comparação ocorre sob o bloqueio de escrita do SQLite."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


class Unverified(Exception):
    """A transação deve ser revertida antes de responder."""


class Preview(Exception):
    def __init__(self, text):
        self.text = text


@dataclass
class Review:
    command: str
    expected: str | None = None
    used: bool = False


# Isola solicitações simultâneas e não aplica a revisão a tarefas internas do servidor.
_current = ContextVar("review", default=None)


@contextmanager
def reviewing(command, expected=None):
    review = Review(command, expected)
    token = _current.set(review)
    try:
        yield review
    finally:
        _current.reset(token)


def resolve(command):
    """Congele a referência já resolvida (ex.: 'essa tarefa' ou uma hora avulsa)."""
    review = _current.get()
    if review and review.expected is None:
        review.command = command


def authorize(text):
    review = _current.get()
    if review is None:
        return
    if review.expected is None:
        raise Preview(text)
    if review.used or review.expected != text:
        raise Unverified("O registro mudou desde a prévia. Revise os dados e peça de novo.")
    review.used = True


def require(condition):
    if not condition:
        raise Unverified("Não consegui conferir a alteração. Consulte o registro antes de repetir.")


def verify(db, table, ident, **expected):
    # Identificadores de tabela e coluna são constantes internas. O valor vem por parâmetro.
    row = db.execute(f"SELECT * FROM {table} WHERE id=?", (ident,)).fetchone()
    require(row is not None and all(row[k] == value for k, value in expected.items()))
    return row


def absent(db, table, ident):
    require(db.execute(f"SELECT 1 FROM {table} WHERE id=?", (ident,)).fetchone() is None)


def modify_item(db, kind, ident, action, *, previous_done=0, remove=False, **values):
    db.execute("BEGIN IMMEDIATE")
    row = db.execute(
        "SELECT * FROM items WHERE id=? AND kind=? AND done=?", (ident, kind, previous_done)
    ).fetchone()
    if not row:
        return None
    before = f"{kind.capitalize()} {ident} · {row['text']}"
    if row["due"]:
        before += "\nHorário anterior (UTC) · " + row["due"]
    authorize(f"{action}\n{before}")
    if remove:
        db.execute("DELETE FROM items WHERE id=?", (ident,))
        absent(db, "items", ident)
        return row
    setters = ", ".join(f"{name}=?" for name in values)
    db.execute(f"UPDATE items SET {setters} WHERE id=?", (*values.values(), ident))
    state = dict(row)
    state.update(values)
    return verify(db, "items", ident, **state)
