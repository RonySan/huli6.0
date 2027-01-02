"""A primeira ferramenta que reconhece o comando responde.

As mãos (arquivos e comandos) vivem em huli/hands.py: leitura livre,
escrita e comando somente com aprovação do dono.
"""

import re

from .. import hands
from . import (
    calculator,
    clock,
    finances,
    memories,
    notes,
    organization,
    projects,
    reminders,
    schedule,
    shopping,
    tasks,
)

NEW_SKILLS = (organization, schedule, shopping, finances)
SKILLS = (clock, *NEW_SKILLS, reminders, tasks, notes, calculator, memories, projects)
ACTIONS = [
    {"group": skill.NAME, "name": name, "example": example}
    for skill in NEW_SKILLS
    for name, example in skill.ACTIONS
]


def dispatch(text, memory, now, topic=""):
    if re.fullmatch(
        r"(?:novidades|(?:novas )?a[cç][oõ]es|ajuda a[cç][oõ]es)[?.!]*", text, re.IGNORECASE
    ):
        return "ações", "\n".join(f"{action['name']} · {action['example']}" for action in ACTIONS)
    if re.fullmatch(r"ajuda|comandos", text, re.IGNORECASE):
        lines = [f"{s.DESCRIPTION}\n{s.EXAMPLE}" for s in SKILLS]
        lines.append(f"{hands.DESCRIPTION}\n{hands.EXAMPLE}")
        return "ajuda", "\n\n".join(lines)
    for skill in SKILLS:
        if skill is memories:
            result = skill.run(text, memory, now, topic)
        else:
            result = skill.run(text, memory, now)
        if result is not None:
            return skill.NAME, result
    return None
