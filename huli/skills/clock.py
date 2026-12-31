import re

NAME = "relógio"
DESCRIPTION = "Data e hora no fuso do servidor"
EXAMPLE = "Que horas são?"
DAYS = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)


def run(text, memory, now):
    if re.fullmatch(
        r"(?:(?:me (?:diga|fala) |voc[eê] sabe )?(?:hora|horas|que horas? s[aã]o|"
        r"que hora [eé]|qual (?:[eé] )?a hora)(?: agora)?|"
        r"data|data e hora|que dia [eé] hoje|qual (?:[eé] )?a data(?: de hoje)?)"
        r"(?:,? por favor)?[\s?.!]*",
        text,
        re.IGNORECASE,
    ):
        return f"Hoje é {DAYS[now.weekday()]}, {now:%d/%m/%Y}. São {now:%H:%M}."
