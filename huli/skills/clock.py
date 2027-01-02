import re

from ..recall import plain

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
    key = re.sub(r"[?!,.:;/]+", " ", plain(text))
    key = " ".join(key.split()).removesuffix(" por favor")
    part = (
        r"(?:(?:me )?(?:diga|fala|fale|informe)|voce sabe|pode me dizer)?\s*"
        r"(?:(?:qual|quais)(?: e| sao)? )?(?:a |as )?"
        r"(?:horas?|que horas? (?:sao|e)|data|que dia(?: e)?|dia de hoje)"
        r"(?: de hoje| hoje| agora| atual)?"
    )
    if re.fullmatch(part + r"(?:(?: e | ou | )" + part + ")?", key):
        return f"Hoje é {DAYS[now.weekday()]}, {now:%d/%m/%Y}. São {now:%H:%M}."
