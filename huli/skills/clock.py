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
        r"(?:hora|horas|que horas s[aã]o(?: agora)?|que hora [eé]|"
        r"data|data e hora|que dia [eé] hoje|qual (?:[eé] )?a data(?: de hoje)?)[?.!]*",
        text,
        re.IGNORECASE,
    ):
        return f"Hoje é {DAYS[now.weekday()]}, {now:%d/%m/%Y}. São {now:%H:%M}."
