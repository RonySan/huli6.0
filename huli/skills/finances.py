"""Livro-caixa local do mês. Todos os valores usam centavos inteiros."""

import re
from decimal import Decimal

from .. import changes
from ..recall import plain
from .ledger import allowance, money, query, totals

NAME = "finanças"
DESCRIPTION = "Controlar entradas, despesas e limite de gastos do mês"
EXAMPLE = (
    "Gastei 49,90 em mercado • recebi 250 por serviço • balanço do mês • "
    "quanto gastei no mercado? • lançamento 1 • estornar lançamento 1"
)
ACTIONS = [
    ("Registrar uma despesa", "Gastei R$ 49,90 em mercado"),
    ("Registrar uma entrada", "Recebi R$ 250,00 por serviço"),
    ("Fechar o balanço do mês", "Balanço do mês"),
    ("Controlar o orçamento", "Orçamento do mês: 2.500,00"),
    ("Estornar lançamento", "Estornar lançamento 1"),
]

VALUE = (
    r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3}){1,2}(?:,\d{1,2})?|\d{1,9}(?:[.,]\d{1,2})?)(?: (?:real|reais))?"
)


def cents(value):
    if "," in value or re.search(r"\.\d{3}$", value):
        value = value.replace(".", "")
    return int(Decimal(value.replace(",", ".")) * 100)


def run(text, memory, now):
    month = now.strftime("%Y-%m")
    # Uma pergunta com a mesma forma de uma ordem nunca altera o caixa.
    if "?" in text or re.search(r",? (?:n[eé]|certo|confere|correto|foi isso)[.! ]*$", text, re.I):
        return query(text, memory, now)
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
            and not re.search(r"R\$|\b(?:real|reais)\b", text, re.IGNORECASE)
        ):
            return None
        description = m[4].strip().rstrip(".")
        if not amount or not description:
            return "Use um valor positivo e uma descrição."
        expense = m[1].lower() in ("gastei", "despesa")
        label = "Despesa" if expense else "Entrada"
        changes.authorize(
            f"Registrar no caixa de {now:%m/%Y} · {label} · {money(amount)}\n{description}"
        )
        with memory.connect() as db:
            ident = db.execute(
                """INSERT INTO ledger(month,cents,description,created) VALUES(?,?,?,?)""",
                (month, -amount if expense else amount, description, now.isoformat()),
            ).lastrowid
            changes.verify(
                db,
                "ledger",
                ident,
                month=month,
                cents=-amount if expense else amount,
                description=description,
                cancelled=0,
            )
            warning = allowance(db, month, totals(db, month)[1]) if expense else ""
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
            changes.authorize(f"Definir orçamento de {now:%m/%Y} em {money(amount)}")
            db.execute(
                "INSERT OR REPLACE INTO limits_monthly(month,cents) VALUES(?,?)", (month, amount)
            )
            row = db.execute("SELECT cents FROM limits_monthly WHERE month=?", (month,)).fetchone()
            changes.require(row and row[0] == amount)
            return f"Limite para {now:%m/%Y} atualizado." + allowance(
                db, month, totals(db, month)[1]
            )
    # Apenas uma ordem com ID exato estorna. Um rótulo pode se repetir.
    key = plain(text).rstrip(".! ")
    if m := re.fullmatch(
        r"(?:estornar|estorne|apagar|apague|excluir|exclua|remover|remova|cancelar|cancele)"
        r" (?:[oa] )?(lancamento|despesa|gasto|entrada|receita) (?:numero |no |#)?(\d{1,15})",
        key,
    ):
        ident = int(m[2])
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM ledger WHERE id=?", (ident,)).fetchone()
            if not row or row["cancelled"]:
                return "Lançamento inexistente ou já estornado."
            if m[1] != "lancamento" and (m[1] in {"despesa", "gasto"}) != (row["cents"] < 0):
                return "Esse número é de outro tipo de lançamento. Confira o extrato."
            changes.authorize(
                f"Estornar lançamento {ident} · {row['month']} · {money(row['cents'])}\n{row['description']}"
            )
            db.execute("UPDATE ledger SET cancelled=1 WHERE id=?", (ident,))
            changes.verify(db, "ledger", ident, **(dict(row) | {"cancelled": 1}))
        return f"Lançamento {ident} estornado. O registro saiu dos totais e fica no histórico."
    return query(text, memory, now)
