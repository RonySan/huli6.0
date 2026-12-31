"""Consultas do caixa. Somente o SQLite fornece números para estas respostas."""

import re
from datetime import timedelta

from ..recall import plain


def money(value):
    main, frac = divmod(abs(value), 100)
    sign = "−" if value < 0 else ""
    integer = f"{main:,}".replace(",", ".")
    return f"{sign}R$ {integer},{frac:02d}"


def totals(db, month, day=""):
    row = db.execute(
        """SELECT coalesce(sum(CASE WHEN cents>0 THEN cents END),0),
        coalesce(sum(CASE WHEN cents<0 THEN -cents END),0)
        FROM ledger WHERE month=? AND cancelled=0 AND (?='' OR substr(created,1,10)=?)""",
        (month, day, day),
    ).fetchone()
    return row[0], row[1]


def allowance(db, month, spent):
    target = db.execute("SELECT cents FROM limits_monthly WHERE month=?", (month,)).fetchone()
    if target is None:
        return ""
    remaining = target[0] - spent
    if remaining < 0:
        return f"\nOrçamento ultrapassado em {money(-remaining)}."
    return f"\nDisponível no orçamento de {money(target[0])} · {money(remaining)}."


# Separar a intenção de consulta evita mandar a pergunta para geração de texto.
FINANCIAL = re.compile(
    r"\b(?:despesas?|gastos?|gastei|gastamos|gastar|paguei|pagamos|recebi|recebemos|entradas?|receitas?|lancamentos?|"
    r"saldo|extrato|balanco|orcamento|financas|financeir[ao]s?|dinheiro|renda|"
    r"meus ganhos|(?:quanto|o que) (?:me )?(?:sobrou|entrou|saiu|ganhei|restou))\b"
)
REQUEST = re.compile(
    r"^(?:e |entao )?(?:quanto|quantos|quantas|qual|quais|como|onde|quando|tem|tenho|"
    r"mostre|mostrar|liste|ver|confira|consulte|veja|voce|vc|me|diga|fala|fale|eu|"
    r"lembra|lembre|o que|o valor|valor|resumo|total|meu|minhas?|meus|foi|"
    r"apagar|apague|remova|remover|excluir|exclua|estorne|estornar|cancelar|cancele)\b"
)
REMOVE = re.compile(
    r"\b(?:apagar|apague|remova|remover|excluir|exclua|estorne|estornar|cancelar|cancele)\b"
)
MONTH = r"(?:(?:do|neste|nesse|deste|desse|este|esse|no|o) )?mes(?: atual| passado| anterior)?"
PERIOD = re.compile(r"\b(?:ate hoje|hoje|ontem|" + MONTH + r")\b")
ENTRY = r"(?:lancamento|despesa|gasto|receita|entrada)"
HINT = (
    "Posso consultar o caixa de hoje, ontem, deste mês ou do mês passado. Qual período você quer?"
)


def _period(key, now):
    if re.search(
        r"\b(?:semana|ano|amanha|meses|dias|trimestre|semestre|desde|janeiro|fevereiro|"
        r"marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b"
        r"|\d+[/\-]\d+",
        key,
    ):
        return None
    periods = PERIOD.findall(key)
    if len(periods) > 1:
        return None
    name = periods[0].strip() if periods else ""
    date = now.date()
    if name.endswith(("passado", "anterior")):
        date = date.replace(day=1) - timedelta(days=1)
    if name == "ontem":
        date -= timedelta(days=1)
    day = date.isoformat() if name in {"hoje", "ontem"} else ""
    return date.strftime("%Y-%m"), day, date.strftime("%d/%m/%Y" if day else "%m/%Y")


def _description(key):
    """Recorta a descrição livre de 'despesa de luz' ou 'gastei no mercado'."""
    clean = " ".join(PERIOD.sub(" ", key).split())
    clean = re.sub(
        r"\b(despesa|gasto|entrada|lancamento) que (?:eu |voce |a gente )?"
        r"(?:fiz|fizemos|anotei|anotou|registrei|registrou|lancei|lancou|cadastrei|cadastrou)\b",
        r"\1",
        clean,
    )
    match = re.search(
        r"\b(?:despesas?|gastos?|lancamentos?|entradas?|receitas?|gastei|gastamos|paguei|pagamos|recebi|recebemos)"
        r"(?: (?:r\$ *)?\d+(?:[.,]\d+)?(?: reais| real)?)?"
        r" (?:com|em|no|na|de|do|da|por|para|pro|pra|pelo|pela) (?:[oa] )?(.+)",
        clean,
    )
    if not match:
        # Aceita também a descrição logo depois do tipo, como “despesa mercado”.
        match = re.search(r"\b(?:despesa|gasto|entrada|lancamento) (?:chamad[oa] )?(.+)", clean)
        if not match or re.match(
            r"(?:r\$|\d|#|foi|que|registrad[oa]|mais|total|atual|mensal|ficou|do |da |de |com |em |no |na |quanto)",
            match[1],
        ):
            return ""
    label = re.split(
        r"\b(?:que|por favor|foi|registrad[ao]s?|mesmo|ne|confere|de quanto|no valor)\b", match[1]
    )[0]
    label = label.strip(' .!?,:;“”"')
    return "" if label in {"dinheiro", "total", "tudo"} else label


def _detail(row):
    label = "Despesa" if row["cents"] < 0 else "Entrada"
    state = " · estornado" if row["cancelled"] else ""
    date = "/".join(reversed(row["created"][:10].split("-")))
    return (
        f"{label} #{row['id']} · {date} · {row['description']} · {money(abs(row['cents']))}{state}"
    )


def _entries(db, key, month, day, description):
    # Um ID identifica uma linha em qualquer mês, inclusive após um estorno.
    numbered = re.search(r"\b" + ENTRY + r" (?:numero |#|no )?(\d{1,15})\b(?![.,]\d)", key)
    if numbered and not re.search(r"\b(?:gastei|recebi)\b", key):
        row = db.execute("SELECT * FROM ledger WHERE id=?", (int(numbered[1]),)).fetchone()
        return _detail(row) if row else "Não encontrei esse lançamento."
    conditions = ["cancelled=0"]
    args = []
    # Um registro específico pode pertencer a um mês anterior. Os totais são mensais.
    if (
        PERIOD.search(key)
        or "mensal" in key
        or not re.search(r"\b(?:ultim[oa]|" + ENTRY + r")\b", key)
    ):
        conditions.append("month=?")
        args.append(month)
    if day:
        conditions.append("substr(created,1,10)=?")
        args.append(day)
    if re.search(r"\b(?:despesas?|gastos?|gastei|gastamos|paguei|pagamos)\b", key):
        conditions.append("cents<0")
    elif re.search(r"\b(?:receitas?|entradas?|recebi|recebemos)\b", key):
        conditions.append("cents>0")
    if description:
        db.create_function("normal", 1, lambda value: " ".join(re.findall(r"\w+", plain(value))))
        conditions.append("instr(' '||normal(description)||' ', ' '||normal(?)||' ')>0")
        args.append(description)
    where = " AND ".join(conditions)
    latest = re.search(r"\bultim[oa]\b", key)
    rows = db.execute(
        "SELECT * FROM ledger WHERE " + where + " ORDER BY id DESC LIMIT 6", args
    ).fetchall()
    if not rows:
        return "Não encontrei um lançamento ativo com esses dados."
    if len(rows) == 1 or latest:
        return _detail(rows[0])
    count, amount, low, high = db.execute(
        "SELECT count(*),sum(cents),min(cents),max(cents) FROM ledger WHERE " + where, args
    ).fetchone()
    label = "Saldo" if low < 0 < high else "Total"
    summary = f"{count} lançamentos. {label} {money(amount if label == 'Saldo' else abs(amount))}."
    return "\n".join([summary, *(_detail(row) for row in rows[:5])])


def _is_question(key, text):
    if not FINANCIAL.search(key):
        return False
    if re.search(
        r"\b(?:horas?|minutos?|dias? de trabalho|chamadas?|mensagens?|quanto tempo)\b", key
    ) and re.search(r"\b(?:gastei|recebi)\b", key):
        return False
    if re.match(
        r"^(?:receita (?:de|para)|como (?:fazer|criar|montar|preparar)|quanto custa|pesquise|anote|guarde|memorize|prefiro|nota|tarefa)\b",
        key,
    ):
        return False
    if REMOVE.search(key):
        return True
    if re.search(r"\b(?:receita|entrada|lancamento|recebi)\b", key) and not re.search(
        r"\b(?:meu|minha|financeir[oa]|dinheiro|valor|quanto|mes|caixa|extrato|reais|ultim[oa]|estornar|apagar)\b|r\$|\d",
        key,
    ):
        return False
    return bool(
        REQUEST.match(key)
        or re.match(
            r"^(?:balanco|saldo|extrato|financas|orcamento|gastos|despesas?|lancamento|entradas|receitas)\b",
            key,
        )
        or "?" in text
        or re.search(r"\b(?:ne|confere|certo|correto|foi isso)$", key)
    )


def query(text, memory, now):
    key = " ".join(plain(text).split()).rstrip("?.! ")
    if not _is_question(key, text):
        return None
    if REMOVE.search(key):
        return "Confira o número no extrato. Para retirar dos totais, diga “estornar lançamento” seguido do número."
    if re.search(r"\b(?:banco|bancari[oa]|pix|cartao|nubank|conta corrente|openai|api)\b", key):
        return "Só consigo conferir o caixa manual da HULI. Consulte o serviço correspondente para obter o saldo externo."
    if re.search(r"\b(?:se eu|simule|previsao|vou gastar|posso comprar|maior|menor|media)\b", key):
        return "Para conferir os valores já registrados, peça “balanço do mês” ou informe uma descrição de despesa."
    period = _period(key, now)
    if not period:
        return HINT
    month, day, label = period
    description = _description(key)
    with memory.connect() as db:
        db.execute("BEGIN")
        if description or re.search(r"\b(?:ultim[oa]|" + ENTRY + r")\b", key):
            return _entries(db, key, month, day, description)
        return _statement(db, key, month, day, label)


def _statement(db, key, month, day, label):
    income, spent = totals(db, month, day)
    budget = "" if day else allowance(db, month, spent)
    detailed = re.fullmatch(
        r"(?:meu )?(?:balanco|extrato|saldo|gastos) (?:do|deste) mes|quanto gastei (?:este|esse) mes",
        key,
    )
    if not detailed and re.search(r"\b(?:orcamento|limite|posso gastar|pode gastar)\b", key):
        if day:
            return "O orçamento é mensal. Pergunte “qual é meu orçamento do mês?”"
        if not budget:
            return f"Nenhum orçamento cadastrado em {label}."
    if not detailed and not income and not spent and not budget:
        return f"Nenhum lançamento ativo em {label}."
    lines = [
        f"{label} · Entradas {money(income)} · Despesas {money(spent)}",
        f"Saldo {money(income - spent)}" + budget,
    ]
    if detailed or re.search(r"\b(?:extrato|lancamentos|balanco)\b", key):
        rows = db.execute(
            """SELECT * FROM ledger WHERE month=? AND cancelled=0
               AND (?='' OR substr(created,1,10)=?) ORDER BY id DESC LIMIT 15""",
            (month, day, day),
        ).fetchall()
        if rows:
            lines.append("Lançamentos mais recentes")
        for row in rows:
            lines.append(f"{row['id']} · {row['description']} · {money(row['cents'])}")
    return "\n".join(lines)
