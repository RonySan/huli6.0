import re

NAME = "memória"
DESCRIPTION = "Guardar fatos e preferências, consultar, corrigir ou excluir registros"
EXAMPLE = (
    "Guarde: estudo Python • prefiro: respostas curtas • memórias • "
    "corrigir memória 1: estudo SQL • apagar memória 1 • onde paramos? • "
    "fixe a memória 2 • busque nas memórias café • o que você sabe sobre mim?"
)


def run(text, memory, now, topic=""):
    save = re.fullmatch(
        r"(guarde(?: que)?|(?:me )?lembre(?:-se)? que|memorize(?: que)?|grave que|prefiro|prefer[eê]ncia)[: ]+(.+)",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if save:
        if re.search(
            r"\b(?:meu|minha) (?:esposa|marido|filh[oa]|sogr[oa]|pai|m[ãa]e) se chama\b", text, re.I
        ):
            return "Não executei nada. Confirme um nome e parentesco por vez."
        kind = "preferência" if save[1].lower().startswith("pref") else "fato"
        value = save[2].strip()
        if not value or value.casefold() == "que":
            return "Não executei nada. Diga “guarde que” e o fato completo."
        ident = memory.add(kind, value, topic)
        return f"Memória {ident} salva como {kind} · {topic or 'Geral'}\n{value}"
    if re.fullmatch(r"(?:(?:ver|listar|minhas) )?mem[oó]rias[?.]?", text, re.IGNORECASE):
        return (
            "\n".join(f"{r['id']} · {r['kind']} · {r['text'][:240]}" for r in memory.list(20))
            or "Nenhuma memória salva."
        )
    update = re.fullmatch(
        r"corrigir mem[oó]ria (\d{1,15}):\s*(.+)", text, re.IGNORECASE | re.DOTALL
    )
    if update:
        if memory.correct(int(update[1]), update[2].strip()):
            return f"Memória {update[1]} corrigida · {update[2].strip()}"
        return "Memória não encontrada."
    remove = re.fullmatch(r"(?:apagar|esquecer) mem[oó]ria (\d{1,15})", text, re.IGNORECASE)
    if remove:
        if memory.delete(int(remove[1])):
            return f"Memória {remove[1]} apagada."
        return "Memória não encontrada."
    if re.fullmatch(r"apagar todas as mem[oó]rias", text, re.IGNORECASE):
        return (
            "Para apagar fatos, preferências e histórico, digite apagar todas as memórias CONFIRMO."
        )
    if re.fullmatch(r"apagar todas as mem[oó]rias CONFIRMO", text, re.IGNORECASE):
        return f"Registros apagados: {memory.delete()}."
