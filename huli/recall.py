"""Busca local por termos. O índice aponta para a mesma linha editável do histórico."""

import re
import sqlite3
import unicodedata

STOP = set(
    """como sobre qual quais para que com uma isso tem mais sim nao voce meu minha meus minhas
seu sua seus suas ele ela eles elas este esta esse essa isso dele dela dos das aqui hoje agora
quero por quem quando onde vou pode me fale saber fazer tenho preciso sera foi estamos
falamos conversa conversas lembra lembrar nome sao havia era favor ainda tambem muito
outra outro porque entao disse mesmo tal assim vamos gente tinha posso diga frase responda""".split()
)


def plain(text):
    value = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in value if not unicodedata.combining(c))


def terms(text):
    # Só as palavras viram consulta, jamais os operadores escritos pelo usuário.
    tokens = re.findall(r"\b[a-z0-9]{2,64}\b", plain(text))
    return list(dict.fromkeys(t for t in tokens if t not in STOP))[:14]


def prepare(db):
    """Cria o índice só uma vez. SQLite sem FTS5 usa busca por varredura."""
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='recall_idx'").fetchone()
    try:
        db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS recall_idx USING fts5(
            text, content='memory', content_rowid='id', tokenize='unicode61 remove_diacritics 2')""")
        db.execute("SELECT rowid FROM recall_idx LIMIT 0")
    except sqlite3.OperationalError as exc:
        if "no such module" not in str(exc):
            raise
        for name in ("recall_add", "recall_edit", "recall_remove"):
            db.execute(f"DROP TRIGGER IF EXISTS {name}")
        return False
    ready = db.execute("SELECT 1 FROM sqlite_master WHERE name='recall_add'").fetchone()
    if not exists or not ready:
        db.execute("INSERT INTO recall_idx(recall_idx) VALUES ('rebuild')")
    db.execute("""CREATE TRIGGER IF NOT EXISTS recall_add AFTER INSERT ON memory BEGIN
        INSERT INTO recall_idx(rowid,text) VALUES(new.id,new.text); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS recall_remove AFTER DELETE ON memory BEGIN
        INSERT INTO recall_idx(recall_idx,rowid,text) VALUES('delete',old.id,old.text); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS recall_edit AFTER UPDATE OF text ON memory BEGIN
        INSERT INTO recall_idx(recall_idx,rowid,text) VALUES('delete',old.id,old.text);
        INSERT INTO recall_idx(rowid,text) VALUES(new.id,new.text); END""")
    return True


def search(
    memory,
    query,
    *,
    kind=None,
    topic=None,
    before=None,
    limit=8,
    pinned=False,
    all_terms=False,
    prefer_records=False,
):
    """topic restringe apenas conversas. Preferências e fatos são do proprietário."""
    keys = terms(query)
    where, args = [], []
    if before is not None:
        where.append("m.id < ?")
        args.append(before)
    if kind:
        where.append("m.kind=?")
        args.append(kind)
    if topic is not None:
        where.append("(m.kind!='conversa' OR m.topic=?)")
        args.append(topic)
    if pinned:
        where.append("m.pinned=1")
    source = "memory m"
    order = "m.id DESC"
    with memory.connect() as db:
        if query.strip():
            if keys and memory.indexed:
                source += " JOIN recall_idx ON recall_idx.rowid=m.id"
                joiner = " AND " if all_terms else " OR "
                where.append("recall_idx MATCH ?")
                args.append(joiner.join(f'"{word}"' for word in keys))
                if not all_terms:
                    order = "rank, m.id DESC"
            else:
                db.create_function("plain", 1, plain)
                tests = keys or [plain(query.strip())]
                joiner = " AND " if all_terms else " OR "
                where.append("(" + joiner.join("instr(plain(m.text),?)" for _ in tests) + ")")
                args.extend(tests)
        if prefer_records:
            # Priorize os fatos antes do LIMIT, inclusive se houver muitas conversas recentes.
            order = "(m.kind='conversa'), " + order
        conditions = " AND ".join(where) or "1"
        rows = db.execute(
            f"""SELECT m.id,m.kind,m.text,m.created,m.pinned,m.topic FROM {source}
                WHERE {conditions} ORDER BY {order} LIMIT ?""",
            [*args, limit],
        )
        return [dict(row) for row in rows]


def facts(memory, query):
    """Respeita o orçamento de contexto e dá prioridade a fatos atuais."""
    with memory.connect() as db:
        fixed = db.execute("""SELECT id,kind,substr(text,1,350) AS text FROM memory
            WHERE kind IN ('fato','preferência','projeto') AND pinned=1
            ORDER BY id DESC LIMIT 4""").fetchall()
        profile = db.execute("""SELECT id,kind,substr(text,1,300) AS text FROM memory
            WHERE kind='preferência' ORDER BY id DESC LIMIT 6""").fetchall()
    # Uma preferência de estilo afeta a conversa toda. Cidade, relações e gostos
    # só entram quando a pergunta ou uma referência direta pedem esse assunto.
    style = {
        "tom",
        "respostas",
        "resposta",
        "curtas",
        "detalhes",
        "portugues",
        "linguagem",
        "direto",
        "direta",
        "objetivo",
        "objetiva",
        "exemplos",
    }
    profile = [r for r in profile if style.intersection(terms(r["text"]))][:2]
    hits = []
    if terms(query):
        for kind in ("fato", "preferência"):
            hits.extend(search(memory, query, kind=kind, limit=5))
    selected = {}
    for row in [*fixed, *profile, *hits]:
        selected.setdefault(row["id"], f"{row['kind']} #{row['id']} · {row['text'][:350]}")
    return "\n".join(selected.values())[:2200]
