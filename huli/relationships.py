"""Relaciona nomes confirmados a fatos e compromissos, lendo sempre os registros atuais."""

import re
from datetime import UTC, datetime

from .dialogue import FAMILY, PROFILE, point_to, reference
from .recall import plain


def relatives(memory):
    with memory.connect() as db:
        rows = db.execute("SELECT id,slot,text FROM memory WHERE slot IS NOT NULL").fetchall()
    people = []
    for row in rows:
        slot = row["slot"]
        if slot in FAMILY:
            prefix = PROFILE[slot][1] + ": "
            if row["text"].startswith(prefix) and row["text"][len(prefix) :].strip():
                people.append((row["id"], slot, row["text"][len(prefix) :]))
    return people


def resolve(memory, topic, key, now):
    """Um pronome depende de um único familiar em foco neste assunto."""
    people = relatives(memory)
    if key in {"ela", "ele", "dela", "dele"}:
        focus = reference(memory, topic, now)
        return [
            person
            for person in people
            if focus == PROFILE[person[1]][1] + ": " + person[2]
            and key.endswith("a") == PROFILE[person[1]][1].startswith("Minha")
        ]
    key = re.sub(r"^(?:a|o) ", "", key)
    return [person for person in people if key in {plain(person[2]), plain(PROFILE[person[1]][1])}]


def linked(memory, name, slot, now, plans_only=False):
    # A busca exige o nome ou a relação inteira, evitando "Ana" dentro de "Mariana".
    who = (plain(name), plain(PROFILE[slot][1]))
    pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, who)) + r")\b")
    with memory.connect() as db:
        db.create_function("mentions", 1, lambda value: bool(pattern.search(plain(value))))
        events = db.execute(
            """SELECT id,kind,text,due FROM items WHERE done=0 AND
               (kind='tarefa' OR (kind IN ('agenda','lembrete') AND due>=?))
               AND mentions(text) ORDER BY due IS NULL,due,id LIMIT 5""",
            (now.astimezone(UTC).isoformat(),),
        ).fetchall()
        facts = (
            []
            if plans_only
            else db.execute(
                """SELECT id,text FROM memory WHERE kind IN ('fato','preferência','projeto')
               AND slot IS NULL AND mentions(text) ORDER BY pinned DESC,id DESC LIMIT 5"""
            ).fetchall()
        )
    lines = []
    for row in events:
        when = datetime.fromisoformat(row["due"]).astimezone(now.tzinfo) if row["due"] else None
        stamp = f"{when:%d/%m/%Y às %H:%M} · " if when else ""
        lines.append(f"{stamp}{row['kind']} {row['id']} · {row['text'][:180]}")
    lines.extend(f"Memória {row['id']} · {row['text'][:200]}" for row in facts)
    return lines


def answer(text, memory, topic, now):
    key = plain(text).strip(" .!?")
    if key in {"minha familia", "quem faz parte da minha familia", "quem e da minha familia"}:
        people = relatives(memory)
        point_to(memory, topic, people[0][0] if len(people) == 1 else None, now)
        return (
            "\n".join(PROFILE[slot][2].format(name) for _, slot, name in people)
            or "Ainda não tenho nomes da sua família."
        )
    # Gravar um pronome solto perderia o vínculo depois da próxima conversa.
    saved = re.fullmatch(
        r"(?:guarde|grave|memorize) que (ela|ele) (gosta de |prefere |adora )([^!?.;\n]{1,180})[.!]?",
        text,
        re.I,
    )
    if saved:
        matches = resolve(memory, topic, plain(saved[1]), now)
        if len(matches) != 1:
            return "De quem você está falando? Repita o pedido com o nome."
        _, _, name = matches[0]
        value = f"{name} {saved[2]}{saved[3]}"
        fact = memory.add("fato", value, topic)
        return f"Memória {fact} salva. {value}."
    identity = re.fullmatch(
        r"(?:(?:e )?(?:(?:voce |vc )?(?:lembra |sabe )?quem e |quem seria |"
        r"(?:qual (?:e )?)?o nome (?:d[ao] )?)|e )(.{1,64})",
        key,
    )
    details = re.fullmatch(
        r"(?:o que (?:voce |vc )?(?:lembra|sabe) (?:sobre |d[ao] |de )|"
        r"(?:me )?fale (?:sobre |d[ao] )|e (?:sobre |quanto a ))(.{1,64})",
        key,
    )
    plans = re.fullmatch(
        r"(?:e )?(?:(?:o que |que compromissos |quais compromissos |quando )?(?:eu )?"
        r"(?:combinei|marquei|tenho(?: marcado| agendado)?|vou me encontrar)|compromissos)"
        r" com (.{1,64})",
        key,
    )
    plans = plans or re.fullmatch(r"e com (.{1,64})", key)
    likes = re.fullmatch(r"(?:e )?(?:do que|o que) (.{1,64}) (?:gosta|prefere)", key)
    relative = re.fullmatch(
        r"(?:(?:voce |vc )?(?:lembra |sabe ))?(?:como (?:se )?chama |qual (?:e )?(?:o )?nome d[ao] )"
        r"(?:a |o )?((?:meu|minha) [a-z]+)(?: se chama)?",
        key,
    )
    match = plans or likes or details or relative or identity
    if not match:
        return None
    target = match[1]
    matches = resolve(memory, topic, target, now)
    if not matches:
        if target in {"ela", "ele", "dela", "dele"}:
            if identity and not (plans or likes) and memory.history(1, topic):
                # O pronome também pode retomar uma pessoa ou um animal da conversa.
                return None
            return "De quem você está falando? Diga o nome ou o parentesco."
        if (
            plans
            and not key.startswith("e com ")
            and re.fullmatch(r"(?:a |o )?[a-z]+(?: [a-z]+){0,3}", target)
        ):
            return "Ainda não identifiquei essa pessoa. Diga o nome e o parentesco."
        return None
    if len(matches) > 1:
        point_to(memory, topic, None, now)
        return "Há mais de uma pessoa com esse nome. Diga o parentesco."
    ident, slot, name = matches[0]
    point_to(memory, topic, ident, now)
    summary = PROFILE[slot][2].format(name)
    if relative or (identity and not (plans or likes or details)):
        return summary
    lines = linked(memory, name, slot, now, plans_only=bool(plans))
    if likes:
        lines = [
            line
            for line in lines
            if line.startswith("Memória ") and re.search(r"\b(gosta|prefere|adora)\b", line, re.I)
        ]
    if not lines and plans:
        return f"Não encontrei compromissos futuros nem tarefas abertas com {name}."
    if not lines and likes:
        return f"Ainda não tenho preferências registradas de {name}."
    return "\n".join([summary, *lines])
