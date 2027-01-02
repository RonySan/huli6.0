"""Referências da conversa. Só o texto atual pode disparar comandos."""

import re
from datetime import UTC, timedelta

from .recall import plain, search, terms

# Apenas declarações independentes e inequívocas. Não inferimos relações de terceiros.
PROFILE = {
    "apelido": (
        r"(?:pode me chamar de|me chame de|meu nome [ée]|me chamo)",
        "Nome de uso",
        "Vou te chamar de {}.",
    ),
    "cidade": (r"(?:eu )?(?:moro em|estou morando em)", "Cidade onde moro", "Você mora em {}."),
}

FAMILY = ("esposa", "marido", "filho", "filha", "sogra", "sogro", "pai", "mãe")
for relation in FAMILY:
    female = relation in {"esposa", "filha", "sogra", "mãe"}
    mine, yours, article = ("minha", "Sua", "da") if female else ("meu", "Seu", "do")
    spelling = "m[ãa]e" if relation == "mãe" else relation
    PROFILE[relation] = (
        rf"(?:{mine} {spelling} se chama|(?:o )?nome {article} {mine} {spelling} [ée])",
        f"{mine.capitalize()} {relation}",
        f"{yours} {relation} se chama {{}}.",
    )

QUESTIONS = {
    "apelido": r"como (?:eu )?me chamo|qual (?:e )?o meu nome|qual (?:e )?meu nome|como voce me chama",
    "cidade": r"(?:em que cidade|onde|em qual cidade) (?:eu )?moro",
    **{
        key: rf"(?:como (?:se chama |chama )?(?:a |o )?(?:minha|meu) {plain(key)}(?: se chama)?|"
        rf"qual (?:e )?(?:o )?nome d[ao] (?:minha|meu) {plain(key)}|quem e (?:a |o )?(?:minha|meu) {plain(key)})"
        for key in FAMILY
    },
}

# O pedido precisa começar um trecho próprio. Evita interpretar "não grave",
# citações, texto de arquivo ou uma pergunta como uma ordem de gravação.
SAVE = re.compile(
    r"^(?:(?:ali[aá]s|por favor)\s+)?(?:grava|grave|guarde|guarda|memorize|salve)"
    r"\b(?:\s+(?:a[ií]|isso|tamb[eé]m|em|hein|que)){0,5}[\s:]+",
    re.IGNORECASE,
)
SEPARATOR = re.compile(
    r"([,;.!?\n]+|\s+e\s+(?=(?:(?:o )?nome d[ao] )?(?:minha|meu) \w+ (?:se chama|[ée])\b))",
    re.IGNORECASE,
)


def display_name(value):
    if not value.islower():
        return value
    return " ".join(
        word if word in {"da", "de", "do", "dos", "das"} else word.title() for word in value.split()
    )


def family_request(text):
    """Separa declarações explícitas do resto da conversa sem executar o texto restante."""
    if len(text) > 3000 or not re.search(r"\b(?:minha|meu)\b", text, re.I):
        return {}, text
    if re.search(r"\bnao (?:grave|grava|guarde|memorize|salve|registre)\b", plain(text)):
        return {}, text
    if re.search(r'["“”‘’«»\x60]', text) or re.match(
        r"^(?:anote|nota|escreva|reescreva|traduza|repita|crie|leia|envie|edite|rascunhe|mensagem|exemplo|openai|pesquise|busque|nao)\b",
        plain(text),
    ):
        return {}, text
    # A transcrição de voz às vezes omite a vírgula ou a insere depois de “grava aí”.
    normalized = re.sub(r"\s+", " ", text.strip().replace("\n", ";"))
    normalized = re.sub(
        r"\s+(?=ali[aá]s (?:grave|grava|guarde|memorize)\b)", ", ", normalized, flags=re.I
    )
    normalized = re.sub(
        r"\b(grave|grava|guarde|memorize)( a[ií]| isso tamb[eé]m)?,\s+(?=(?:o nome|minha|meu) )",
        r"\1\2 ",
        normalized,
        flags=re.I,
    )
    normalized = re.sub(
        r"\bt[aá] bom (?=precisamos|vamos|o que|qual|como)", "tá bom? ", normalized, flags=re.I
    )
    parts = SEPARATOR.split(normalized)
    updates = {}
    remaining = []
    for index in range(0, len(parts), 2):
        piece = parts[index].strip()
        punctuation = parts[index + 1] if index + 1 < len(parts) else ""
        command = SAVE.match(piece)
        candidate = piece[command.end() :] if command else piece
        clean = re.sub(r"\s+(?:t[aá] bom|t[aá]|ok|por favor|certo)$", "", candidate, flags=re.I)
        # "Tá bom?" depois de um pedido explícito tem valor de confirmação.
        can_save = "?" not in punctuation or (command and clean != candidate)
        if (
            punctuation.strip().lower() == "e"
            and index + 3 < len(parts)
            and "?" in parts[index + 3]
        ):
            can_save = False
        if can_save and (command or updates or index == 0):
            parsed = profile_statement(clean, explicit=bool(command))
            if parsed and parsed[0] in FAMILY:
                slot, record, reply = parsed
                if slot in updates and updates[slot][0] != record:
                    return {}, text
                updates[slot] = (record, reply)
                continue
        if piece and plain(piece) not in {"alias", "ta bom", "ok", "por favor"}:
            remaining.append(piece + punctuation.strip())
    if not updates:
        return {}, text
    return updates, " ".join(remaining).strip(" ,;.")


def profile_statement(text, *, explicit=False):
    candidate = re.sub(
        r"^(?:guarde que |guarde: |memorize que |na verdade,? |corrigindo,? |correção: ?)",
        "",
        text,
        flags=re.IGNORECASE,
    )
    candidate = re.sub(r"^agora ", "", candidate, flags=re.IGNORECASE)
    # Outra ordem comum na fala. Um papel confirmado continua usando o mesmo ID.
    reverse = re.fullmatch(
        r"(?:(?:a|o) )?([^\W\d_][^\W\d_'-]*(?: [^\W\d_'-]+){0,4}) [ée] (?:a |o )?"
        r"((?:meu|minha) [^\W\d_]+)[.!]?",
        candidate,
        re.I,
    )
    if (
        reverse
        and (explicit or reverse[1].istitle())
        and not re.search(
            r"\b(?:quem|essa|esse|aquele|aquela|diz|diga|acho|ou|talvez|se|que|nao|ela|ele|voce|isso|e|"
            r"repita|traduza|anote|leia|escreva|crie|exemplo|envie|grave|guarde|memorize|pesquise)\b",
            plain(reverse[1]),
        )
    ):
        for relation in FAMILY:
            if plain(PROFILE[relation][1]) == plain(reverse[2]):
                candidate = f"{PROFILE[relation][1]} se chama {reverse[1]}"
                break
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
                r"\b(e|mas|ou|desde|porque|ate|sempre|hoje|agora|que|com|aqui|tambem|ha|so|"
                r"quando|nao|se|talvez|amanha|preciso|precisamos|vamos|como|onde|por|voce|"
                r"ela|ele|pra|para|me|qual|pode|quero|muito|ta)\b",
                plain(m[1]),
            )
        ):
            value = display_name(m[1]) if slot in FAMILY else m[1]
            return slot, label + ": " + value, reply.format(value)


def name_for(memory, default):
    value = memory.profile("apelido")
    return value.removeprefix("Nome de uso: ").strip()[:60] or default


def _profile_reply(slot, memory, default):
    if slot == "apelido":
        return f"Você é {name_for(memory, default)}."
    record = memory.profile(slot)
    _, label, reply = PROFILE[slot]
    if record.startswith(label + ": "):
        return reply.format(record[len(label) + 2 :])
    if record:
        return "Tenho este registro seu: " + record
    if slot in FAMILY:
        relative = label.lower().replace("minha", "sua").replace("meu", "seu")
        return f"Ainda não tenho o nome de {relative}."


def profile_answer(text, memory, default):
    key = plain(text).rstrip("?.! ")
    key = re.sub(r"^(?:(?:voce|vc) (?:lembra|sabe)|me lembra|pode me dizer) ", "", key)
    if re.fullmatch(
        r"(?:como se chamam|quais (?:sao )?(?:os )?nomes|qual (?:e )?o nome) .+ e .+", key
    ):
        slots = [
            slot for slot in FAMILY if re.search(r"\b(?:minha|meu) " + plain(slot) + r"\b", key)
        ]
        if len(slots) > 1:
            return " ".join(_profile_reply(slot, memory, default) for slot in slots)
    for slot, pattern in QUESTIONS.items():
        if re.fullmatch(pattern, key):
            return _profile_reply(slot, memory, default)


def recap(memory, topic):
    history = memory.history(4, topic)
    if not history:
        return "Ainda não tenho uma conversa salva neste assunto. Por onde começamos?"
    return "Foi aqui que paramos, do mais antigo ao mais recente.\n" + "\n".join(
        f"Você · {question['content'][:160]}\nResposta · {reply['content'][:300]}"
        for question, reply in zip(history[::2], history[1::2])
    )


def _recall_results(memory, topic, query, prefer_facts=False):
    rows = search(memory, query, topic=topic, limit=6, prefer_records=prefer_facts)
    if not rows:
        return "Não encontrei registros sobre isso neste assunto."
    header = ""
    if prefer_facts:
        facts = [r for r in rows if r["kind"] != "conversa"]
        if facts:
            rows = facts
        else:
            header = "Encontrei no histórico deste assunto.\n"
    return header + "\n".join(f"#{r['id']} · {r['text'][:500]}" for r in rows)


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
    if m := re.fullmatch(r"(?:o que|oq) (?:voce |vc )?(?:ja )?sabe sobre (.+)", key):
        query = re.sub(r"^(?:a|o|as|os|um|uma) ", "", m[1])
        if not terms(query):
            return "Informe o assunto do fato que deseja consultar."
        rows = search(memory, query, kind="fato", all_terms=True, limit=12)
        # O nome do assunto pode ser a única ligação entre a pergunta e o fato.
        with memory.connect() as db:
            db.create_function("plain", 1, plain)
            by_topic = db.execute(
                """SELECT id, text, topic, pinned FROM memory
                WHERE kind='fato' AND plain(topic)=?
                ORDER BY pinned DESC,id DESC LIMIT 6""",
                (query,),
            ).fetchall()
        ids = {row["id"] for row in rows}
        rows.extend(row for row in by_topic if row["id"] not in ids)
        rows.sort(key=lambda r: (r["topic"] != topic, not r["pinned"]))
        return (
            "\n".join(f"#{r['id']} · {r['topic'] or 'Geral'} · {r['text']}" for r in rows[:6])
            or "Não encontrei fatos guardados sobre esse assunto."
        )
    # Uma resposta antiga do modelo não é comprovante de um lançamento.
    if re.match(
        r"^(?:(?:o que |do que |oq )?(?:voce |vc )?(?:se )?(?:lembra|recorda)|o que (?:eu )?te pedi)\b",
        key,
    ) and re.search(r"\b(?:despesas?|gastos?|saldo|lancamentos?|gastei|recebi)\b", key):
        return None
    if m := re.fullmatch(
        r"(fixe|fixar|desfixe|desfixar) (?:a )?mem[oó]ria (\d{1,15})[.!]?", text, re.IGNORECASE
    ):
        enabled = m[1].lower().startswith("fix")
        if memory.pin(int(m[2]), enabled):
            return f"Memória {m[2]} fixada." if enabled else f"Memória {m[2]} desafixada."
        return "Não encontrei essa memória."
    explicit = re.fullmatch(
        r"(?:busque|pesquise|buscar|procure|encontre) (?:nas )?memorias(?: sobre| por)?[: ]+(.+)",
        key,
    )
    if explicit:
        return _recall_results(memory, topic, explicit[1])
    natural = re.fullmatch(
        r"(?:(?:o que |do que |oq )?(?:voce |vc |tu )?(?:se )?"
        r"(?:lembra|recorda|guardou|memorizou|salvou)(?: do que falamos| da nossa conversa)? |"
        r"o que (?:ja )?(?:falamos|conversamos) sobre |"
        r"o que (?:eu )?(?:te )?pedi (?:para |pra |que voce )(?:guardar|gravar|memorizar) )"
        r"(?:sobre[: ]+|a respeito |em relacao )?(?:do |da |de |dos |das |ao |a |o )?(.+)",
        key,
    )
    if natural:
        query = re.sub(r"^(?:meu |nosso |ultimo |do |da |o |a )+", "", natural[1])
        query = re.split(r" (?:que (?:eu |a gente |nos )?|por favor\b)", query)[0].strip()
        if query and query not in {"disso", "mim", "dele", "dela", "isso"}:
            return _recall_results(memory, topic, query, prefer_facts=True)
    if key in {"memorias fixadas", "minhas memorias fixadas"}:
        rows = search(memory, "", topic=topic, pinned=True, limit=30)
        return (
            "\n".join(f"#{r['id']} · {r['text'][:250]}" for r in rows)
            or "Você ainda não fixou memórias."
        )


def point_to(memory, topic, ident, now):
    """Um resultado ambíguo (ident=None) encerra a referência anterior."""
    expires = (now.astimezone(UTC) + timedelta(minutes=30)).isoformat()
    with memory.connect() as db:
        db.execute("DELETE FROM focus_item WHERE topic=?", (topic,))
        if ident is None:
            db.execute("DELETE FROM focus_memory WHERE topic=?", (topic,))
            return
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
    if re.match(r"^vence\b", text, re.I):
        row = focus(memory, topic, now)
        if not row or row["kind"] != "tarefa" or row["done"]:
            return (
                text,
                "Não executei nada. Diga o número da tarefa, como em “a tarefa 3 vence sexta”.",
            )
        return f"a tarefa {row['id']} {text}", None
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
