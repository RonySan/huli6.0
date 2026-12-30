"""A primeira ferramenta que reconhece o comando responde.

As mãos (arquivos e comandos) vivem em huli/hands.py: leitura livre,
escrita e comando somente com aprovação do dono.
"""

import re

from .. import hands
from . import calculator, clock, memories, notes, projects, reminders, tasks

SKILLS = (clock, reminders, tasks, notes, calculator, memories, projects)


def dispatch(text, memory, now):
    if re.fullmatch(r"ajuda|comandos", text, re.IGNORECASE):
        lines = [f"{s.DESCRIPTION}\n{s.EXAMPLE}" for s in SKILLS]
        lines.append(f"{hands.DESCRIPTION}\n{hands.EXAMPLE}")
        return "ajuda", "\n\n".join(lines)
    for skill in SKILLS:
        result = skill.run(text, memory, now)
        if result is not None:
            return skill.NAME, result
    return None
