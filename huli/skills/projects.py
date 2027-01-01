"""Decisões e próximos passos visíveis e editáveis na tela Memória."""

import re
import unicodedata
from datetime import UTC, datetime, timedelta

from ..memory import words
from ..dialogue import point_to
from ..recall import plain

NAME = "projetos"
DESCRIPTION = "Histórico por projeto e compromissos locais"
EXAMPLE = (
    "Projeto MEDYNX: testar agenda • resumo do projeto MEDYNX • projetos • próximos compromissos"
)


def records(memory):
    with memory.connect() as db:
        return db.execute("""SELECT id,substr(text,1,600) AS text,created FROM memory WHERE kind='projeto'
                             ORDER BY id DESC LIMIT 1000""").fetchall()


def progress(text, memory, topic, now):
    """Resolve perguntas indiretas e continuações usando o ID do projeto em foco."""
    key = plain(text).strip(" ?.!")
    request = re.fullmatch(
        r"(?:como (?:anda|vai|esta|ta|ficou)|o que (?:falta|mudou|avancou) (?:no|em)|"
        r"qual (?:e )?o andamento (?:do|de)|novidades (?:do|de)) "
        r"(?:(?:o|a) )?(?:projeto )?([^:?!\n]{1,60})",
        key,
    )
    follow = re.fullmatch(
        r"(?:e )?(?:o que falta|quais (?:sao )?as pendencias|as pendencias|"
        r"qual (?:e )?o proximo passo|o que mudou)(?: nele| dele| nesse projeto)?",
        key,
    )
    if not request and not follow:
        return None
    with memory.connect() as db:
        if request:
            wanted = request[1].strip()
        else:
            current = db.execute(
                """SELECT text FROM memory JOIN focus_memory f ON memory.id=f.record
                   WHERE f.topic=? AND f.expires>? AND kind='projeto'""",
                (topic, now.astimezone(UTC).isoformat()),
            ).fetchone()
            if not current:
                return None
            wanted = plain(current["text"].partition(":")[0].strip())
        db.create_function("project_name", 1, lambda value: plain(value.partition(":")[0].strip()))
        rows = db.execute(
            """SELECT id,text,created FROM memory WHERE kind='projeto' AND project_name(text)=?
               ORDER BY id DESC LIMIT 5""",
            (wanted,),
        ).fetchall()
        if not rows:
            if "projeto " in key or wanted in {"medynx", "ossisten"}:
                return (
                    "Ainda não tenho atualizações desse projeto. Use “Projeto NOME: atualização”."
                )
            return None
        pattern = re.compile(r"(?<!\w)" + re.escape(wanted) + r"(?!\w)")
        db.create_function("belongs", 1, lambda value: bool(pattern.search(plain(value))))
        tasks = db.execute(
            """SELECT id,text FROM items WHERE kind='tarefa' AND done=0 AND belongs(text)
               ORDER BY priority DESC,due IS NULL,due,id LIMIT 8"""
        ).fetchall()
    if follow and "proximo passo" in key and not tasks:
        # Uma sugestão aberta continua usando a conversa com o projeto em foco.
        return None
    point_to(memory, topic, rows[0]["id"], now)
    title = rows[0]["text"].partition(":")[0]
    lines = [f"{title} · últimos registros"]
    for row in rows:
        date = datetime.fromisoformat(row["created"]).astimezone(now.tzinfo)
        lines.append(
            f"{date:%d/%m/%Y} · #{row['id']} · {row['text'].partition(':')[2].strip()[:350]}"
        )
    if tasks:
        lines.append("Sugestão para começar · " + tasks[0]["text"][:180])
        lines.extend(f"Tarefa {task['id']} · {task['text'][:180]}" for task in tasks)
    else:
        lines.append("Sem tarefas abertas com o nome desse projeto.")
    return "\n".join(lines)


def run(text, memory, now):
    if m := re.fullmatch(
        r"(?:projeto|registre no projeto) ([^:\n]{1,60}):\s*(.+)", text, re.I | re.S
    ):
        title, detail = m[1].strip(), m[2].strip()
        if not title or not detail:
            return "Use projeto NOME: atualização."
        ident = memory.add("projeto", f"{title}: {detail}")
        return f"Projeto {title} atualizado. Memória {ident}."
    if re.fullmatch(r"(?:meus |listar )?projetos[?.]?", text, re.I):
        names = {}
        for row in records(memory):
            key = row["text"].partition(":")[0]
            names.setdefault(key.casefold(), key)
        return "\n".join(names.values()) or "Nenhum projeto registrado."
    if m := re.fullmatch(
        r"(?:resumo do |ver |como (?:está|esta) (?:o )?)?projeto ([^:\n?]{1,60})[?]?", text, re.I
    ):
        title = m[1].strip().rstrip(".")
        lines = []
        for row in records(memory):
            name, _, note = row["text"].partition(":")
            if title.casefold() == name.casefold():
                date = datetime.fromisoformat(row["created"]).astimezone(now.tzinfo)
                lines.append(f"#{row['id']} · {date:%d/%m/%Y} · {note.strip()[:500]}")
                if len(lines) == 10:
                    break
        entries = [
            r["text"] for r in memory.items("tarefa") if title.casefold() in r["text"].casefold()
        ]
        lines.extend("Pendente · " + entry for entry in entries)
        return f"{title}\n" + "\n".join(lines) if lines else f"Sem registros para {title}."
    if re.fullmatch(r"(?:(?:meus )?pr[oó]ximos |meus )compromissos[?.]?", text, re.I):
        rows = upcoming(memory, now, limit=15)
        return "\n".join(rows) or "Nenhum compromisso local agendado."
    return None


def upcoming(memory, now, limit):
    with memory.connect() as db:
        rows = db.execute(
            """SELECT kind,text,due FROM items
             WHERE kind IN ('agenda','lembrete') AND done=0 AND due>=?
             ORDER BY due,id LIMIT ?""",
            (now.astimezone(UTC).isoformat(), limit),
        ).fetchall()
    return [
        f"{datetime.fromisoformat(r['due']).astimezone(now.tzinfo):%d/%m/%Y %H:%M} · {r['kind']} · {r['text'][:200]}"
        for r in rows
    ]


def context(memory, query, now):
    keys = words(query)
    lines = []
    if keys & {
        "agenda",
        "amanha",
        "hoje",
        "horarios",
        "horario",
        "semana",
        "compromisso",
        "compromissos",
        "lembretes",
        "reuniao",
        "marcado",
    }:
        lines.append(f"Agora: {now:%d/%m/%Y %H:%M}. Amanhã: {now + timedelta(days=1):%d/%m/%Y}.")
        lines.extend(upcoming(memory, now, 8))

    def normalized(value):
        return "".join(
            c for c in unicodedata.normalize("NFKD", value.lower()) if not unicodedata.combining(c)
        )

    searchable = " " + normalized(query) + " "
    with memory.connect() as db:
        db.create_function(
            "mencionado", 1, lambda name: bool(name) and normalized(name) in searchable
        )
        rows = db.execute("""SELECT substr(text,1,350) AS text FROM memory
                 WHERE kind='projeto' AND mencionado(substr(text,1,instr(text,':')-1))
                 ORDER BY id DESC LIMIT 6""").fetchall()
    for row in rows:
        name = row["text"].partition(":")[0]
        if re.search(r"(?<!\w)" + re.escape(normalized(name)) + r"(?!\w)", searchable):
            lines.append("Projeto · " + row["text"][:350])
            if len(lines) >= 12:
                break
    return "\n".join(lines)
