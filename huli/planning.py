"""Agenda e prioridades calculadas exclusivamente com dados locais."""

import re
from datetime import datetime, timedelta

from .recall import plain
from .skills.organization import format_task
from .skills.schedule import stamp


def duration_of(title):
    """Sem duração explícita, o mesmo bloco de uma hora usado na agenda Google."""
    match = re.search(r"\s+por (\d+) (minutos?|min|horas?|h)[.!]?$", title, re.I)
    if not match:
        return title, 60
    minutes = int(match[1]) * (60 if match[2].lower().startswith("h") else 1)
    if not 1 <= minutes <= 1440:
        raise ValueError("Duração inválida")
    return title[: match.start()].strip(), minutes


def appointments(db, start, end):
    # O maior compromisso permitido tem um dia. Inclui o que atravessa meia-noite.
    rows = db.execute(
        """SELECT id,text,due,duration FROM items
           WHERE kind='agenda' AND done=0 AND due>=? AND due<? ORDER BY due,id""",
        (stamp(start - timedelta(days=1)), stamp(end)),
    )
    for row in rows:
        first = datetime.fromisoformat(row["due"]).astimezone(start.tzinfo)
        last = first + timedelta(minutes=row["duration"])
        if last > start:
            label = f"{first:%d/%m %H:%M}–{last:%H:%M} · {row['text'][:150]}"
            yield first, last, label


def conflicts(memory, start, end):
    """Uma identificação por compromisso em conflito basta para localizar a colisão."""
    lines = []
    latest_end = None
    other = ""
    with memory.connect() as db:
        for first, last, label in appointments(db, start, end):
            if latest_end and first < latest_end:
                lines.append(f"Conflito · {other} e {label}")
                if len(lines) == 8:
                    break
            if not latest_end or last > latest_end:
                latest_end, other = last, label
    return lines


def priorities(memory, now, limit=3):
    tomorrow = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    with memory.connect() as db:
        rows = db.execute(
            """SELECT id,text,due,priority FROM items WHERE done=0 AND kind='tarefa'
               ORDER BY CASE WHEN due<=? THEN 0 WHEN due<? THEN 1 WHEN priority THEN 2 ELSE 3 END,
                        priority DESC,due IS NULL,due,id LIMIT ?""",
            (stamp(now), stamp(tomorrow), limit),
        ).fetchall()
    lines = []
    for row in rows:
        if row["due"] and row["due"] <= stamp(now):
            reason = "Atrasada"
        elif row["due"] and row["due"] < stamp(tomorrow):
            reason = "Vence hoje"
        else:
            reason = "Tarefa"
        lines.append(f"{reason} · {format_task(row, now.tzinfo)[:260]}")
    return lines


def overview(text, memory, now):
    key = plain(text).strip(" .?!")
    if re.fullmatch(
        r"(?:(?:quais sao |mostre )?(?:as )?(?:minhas )?prioridades|por onde (?:eu )?comeco|"
        r"o que (?:eu )?(?:devo |preciso )?(?:priorizar|fazer primeiro))(?: de hoje| hoje)?",
        key,
    ):
        tasks = priorities(memory, now)
        if not tasks:
            return "Você está com as tarefas em dia."
        return "Minha sugestão de ordem para hoje\n" + "\n".join(tasks)
    if re.fullmatch(
        r"(?:conflitos (?:na|de) agenda|tenho (?:algum )?conflito(?: (?:na|de) agenda)?|"
        r"ha (?:algum )?conflito(?: (?:na|de) agenda)?|horarios sobrepostos)(?: hoje| amanha)?",
        key,
    ):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if key.endswith("amanha"):
            start += timedelta(days=1)
        days = 1 if key.endswith(("hoje", "amanha")) else 7
        lines = conflicts(memory, start, start + timedelta(days=days))
        return f"Agenda local a partir de {start:%d/%m} · {days} dia(s)\n" + (
            "\n".join(lines) or "Nenhuma sobreposição encontrada."
        )


def deadlines(memory, now):
    """Um aviso por prazo. Reinícios e consultas simultâneas usam a mesma marca."""
    instant = stamp(now)
    with memory.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        pending = db.execute(
            """SELECT i.id,i.text,i.due FROM items i
               LEFT JOIN deadline_alert d ON d.task=i.id
               WHERE i.kind='tarefa' AND i.done=0 AND i.due<=? AND d.task IS NULL
               ORDER BY i.due LIMIT 30""",
            (instant,),
        ).fetchall()
        for task in pending:
            due = datetime.fromisoformat(task["due"]).astimezone(now.tzinfo)
            msg = (
                f"Prazo vencido · tarefa {task['id']} · {due:%d/%m às %H:%M} · {task['text'][:160]}"
            )
            alert = db.execute(
                "INSERT INTO items(kind,text,due) VALUES ('aviso',?,?)", (msg, instant)
            ).lastrowid
            db.execute("INSERT INTO deadline_alert(task,alert) VALUES(?,?)", (task["id"], alert))
