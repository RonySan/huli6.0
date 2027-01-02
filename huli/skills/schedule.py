"""Lembretes relativos, adiamento e repetição diária, inclusive após reinicialização."""

import re
import threading
import time
from datetime import UTC, datetime, timedelta

from .. import changes
from ..recall import plain

NAME = "horários"
DESCRIPTION = "Agendar por intervalo, adiar e repetir avisos"
EXAMPLE = "Me lembre daqui a 20 minutos de ligar • adie o lembrete 3 por 10 minutos"
ACTIONS = [
    ("Lembrar por intervalo", "Me lembre daqui a 20 minutos de ligar"),
    ("Adiar um lembrete", "Adie o lembrete 3 por 15 minutos"),
    ("Repetir todos os dias", "Me lembre todo dia às 08:00 de conferir a agenda"),
]
INTERVAL = r"(\d{1,6})\s*(minutos?|min|horas?|h|dias?)"


def stamp(dt):
    return dt.astimezone(UTC).isoformat()


def interval(number, unit):
    minutes = int(number) * {"m": 1, "h": 60, "d": 1440}[unit[0].lower()]
    if 1 <= minutes <= 525600:
        return timedelta(minutes=minutes)


def daily_after(now, clock):
    time = datetime.strptime(clock, "%H:%M").time()
    candidate = datetime.combine(now.date(), time, tzinfo=now.tzinfo)
    return candidate if candidate > now else candidate + timedelta(days=1)


def materialize(memory, now):
    """Agrupa dias perdidos em um único lembrete. A transação evita duplicatas."""
    with memory.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute("SELECT * FROM recurring WHERE next_due<=?", (stamp(now),)).fetchall()
        for row in rows:
            db.execute(
                "INSERT INTO items(kind,text,due) VALUES('lembrete',?,?)",
                (row["text"], row["next_due"]),
            )
            db.execute(
                "UPDATE recurring SET next_due=? WHERE id=?",
                (stamp(daily_after(now, row["clock"])), row["id"]),
            )


def run(text, memory, now):
    def match(pattern):
        return re.fullmatch(pattern, text, re.IGNORECASE)

    if m := match(
        r"(?:me lembre|lembre-me|lembrete) (?:daqui a|em) " + INTERVAL + r"\s+(?:de |para )?(.+)"
    ):
        delay = interval(m[1], m[2])
        if not delay or not m[3].strip():
            return "Informe o texto e um intervalo de 1 minuto a 365 dias."
        due = now + delay
        ident = memory.add_item(
            "lembrete",
            m[3].strip(),
            stamp(due),
            preview=f"Criar lembrete para {due:%d/%m/%Y às %H:%M}\n{m[3].strip()}",
        )
        return f"Lembrete {ident} para {due:%d/%m/%Y às %H:%M}."

    if m := match(
        r"(?:adie|adiar) (?:o )?lembrete (\d{1,15}) (?:por |em |mais )?" + INTERVAL + r"[.!]?"
    ):
        delay = interval(m[2], m[3])
        if not delay:
            return "Escolha de 1 minuto a 365 dias."
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT due,text FROM items WHERE kind='lembrete' AND id=? AND done=0", (int(m[1]),)
            ).fetchone()
            if not row:
                return "Não encontrei esse lembrete pendente."
            due = max(now, datetime.fromisoformat(row[0]).astimezone(now.tzinfo)) + delay
            changes.authorize(f"Adiar lembrete {m[1]} para {due:%d/%m/%Y às %H:%M}\n{row['text']}")
            db.execute("UPDATE items SET due=? WHERE id=?", (stamp(due), int(m[1])))
            changes.verify(
                db, "items", int(m[1]), kind="lembrete", text=row["text"], due=stamp(due), done=0
            )
        return f"Lembrete {m[1]} adiado para {due:%d/%m/%Y às %H:%M}."

    if m := match(
        r"(?:me lembre|lembre-me|lembrete) (?:todo dia|todos os dias|diariamente) (?:[àa]s )?(\d{1,2})[:h](\d\d) (?:de |para )?(.+)"
    ):
        clock = f"{int(m[1]):02d}:{m[2]}"
        msg = m[3].strip()
        if not 1 <= len(msg) <= 300 or int(m[1]) > 23 or int(m[2]) > 59:
            return "Use um horário válido e uma mensagem de até 300 caracteres."
        with memory.connect() as db:
            changes.authorize(f"Ativar lembrete diário às {clock}\n{msg}")
            db.execute(
                "INSERT OR IGNORE INTO recurring(text,clock,next_due) VALUES(?,?,?)",
                (msg, clock, stamp(daily_after(now, clock))),
            )
            row = db.execute(
                "SELECT id FROM recurring WHERE text=? AND clock=?", (msg, clock)
            ).fetchone()
            changes.require(row is not None)
        return f"Recorrência {row[0]} ativa todos os dias às {clock}. Para interromper, diga cancelar recorrência {row[0]}."
    if match(r"(?:listar |minhas )?(?:recorr[eê]ncias|lembretes di[aá]rios)[?.!]?"):
        with memory.connect() as db:
            rows = db.execute("SELECT * FROM recurring ORDER BY clock,id").fetchall()
        return (
            "\n".join(f"{r['id']} · {r['clock']} · {r['text']}" for r in rows)
            or "Nenhum lembrete diário."
        )
    if m := match(r"(?:cancelar|cancele) (?:a )?recorr[eê]ncia (\d{1,15})[.!]?"):
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT text,clock FROM recurring WHERE id=?", (int(m[1]),)).fetchone()
            if not row:
                return "Recorrência não encontrada."
            changes.authorize(f"Cancelar recorrência {m[1]} das {row['clock']}\n{row['text']}")
            result = db.execute("DELETE FROM recurring WHERE id=?", (int(m[1]),))
            changes.absent(db, "recurring", int(m[1]))
        return (
            "Repetições futuras canceladas." if result.rowcount else "Recorrência não encontrada."
        )


# Horários de voz, como "amanhã às 8" ou "daqui a 10 minutos".
TIME = re.compile(
    r"(?:(hoje|amanh[ãa]|\d\d/\d\d/\d{4}) )?(?:[àa]s? )?"
    r"(\d{1,2})(?:[:h](\d\d)|h| horas?)?[.!]?",
    re.IGNORECASE,
)


def timing(text):
    if m := TIME.fullmatch(text):
        return f"{m[1] or ''} {m[2]}:{m[3] or '00'}".strip()
    if re.fullmatch(r"(?:daqui a|em) " + INTERVAL + r"[.!]?", text, re.IGNORECASE):
        return text.rstrip(".!")


class FollowUp:
    """Perguntas incompletas expiram em memória RAM. Nenhum texto vira outro tipo de comando."""

    def __init__(self):
        self.pending = {}
        self.lock = threading.Lock()

    def resolve(self, text, topic):
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
            previous = self.pending.pop(topic, None)
            if previous:
                if plain(text).rstrip(".!") in {"cancelar", "cancele", "deixa pra la", "esquece"}:
                    return text, "Tudo bem, descartei o pedido de lembrete."
                if time_text := timing(text):
                    return f"me lembre {time_text} de {previous[1]}", None
            m = re.fullmatch(r"(?:me lembre|lembre-me) de (.{1,300})", text, re.IGNORECASE)
            if not m:
                return text, None
            note = m[1].strip()
            if not note:
                return text, "O que devo lembrar?"
            # Também aceita “me lembre de ligar amanhã às 9h”.
            suffix = re.search(
                r" (?:hoje |amanh[ãa] |[àa]s |daqui a |em \d|[0-3]\d/)", note, re.IGNORECASE
            )
            if suffix and (time_text := timing(note[suffix.start() :].strip())):
                return f"me lembre {time_text} de {note[: suffix.start()]}", None
            if len(self.pending) >= 32:
                self.pending.pop(next(iter(self.pending)))
            self.pending[topic] = (now + 300, note)
            return (
                text,
                f"Quando devo lembrar você de {note.rstrip('.')}? Pode dizer “amanhã às 9h” ou “daqui a 20 minutos”.",
            )
