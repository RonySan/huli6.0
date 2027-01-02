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
        return f"Tarefa {ident} criada · {match[1].strip()}"
    if re.fullmatch(
        r"quantas tarefas(?: pendentes)? (?:eu )?tenho(?: pendentes| em aberto)?[\s?.!]*",
        text,
        re.IGNORECASE,
    ):
        with memory.connect() as db:
            count = db.execute(
                "SELECT count(*) FROM items WHERE kind='tarefa' AND done=0"
            ).fetchone()[0]
        return (
            "Você tem 1 tarefa pendente." if count == 1 else f"Você tem {count} tarefas pendentes."
        )
    if re.fullmatch(
        r"(?:(?:listar|liste|mostre|mostrar|me mostre|quais s[aã]o|lista de) )?"
        r"(?:as )?(?:minhas )?tarefas(?: pendentes| em aberto)?(?:,? por favor)?[\s?.!]*",
        text,
        re.IGNORECASE,
    ):
        rows = memory.items("tarefa")
        return "\n".join(format_task(r, now.tzinfo) for r in rows) or "Nenhuma tarefa pendente."
    match = re.fullmatch(
        r"(?:concluir|conclua|finalize|terminei) (?:a )?tarefa (\d{1,15})[.!]?", text, re.IGNORECASE
    )
    if match:
        if memory.finish("tarefa", int(match[1])):
            return f"Tarefa concluída. A tarefa {match[1]} saiu das pendências."
        return "Não encontrei essa tarefa pendente."
