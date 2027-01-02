"""Consultas locais sobre conversas e preferências. Só o pedido atual pode executar ações."""

import re
import threading
import time
from datetime import UTC, datetime, timedelta
from difflib import get_close_matches

from . import changes, dialogue
from .recall import plain


# A tolerância a erros vale para uma lista fechada de consultas sem efeitos externos.
READ_ONLY = {
    "que horas sao": "que horas são",
    "minhas tarefas": "minhas tarefas",
    "minhas notas": "notas",
    "meus lembretes": "lembretes",
    "meus projetos": "meus projetos",
    "lista de compras": "lista de compras",
    "balanco do mes": "balanço do mês",
    "resumo do dia": "resumo do dia",
    "agenda da semana": "agenda da semana",
    "tarefas atrasadas": "tarefas atrasadas",
    "minhas prioridades": "minhas prioridades",
    "onde paramos": "onde paramos",
    "diagnostico ollama": "diagnóstico ollama",
}


def shortcut(text):
    if len(text) > 130:
        return text
    key = plain(text).strip(" ?!.")
    key = re.sub(r"^(?:(?:voce|vc) (?:pode|consegue|poderia) |pode )", "", key)
    key = re.sub(r"^(?:me )?(?:mostrar|dizer|falar|lembrar|listar|mostra|mostre|diga) ", "", key)
    key = re.sub(r"^(?:as |a |o |os )", "", key)
    key = re.sub(r",? (?:por favor|pra mim|para mim)$", "", key)
    if key in {"q hrs sao", "que hrs sao", "q horas sao", "que horas sao agora"}:
        return "que horas são"
    if re.fullmatch(r"quanto (?:o |eu )?gastei(?:-se| (?:esse|este|nesse|neste)) mes", key):
        return "quanto gastei este mês?"
    if key in READ_ONLY:
        return READ_ONLY[key]
    if re.fullmatch(r"[a-z ]{9,24}", key) and not key.startswith(("nao ", "sem ")):
        matches = get_close_matches(key, READ_ONLY, n=2, cutoff=0.88)
        if len(matches) == 1:
            match = matches[0]
            if len(match.split()) == len(key.split()):
                return READ_ONLY[match]
    return text


def past_day(key, now):
    when = re.search(r"\b(hoje|ontem|anteontem|\d{2}/\d{2}/\d{4})\b", key)
    if not when:
        return None
    if "/" in when[1]:
        day = datetime.strptime(when[1], "%d/%m/%Y").date()
        # Reserve espaço para converter os dois limites do dia local para UTC.
        if day.year in {1, 9999}:
            raise ValueError("Data fora do intervalo de consulta")
        return day
    return now.date() - timedelta(days={"hoje": 0, "ontem": 1, "anteontem": 2}[when[1]])


def day_notes(memory, topic, day, zone, limit=6):
    """Recupera somente falas do usuário no intervalo local, incluindo bases antigas."""
    start = datetime.combine(day, datetime.min.time(), tzinfo=zone)
    end = start + timedelta(days=1)
    with memory.connect() as db:
        rows = db.execute(
            """SELECT id, created, substr(coalesce(question,text),1,340) AS quote, question IS NULL AS legacy
               FROM memory WHERE kind='conversa' AND topic=? AND created>=? AND created<?
               ORDER BY created DESC,id DESC LIMIT ?""",
            (topic, start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat(), limit),
        ).fetchall()
    result = []
    for row in reversed(rows):
        quote = row["quote"]
        if row["legacy"]:
            if not quote.startswith("Usuário: "):
                continue
            quote = quote.removeprefix("Usuário: ").split("\n")[0]
        hour = datetime.fromisoformat(row["created"]).astimezone(zone)
        suffix = "…" if len(quote) > 220 else ""
        result.append(f"{hour:%H:%M} · #{row['id']} · {quote[:220]}{suffix}")
    return result


def timeline(text, memory, topic, now):
    key = plain(text).rstrip(" ?!.")
    if not re.fullmatch(
        r"(?:(?:o que |do que |sobre o que |oq )?(?:nos |a gente |eu te |eu |te )?"
        r"(?:falamos|falou|conversamos|conversou|contei|disse|falei)|"
        r"(?:voce )?lembra (?:da nossa conversa de|de)|"
        r"(?:retome|retomar|resuma|resumo d[ae]|mostre|vamos retomar)"
        r"(?: (?:a |nossa |a nossa )?conversa de)?|onde paramos)"
        r" (?:no dia |em )?(?:hoje|ontem|anteontem|\d{2}/\d{2}/\d{4})",
        key,
    ):
        return None
    try:
        day = past_day(key, now)
    except ValueError:
        return "Confira a data. Use dia/mês/ano."
    notes = day_notes(memory, topic, day, now.tzinfo)
    if not notes:
        return f"Não encontrei falas suas em {day:%d/%m/%Y} neste assunto."
    return f"Em {day:%d/%m/%Y}, você me disse neste assunto\n" + "\n".join(notes)


class Preferences:
    """Uma oferta por assunto. O texto só entra no banco depois de autorizado."""

    def __init__(self):
        self.pending = {}
        self.lock = threading.Lock()

    def handle(self, text, memory, topic, now):
        key = plain(text).strip(" .!?")
        with self.lock:
            stamp = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > stamp}
            previous = self.pending.pop(topic, None)
            if previous:
                if key in {
                    "sim",
                    "pode",
                    "pode sim",
                    "pode guardar",
                    "sim, guarde",
                    "guarde",
                    "salve",
                }:
                    changes.resolve("Guarde que " + previous[1])
                    return self.save(previous[1], memory, topic, now)
                if key in {"nao", "nao guarde", "deixa pra la", "cancelar", "nao precisa"}:
                    return "Tudo bem, descartei a sugestão."
            if key in {
                "minhas preferencias",
                "do que eu gosto",
                "o que eu gosto",
                "quais sao minhas preferencias",
            }:
                rows = memory.list(20, kind="preferência")
                return (
                    "\n".join(f"#{r['id']} · {r['text']}" for r in rows)
                    or "Você ainda não registrou preferências."
                )
            m = re.fullmatch(
                r"(?:(guarde|grave|memorize) (?:que )?)?(eu (?:gosto de|prefiro|adoro) [^.!?;\n]{1,180})[.!]?",
                text,
                re.I,
            )
            if not m or re.search(r"\b(?:mas|talvez|se|porque|nao|sera|ou|apague|esqueca)\b", key):
                return None
            if m[1]:
                return self.save(m[2], memory, topic, now)
            if len(self.pending) >= 32:
                self.pending.pop(next(iter(self.pending)))
            self.pending[topic] = (stamp + 120, m[2])
            return f"Quer que eu guarde “{m[2]}” nas suas preferências? Responda sim ou não."

    @staticmethod
    def save(value, memory, topic, now):
        changes.authorize(f"Guardar preferência · {topic or 'Geral'}\n{value}")
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id FROM memory WHERE kind='preferência' AND text=? COLLATE NOCASE", (value,)
            ).fetchone()
            ident = (
                row[0]
                if row
                else db.execute(
                    "INSERT INTO memory(kind,text,created,topic) VALUES('preferência',?,?,?)",
                    (value, now.astimezone(UTC).isoformat(), topic),
                ).lastrowid
            )
            saved = changes.verify(db, "memory", ident, kind="preferência")
            changes.require(saved["text"].casefold() == value.casefold())
        dialogue.point_to(memory, topic, ident, now)
        return f"Preferência registrada na memória {ident} · {saved['text']}"
