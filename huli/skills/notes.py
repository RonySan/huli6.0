import re

NAME = "notas"
DESCRIPTION = "Anotar, consultar e excluir notas"
EXAMPLE = "Anote: verificar o portão • notas • apagar nota 2"


def run(text, memory, now):
    match = re.fullmatch(r"(?:anote|nota|anotar)[: ]+(.+)", text, re.IGNORECASE | re.DOTALL)
    if match:
        ident = memory.add_item("nota", match[1].strip())
        return f"Nota {ident} salva · {match[1].strip()}"
    if re.fullmatch(r"(?:(?:listar|minhas) )?(?:notas|anotações)[?.]?", text, re.IGNORECASE):
        rows = memory.items("nota")
        return "\n".join(f"{r['id']} · {r['text']}" for r in rows) or "Nenhuma nota salva."
    match = re.fullmatch(r"apagar nota (\d{1,15})", text, re.IGNORECASE)
    if match:
        if memory.finish("nota", int(match[1])):
            return f"Nota apagada. O registro {match[1]} saiu das notas."
        return "Não encontrei essa nota."
