"""Operações locais de planejamento. A mesma lista alimenta a conversa e o resumo."""

import re
from datetime import UTC, datetime, timedelta

from .. import changes
from ..recall import plain
from .clock import DAYS

NAME = "organização"
DESCRIPTION = "Planejar tarefas, usar anotações e consultar a semana"
EXAMPLE = "Priorize a tarefa 1 • buscar notas sobre portão • agenda da semana"

ACTIONS = [
    (
        "Criar tarefas em lote",
        "Crie tarefas: revisar proposta; testar agenda; ligar para o cliente",
    ),
    ("Definir prioridade", "Priorize a tarefa 1"),
    ("Definir prazo", "Prazo da tarefa 1 amanhã às 16:30"),
    ("Reabrir tarefa", "Reabra a tarefa 1"),
    ("Encontrar atrasos", "Tarefas atrasadas"),
    ("Buscar anotações", "Buscar notas sobre portão"),
    ("Editar uma nota", "Edite a nota 2: confirmar orçamento do portão"),
    ("Transformar nota em tarefa", "Transforme a nota 2 em tarefa"),
    ("Consultar sete dias", "Agenda da semana"),
]


def format_task(row, zone):
    parts = [str(row["id"])]
    if row["priority"]:
        parts.append("Prioridade")
    if row["due"]:
        due = datetime.fromisoformat(row["due"]).astimezone(zone)
        parts.append(f"{due:%d/%m/%Y %H:%M}")
    parts.append(row["text"])
    return " · ".join(parts)


def parse_due(day, hour, minute, now):
    key = plain(day).removesuffix("-feira").removesuffix(" feira")
    weekdays = [plain(name).split("-")[0] for name in DAYS]
    if key in weekdays:
        date = now.date() + timedelta(days=(weekdays.index(key) - now.weekday()) % 7)
    elif day.count("/") == 1:
        # DD/MM aponta para a próxima ocorrência válida, inclusive em ano bissexto.
        template = datetime.strptime(day + "/2000", "%d/%m/%Y").date()
        for year in range(now.year, now.year + 9):
            try:
                date = template.replace(year=year)
            except ValueError:
                continue
            if date >= now.date():
                break
    elif "/" in day:
        date = datetime.strptime(day, "%d/%m/%Y").date()
        if date.year == 9999:
            raise ValueError("Prazo fora do intervalo")
    else:
        date = now.date() + timedelta(days=int(key == "amanha"))
    when = datetime.combine(date, datetime.min.time(), tzinfo=now.tzinfo)
    return when.replace(hour=int(hour), minute=int(minute))


def week(memory, now):
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=7)
    with memory.connect() as db:
        rows = db.execute(
            """SELECT id,kind,text,due FROM items WHERE done=0
            AND kind IN ('agenda','tarefa','lembrete') AND due>=? AND due<?
            ORDER BY due,id LIMIT 51""",
            (start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat()),
        ).fetchall()
    if not rows:
        return "A agenda local está livre nos próximos sete dias."
    lines = ["Próximos sete dias · agenda local"]
    for row in rows[:50]:
        when = datetime.fromisoformat(row["due"]).astimezone(now.tzinfo)
        lines.append(
            f"{DAYS[when.weekday()]} {when:%d/%m %H:%M} · {row['kind']} {row['id']} · {row['text'][:200]}"
        )
    if len(rows) > 50:
        lines.append("Mostrei os 50 primeiros registros.")
    return "\n".join(lines)


def run(text, memory, now):
    def match(pattern):
        return re.fullmatch(pattern, text, re.IGNORECASE)

    if match(r"(?:minha )?agenda (?:da semana|dos pr[oó]ximos (?:7|sete) dias)[?.!]*"):
        return week(memory, now)

    if m := re.fullmatch(
        r"(?:(?:crie|criar|adicione) )?tarefas:\s*(.+)", text, re.IGNORECASE | re.DOTALL
    ):
        entries = [item.strip() for item in re.split(r"[;\n]", m[1]) if item.strip()]
        if not 1 <= len(entries) <= 20 or any(len(item) > 300 for item in entries):
            return "Informe de 1 a 20 tarefas com até 300 caracteres cada, separadas por ponto e vírgula."
        with memory.connect() as db:
            changes.authorize("Criar tarefas\n" + "\n".join(entries))
            lines = []
            for item in entries:
                ident = db.execute(
                    "INSERT INTO items(kind,text) VALUES('tarefa',?)", (item,)
                ).lastrowid
                changes.verify(db, "items", ident, kind="tarefa", done=0, text=item)
                lines.append(f"{ident} · {item}")
        return "Tarefas criadas\n" + "\n".join(lines)

    if match(r"(?:minhas )?tarefas (?:atrasadas|vencidas)[?.!]*"):
        with memory.connect() as db:
            rows = db.execute(
                """SELECT * FROM items WHERE kind='tarefa' AND done=0 AND due<?
                ORDER BY due LIMIT 30""",
                (now.astimezone(UTC).isoformat(),),
            ).fetchall()
        return "\n".join(format_task(row, now.tzinfo) for row in rows) or "Nenhuma tarefa atrasada."

    if m := match(
        r"(priorize|priorizar|retire a prioridade d[ae]|reabra|reabrir) (?:a )?tarefa (\d{1,15})[.!]?"
    ):
        action, ident = m[1].lower(), int(m[2])
        with memory.connect() as db:
            if action.startswith("reab"):
                row = changes.modify_item(
                    db, "tarefa", ident, "Reabrir tarefa", previous_done=1, done=0
                )
                return (
                    f"Tarefa {ident} reaberta." if row else "Não encontrei essa tarefa concluída."
                )
            priority = action.startswith("prior")
            label = "Priorizar tarefa" if priority else "Retirar prioridade"
            updated = changes.modify_item(db, "tarefa", ident, label, priority=int(priority))
        if not updated:
            return "Não encontrei essa tarefa pendente."
        return (
            f"Tarefa {ident} priorizada." if priority else f"Prioridade retirada da tarefa {ident}."
        )

    deadline = re.sub(r"^(?:a )?tarefa (\d{1,15}) vence ", r"prazo da tarefa \1 ", text, flags=re.I)
    if m := re.fullmatch(
        r"(?:(?:defina|coloque) (?:o )?)?prazo (?:da |para a )?tarefa (\d{1,15}) "
        r"(?:(?:para|pra|at[eé]) )?(?:na |no )?"
        r"(hoje|amanh[ãa]|\d\d/\d\d(?:/\d{4})?|(?:segunda|ter[cç]a|quarta|quinta|sexta)(?:[- ]feira)?|s[aá]bado|domingo)"
        r"(?: (?:[àa]s )?(\d\d?)(?::(\d\d)|h(\d\d)?)?)?[.!]?",
        deadline,
        re.I,
    ):
        try:
            # Um prazo só com data vence no último minuto do dia local.
            minute = m[4] or m[5] or ("00" if m[3] else "59")
            due = parse_due(m[2], m[3] or "23", minute, now)
        except ValueError:
            return "Não executei nada. Data ou horário inválido. Use amanhã às 16:30."
        if due <= now:
            return "Não executei nada. Escolha um prazo futuro."
        with memory.connect() as db:
            ident = int(m[1])
            row = changes.modify_item(
                db,
                "tarefa",
                ident,
                f"Definir prazo para {due:%d/%m/%Y às %H:%M}",
                due=due.astimezone(UTC).isoformat(),
            )
        if not row:
            return "Tarefa pendente não encontrada. Não executei nada."
        saved = datetime.fromisoformat(row["due"]).astimezone(now.tzinfo)
        return f"Tarefa {ident} com prazo em {saved:%d/%m/%Y às %H:%M} · {row['text']}."

    if match(r"(?:(?:defina|coloque) (?:o )?)?prazo\b.*|(?:a )?tarefa \d+\b.*|vence\b.*"):
        return "Não executei nada. Confira o número e a data. Use “prazo da tarefa 1 para sexta” ou DD/MM/AAAA às HH:MM."

    verb = r"(?:buscar|busque|procurar|procure|encontre|pesquise|pesquisar) "
    notes = r"(?:minhas |suas )?(?:notas|anota[cç][oõ]es)"
    search = match(verb + r"(?:por )?(.+?) (?:nas|em|em todas as) " + notes + r"[.?!]*")
    if not search:
        search = match(
            verb + r"(?:nas |as |em )?" + notes + r"(?: sobre| por| com)?(?:[: ]+(.+))?[.?!]*"
        )
    if search:
        query = plain((search[1] or "").strip().rstrip("?.!").strip('"“”'))
        if not query:
            return "Informe uma palavra para localizar nas suas notas."
        with memory.connect() as db:
            db.create_function("plain", 1, plain)
            rows = db.execute(
                """SELECT id,text FROM items WHERE kind='nota' AND done=0
                AND instr(plain(text),?) ORDER BY id DESC LIMIT 15""",
                (query,),
            ).fetchall()
        return (
            "\n".join(f"{row['id']} · {row['text'][:500]}" for row in rows)
            or "Não encontrei notas com esse texto."
        )

    if m := re.fullmatch(
        r"(?:editar|edite|corrigir|altere) (?:a )?nota (\d{1,15}):\s*(.+)",
        text,
        re.IGNORECASE | re.DOTALL,
    ):
        if not m[2].strip():
            return "Informe um texto para a nota."
        with memory.connect() as db:
            row = changes.modify_item(
                db,
                "nota",
                int(m[1]),
                "Editar nota. Novo conteúdo\n" + m[2].strip(),
                text=m[2].strip(),
            )
        return f"Nota {m[1]} atualizada · {row['text']}" if row else "Nota não encontrada."

    if m := match(
        r"(?:transforme|transformar|converta|converter) (?:a )?nota (\d{1,15}) em tarefa[.!]?"
    ):
        with memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            note = db.execute(
                "SELECT text FROM items WHERE kind='nota' AND id=? AND done=0", (int(m[1]),)
            ).fetchone()
            if not note:
                return "Nota não encontrada."
            pending = db.execute(
                "SELECT id FROM items WHERE kind='tarefa' AND done=0 AND text=?", (note[0],)
            ).fetchone()
            if pending:
                return f"Já existe a tarefa {pending[0]} com esse texto."
            changes.authorize(
                f"Criar tarefa a partir da nota {m[1]} e manter a original\n{note[0]}"
            )
            ident = db.execute(
                "INSERT INTO items(kind,text) VALUES('tarefa',?)", (note[0],)
            ).lastrowid
            changes.verify(db, "items", ident, kind="tarefa", done=0, text=note[0])
        return f"Tarefa {ident} criada a partir da nota {m[1]}. Mantive a nota original."
