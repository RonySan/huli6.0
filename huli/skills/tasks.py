import re

from .organization import format_task

NAME = "tarefas"
DESCRIPTION = "Criar, listar e concluir tarefas"
EXAMPLE = "Tarefa: trocar a lâmpada • tarefas • concluir tarefa 1"


def run(text, memory, now):
    match = re.fullmatch(
        r"(?:nova tarefa|adicionar tarefa|tarefa)[: ]+(.+)", text, re.IGNORECASE | re.DOTALL
    )
    if match:
        ident = memory.add_item("tarefa", match[1].strip())
        return f"Tarefa {ident} criada."
    if re.fullmatch(r"(?:(?:listar|minhas|lista de) )?tarefas[?.]?", text, re.IGNORECASE):
        rows = memory.items("tarefa")
        return "\n".join(format_task(r, now.tzinfo) for r in rows) or "Nenhuma tarefa pendente."
    match = re.fullmatch(
        r"(?:concluir|conclua|finalize|terminei) (?:a )?tarefa (\d{1,15})[.!]?", text, re.IGNORECASE
    )
    if match:
        if memory.finish("tarefa", int(match[1])):
            return "Tarefa concluída."
        return "Não encontrei essa tarefa pendente."
