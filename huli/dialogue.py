"""Referências da conversa. Só o texto atual pode disparar comandos."""

import re
from datetime import UTC, timedelta

from .recall import plain, search

# Apenas declarações independentes e inequívocas. Não inferimos relações de terceiros.
PROFILE = {
    "apelido": (
        r"(?:pode me chamar de|me chame de|meu nome [ée]|me chamo)",
        "Nome de uso",
        "Vou te chamar de {}.",
    ),
    "cidade": (r"(?:eu )?(?:moro em|estou morando em)", "Cidade onde moro", "Você mora em {}."),
    "esposa": (
        r"(?:minha esposa se chama|o nome da minha esposa [ée])",
        "Minha esposa",
        "Sua esposa se chama {}.",
    ),
    "marido": (
        r"(?:meu marido se chama|o nome do meu marido [ée])",
        "Meu marido",
        "Seu marido se chama {}.",
    ),
    "filho": (
        r"(?:meu filho se chama|o nome do meu filho [ée])",
        "Meu filho",
        "Seu filho se chama {}.",
    ),
    "filha": (
        r"(?:minha filha se chama|o nome da minha filha [ée])",
        "Minha filha",
        "Sua filha se chama {}.",
    ),
}
QUESTIONS = {
    "apelido": r"como (?:eu )?me chamo|qual (?:e )?o meu nome|qual (?:e )?meu nome|como voce me chama",
    "cidade": r"(?:em que cidade|onde|em qual cidade) (?:eu )?moro",
    **{
        key: rf"(?:como (?:se chama )?(?:a |o )?minh[ao] {key}(?: se chama)?|qual (?:e )?o nome d[ao] minh[ao] {key}|quem e (?:a |o )?minh[ao] {key})"
        for key in ("esposa", "marido", "filho", "filha")
    },
}


def profile_statement(text):
    candidate = re.sub(
        r"^(?:guarde que |guarde: |memorize que |na verdade,? |corrigindo,? |correção: ?)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    candidate = re.sub(r"^agora ", "", candidate, flags=re.IGNORECASE)
    for slot, (pattern, label, reply) in PROFILE.items():
        m = re.fullmatch(
            pattern + r" ([^\W\d_][^\W\d_'-]*(?:[ '\-][^\W\d_]+){0,5})[.!]?",
            candidate,
            re.IGNORECASE,
        )
        if (
            m
            and len(m[1]) <= 60
            and not re.search(
                r"\b(e|mas|ou|desde|porque|ate|sempre|hoje|agora|que|com|aqui|tambem|ha|so|quando|nao)\b",
                plain(m[1]),
            )
        ):
            return slot, label + ": " + m[1], reply.format(m[1])


def name_for(memory, default):
    value = memory.profile("apelido")
    return value.removeprefix("Nome de uso: ").strip()[:60] or default


def profile_answer(text, memory, default):
    key = plain(text).rstrip("?.! ")
    for slot, pattern in QUESTIONS.items():
        if re.fullmatch(pattern, key):
            record = memory.profile(slot)
            if slot == "apelido":
                return f"Você é {name_for(memory, default)}."
            if record:
                _, label, reply = PROFILE[slot]
                if record.startswith(label + ": "):
                    return reply.format(record[len(label) + 2 :])
                return "Tenho este registro seu: " + record


def recap(memory, topic):
    history = memory.history(4, topic)
    if not history:
        return "Ainda não tenho uma conversa salva neste assunto. Por onde começamos?"
    return "Foi aqui que paramos, do mais antigo ao mais recente.\n" + "\n".join(
        f"Você · {question['content'][:160]}\nResposta · {reply['content'][:300]}"
        for question, reply in zip(history[::2], history[1::2])
    )


def recall_command(text, memory, topic):
    key = plain(text).rstrip("?.! ")
    if key in {
        "onde paramos",
        "em que ponto paramos",
        "retomar conversa",
        "resumo da conversa",
        "resuma nossa conversa",
        "do que estavamos falando",
    }:
        return recap(memory, topic)
    if key in {"guarde isso", "guarde essa resposta", "salve sua ultima resposta como nota"}:
        turns = memory.history(1, topic, budget=64000, display=True)
        if not turns:
            return "Qual informação você quer guardar? Use “guarde” seguido do texto."
        ident = memory.add_item("nota", turns[-1]["content"])
        return f"Nota {ident} salva com minha última resposta."
    if key in {"o que voce sabe sobre mim", "o que voce lembra de mim", "meu perfil"}:
        rows = memory.list(10, kind="fato") + memory.list(10, kind="preferência")
        return (
            "\n".join(f"#{r['id']} · {r['text'][:200]}" for r in rows)
            or "Ainda não tenho fatos ou preferências registrados."
        )
    if m := re.fullmatch(
        r"(fixe|fixar|desfixe|desfixar) (?:a )?mem[oó]ria (\d{1,15})[.!]?", text, re.IGNORECASE
    ):
        enabled = m[1].lower().startswith("fix")
        if memory.pin(int(m[2]), enabled):
            return "Memória fixada." if enabled else "Memória desafixada."
        return "Não encontrei essa memória."
    if m := re.fullmatch(
        r"(?:(?:busque|pesquise|buscar|procure|encontre) (?:nas )?mem[oó]rias(?: sobre| por)?|(?:voc[eê] )?lembra (?:do que falamos |da nossa conversa )?sobre|o que (?:j[aá] )?(?:falamos|conversamos) sobre)[: ]+(.+)",
        text,
        re.IGNORECASE,
    ):
        query = m[1].rstrip(".?!")
        rows = search(memory, query, topic=topic, limit=6)
        return (
            "\n".join(f"#{r['id']} · {r['text'][:500]}" for r in rows)
            or "Não encontrei registros sobre isso neste assunto."
        )
    if key in {"memorias fixadas", "minhas memorias fixadas"}:
        rows = search(memory, "", topic=topic, pinned=True, limit=30)
        return (
            "\n".join(f"#{r['id']} · {r['text'][:250]}" for r in rows)
            or "Você ainda não fixou memórias."
        )


def point_to(memory, topic, ident, now):
    expires = (now.astimezone(UTC) + timedelta(minutes=30)).isoformat()
    with memory.connect() as db:
        db.execute("DELETE FROM focus_item WHERE topic=?", (topic,))
        db.execute("DELETE FROM focus_memory WHERE expires<=?", (now.astimezone(UTC).isoformat(),))
        db.execute(
            "INSERT OR REPLACE INTO focus_memory VALUES(?,?,?)", (topic, int(ident), expires)
        )


def reference(memory, topic, now):
    with memory.connect() as db:
        row = db.execute(
            """SELECT m.text FROM memory m JOIN focus_memory f ON f.record=m.id
            WHERE f.topic=? AND f.expires>? AND m.kind!='conversa'""",
            (topic, now.astimezone(UTC).isoformat()),
        ).fetchone()
        return row[0][:400] if row else ""


def focus(memory, topic, now):
    with memory.connect() as db:
        return db.execute(
            """SELECT i.id,i.kind,i.text,i.due,i.done FROM items i
            JOIN focus_item f ON f.item=i.id WHERE f.topic=? AND f.expires>?""",
            (topic, now.astimezone(UTC).isoformat()),
        ).fetchone()


def remember_item(memory, topic, source, answer, now):
    """O ponteiro só guarda o ID. Uma edição fica visível e excluir não deixa uma cópia."""
    if source in {"memória", "projetos"}:
        ident = re.search(
            r"^(?:Memória |Projeto [^\n]+ atualizado\. Memória |[^\n]+\n#)(\d{1,15})\b", answer
        )
        if ident:
            point_to(memory, topic, ident[1], now)
        return
    if source not in {"tarefas", "notas", "organização", "horários", "lembretes"}:
        return
    match = re.match(
        r"^(Tarefa|Nota|Lembrete) (\d{1,15}) (?:criada|salva|para|adiado|priorizada|com prazo|atualizada|reaberta)\b",
        answer,
    )
    with memory.connect() as db:
        db.execute("DELETE FROM focus_memory WHERE topic=?", (topic,))
        db.execute(
            "DELETE FROM focus_item WHERE topic=? OR expires<=?",
            (topic, now.astimezone(UTC).isoformat()),
        )
        if match:
            expires = (now.astimezone(UTC) + timedelta(minutes=30)).isoformat()
            db.execute("INSERT INTO focus_item VALUES(?,?,?)", (topic, int(match[2]), expires))


def resolve(text, memory, topic, now):
    """Resolve apenas estes verbos locais. Nunca reinterpreta texto recuperado."""
    m = re.fullmatch(
        r"(priorize|conclua|finalize|transforme|adie|prazo) (?:d?ess[ea]|d?est[ea]|[ad]a? [úu]ltima|o [úu]ltimo) (tarefa|nota|lembrete)(.*)",
        text,
        re.IGNORECASE,
    )
    if not m:
        return text, None
    row = focus(memory, topic, now)
    if not row or row["kind"] != m[2].lower() or row["done"]:
        return text, "Qual é o número do item? Consulte tarefas, notas ou lembretes para conferir."
    return f"{m[1]} {m[2]} {row['id']}{m[3]}", None
