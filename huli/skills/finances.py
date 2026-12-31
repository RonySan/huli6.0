"""Livro-caixa local do mês. Todos os valores usam centavos inteiros."""

import re
from decimal import Decimal

NAME = "finanças"
DESCRIPTION = "Controlar entradas, despesas e limite de gastos do mês"
EXAMPLE = "Gastei 49,90 em mercado • recebi 250 por serviço • balanço do mês"
ACTIONS = [
    ("Registrar uma despesa", "Gastei R$ 49,90 em mercado"),
    ("Registrar uma entrada", "Recebi R$ 250,00 por serviço"),
    ("Fechar o balanço do mês", "Balanço do mês"),
    ("Controlar o orçamento", "Orçamento do mês: 2.500,00"),
    ("Estornar lançamento", "Estornar lançamento 1"),
]

VALUE = r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3}){1,2}(?:,\d{1,2})?|\d{1,9}(?:[.,]\d{1,2})?)(?: reais)?"


def cents(value):
    if "," in value or re.search(r"\.\d{3}$", value):
        value = value.replace(".", "")
    return int(Decimal(value.replace(",", ".")) * 100)


def money(value):
    main, frac = divmod(abs(value), 100)
    sign = "−" if value < 0 else ""
    integer = f"{main:,}".replace(",", ".")
    return f"{sign}R$ {integer},{frac:02d}"


def totals(db, month):
    row = db.execute(
        """SELECT coalesce(sum(CASE WHEN cents>0 THEN cents END),0),
        coalesce(sum(CASE WHEN cents<0 THEN -cents END),0)
        FROM ledger WHERE month=? AND cancelled=0""",
        (month,),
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


def run(text, memory, now):
    month = now.strftime("%Y-%m")
    if m := re.fullmatch(
        r"(gastei|recebi|despesa|receita|entrada):?\s*"
        + VALUE
        + r"\s+(?:(em|com|de|por|para) )?(.{1,180})",
        text,
        re.IGNORECASE,
    ):
        amount = cents(m[2])
        # “Recebi 3 chamadas” e “gastei 2 horas” são conversa, não valores.
        if (
            m[1].lower() in ("recebi", "gastei")
            and not m[3]
            and not re.search(r"R\$|\breais\b", text, re.IGNORECASE)
        ):
            return None
        description = m[4].strip().rstrip(".")
        if not amount or not description:
            return "Use um valor positivo e uma descrição."
        expense = m[1].lower() in ("gastei", "despesa")
        with memory.connect() as db:
            ident = db.execute(
                """INSERT INTO ledger(month,cents,description,created) VALUES(?,?,?,?)""",
                (month, -amount if expense else amount, description, now.isoformat()),
            ).lastrowid
            warning = allowance(db, month, totals(db, month)[1]) if expense else ""
        label = "Despesa" if expense else "Entrada"
        return (
            f"{label} registrada · lançamento {ident} · {money(amount)} · {description}" + warning
        )
    if m := re.fullmatch(
        r"(?:defina o )?(?:or[cç]amento do m[eê]s|limite mensal de gastos):?\s*" + VALUE + r"[.!]?",
        text,
        re.IGNORECASE,
    ):
        amount = cents(m[1])
        if not amount:
            return "Escolha um orçamento positivo."
        with memory.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO limits_monthly(month,cents) VALUES(?,?)", (month, amount)
            )
            return f"Limite para {now:%m/%Y} atualizado." + allowance(
                db, month, totals(db, month)[1]
            )
    if re.fullmatch(
        r"(?:meu )?(?:balan[cç]o|extrato|saldo|gastos) (?:do m[eê]s|deste m[eê]s)|quanto gastei (?:este|esse) m[eê]s\??",
        text,
        re.IGNORECASE,
    ):
        with memory.connect() as db:
            db.execute("BEGIN")
            income, spent = totals(db, month)
            lines = [
                f"{now:%m/%Y} · Entradas {money(income)} · Despesas {money(spent)}",
                f"Saldo {money(income - spent)}" + allowance(db, month, spent),
            ]
            rows = db.execute(
                """SELECT * FROM ledger WHERE month=? AND cancelled=0
                               ORDER BY id DESC LIMIT 15""",
                (month,),
            ).fetchall()
            if rows:
                lines.append("Lançamentos mais recentes")
            for row in rows:
                lines.append(f"{row['id']} · {row['description']} · {money(row['cents'])}")
        return "\n".join(lines)
    if m := re.fullmatch(
        r"(?:estornar|estorne) (?:o )?lan[cç]amento (\d{1,15})[.!]?", text, re.IGNORECASE
    ):
        with memory.connect() as db:
            changed = db.execute(
                "UPDATE ledger SET cancelled=1 WHERE id=? AND cancelled=0", (int(m[1]),)
            )
        return (
            f"Lançamento {m[1]} estornado."
            if changed.rowcount
            else "Lançamento inexistente ou já estornado."
        )
