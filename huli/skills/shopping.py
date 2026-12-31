"""Lista compartilhada de compras. A marcação por nome exige correspondência exata."""

import re

from ..recall import plain

NAME = "compras"
DESCRIPTION = "Montar a lista e marcar itens comprados"
EXAMPLE = "Compras: arroz, café e leite • lista de compras • comprei café"
ACTIONS = [
    ("Adicionar produtos", "Compras: arroz, café e leite"),
    ("Consultar a lista", "Lista de compras"),
    ("Marcar como comprado", "Marque como comprado café"),
]


def run(text, memory, now):
    if re.fullmatch(
        r"(?:minha |ver |mostre a )?(?:lista de )?compras[?.!]*|o que falta comprar\??",
        text,
        re.IGNORECASE,
    ):
        with memory.connect() as db:
            rows = db.execute(
                "SELECT id,text FROM items WHERE kind='compra' AND done=0 ORDER BY id"
            ).fetchall()
        return (
            "\n".join(f"{r['id']} · {r['text']}" for r in rows) or "A lista de compras está vazia."
        )
    if m := re.fullmatch(
        r"(?:compras:|(?:adicione|coloque|inclua) na lista de compras:?)\s*(.+)",
        text,
        re.IGNORECASE | re.DOTALL,
    ):
        products = {}
        for item in re.split(r"[,;\n]|\s+e\s+", m[1], flags=re.IGNORECASE):
            value = item.strip().rstrip(".")
            if value:
                products.setdefault(plain(value), value)
        if not 1 <= len(products) <= 40 or any(len(t) > 120 for t in products.values()):
            return "Inclua até 40 produtos com até 120 caracteres cada."
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = {
                plain(r[0])
                for r in db.execute("SELECT text FROM items WHERE kind='compra' AND done=0")
            }
            new = [v for key, v in products.items() if key not in current]
            if not new:
                return "Esses produtos já estão na lista."
            db.executemany("INSERT INTO items(kind,text) VALUES('compra',?)", [(v,) for v in new])
        return "Incluí na lista de compras " + ", ".join(new) + "."
    if m := re.fullmatch(r"(?:comprei|marque como comprado) (.+)", text, re.IGNORECASE):
        key = plain(m[1].strip().rstrip(".!"))
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.create_function("plain", 1, plain)
            row = db.execute(
                "SELECT id,text FROM items WHERE kind='compra' AND done=0 AND plain(text)=?", (key,)
            ).fetchone()
            if row:
                db.execute("UPDATE items SET done=1 WHERE id=?", (row["id"],))
                return f"Marquei {row['text']} como comprado."
        if text.lower().startswith("marque"):
            return "Esse produto não está na lista de compras."
