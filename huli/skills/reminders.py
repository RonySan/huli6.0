import re
from datetime import UTC, datetime, timedelta

NAME = "lembretes"
DESCRIPTION = "Lembretes únicos com data e horário"
EXAMPLE = "Me lembre amanhã às 09:30 de ligar • lembretes • dispensar lembrete 3"
COMMAND = re.compile(
    r"(?:(?:me )?lembre(?:-me)?|lembrete)[: ]+"
    r"(?:(hoje|amanh[ãa]|\d{2}/\d{2}/\d{4}) )?(?:[àa]s )?"
    r"(\d{1,2})[:h](\d{2})\s+(?:de |para )?(.+)",
    re.IGNORECASE | re.DOTALL,
)


def run(text, memory, now):
    if re.fullmatch(r"(?:(?:listar|meus) )?lembretes[?.]?", text, re.IGNORECASE):
        lines = []
        for row in memory.items("lembrete"):
            due = datetime.fromisoformat(row["due"]).astimezone(now.tzinfo)
            lines.append(f"{row['id']} · {due:%d/%m/%Y %H:%M} · {row['text']}")
        return "\n".join(lines) or "Nenhum lembrete pendente."
    alert = re.fullmatch(r"dispensar aviso (\d{1,15})", text, re.IGNORECASE)
    if alert:
        if memory.finish("aviso", int(alert[1])):
            return "Aviso encerrado."
        return "Aviso não encontrado."
    finish = re.fullmatch(
        r"(?:dispensar|dispense|cancele|cancelar|apague|apagar) (?:o )?lembrete (?:n[uú]mero |#)?(\d{1,15})[.!]?",
        text,
        re.IGNORECASE,
    )
    if finish:
        if memory.finish("lembrete", int(finish[1])):
            return f"Lembrete encerrado. O lembrete {finish[1]} saiu da lista de pendentes."
        return "Não encontrei esse lembrete pendente. Não executei nada."
    match = COMMAND.fullmatch(text)
    if not match:
        if re.match(r"^(?:me lembre|lembrete|lembre-me)\b", text, re.IGNORECASE):
            return "Use, por exemplo, me lembre amanhã às 09:30 de ligar."
        return None
    day, hour, minute, message = match.groups()
    try:
        due = now.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
        if day and "/" in day:
            date = datetime.strptime(day, "%d/%m/%Y").date()
            due = datetime.combine(date, due.time(), tzinfo=now.tzinfo)
        elif (day and day.lower().startswith("amanh")) or (not day and due <= now):
            due += timedelta(days=1)
    except ValueError:
        return "Data ou hora inválida. Use DD/MM/AAAA HH:MM."
    if due <= now:
        return "Esse horário já passou. Escolha um horário futuro."
    stamp = due.astimezone(UTC).isoformat()
    ident = memory.add_item(
        "lembrete",
        message.strip(),
        stamp,
        preview=f"Criar lembrete para {due:%d/%m/%Y às %H:%M}\n{message.strip()}",
    )
    return f"Lembrete {ident} para {due:%d/%m/%Y às %H:%M}."
