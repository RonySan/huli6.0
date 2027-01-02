"""Rotinas de leitura em segundo plano e avisos persistentes nos dois clientes."""

import hashlib
import logging
import re
import threading
import time
from datetime import UTC, datetime, timedelta

from . import changes, internet, planning
from .alerts import Alerts
from .hands import HandError
from .skills.schedule import materialize

log = logging.getLogger("huli")

SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT, remote_id TEXT UNIQUE, sender TEXT, body TEXT
);
CREATE TABLE IF NOT EXISTS watches (
    id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT UNIQUE NOT NULL, minutes INTEGER NOT NULL,
    label TEXT NOT NULL, last_status TEXT, fingerprint TEXT, checked TEXT, enabled INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS probes (
    watch INTEGER NOT NULL, checked TEXT NOT NULL, status TEXT NOT NULL, latency INTEGER NOT NULL,
    passed INTEGER NOT NULL, PRIMARY KEY(watch,checked)
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS deadline_alert (task INTEGER PRIMARY KEY, alert INTEGER UNIQUE);
CREATE TRIGGER IF NOT EXISTS retire_task_alert AFTER UPDATE OF done,due ON items
WHEN OLD.kind='tarefa' AND (NEW.done=1 OR OLD.due IS NOT NEW.due)
BEGIN
    UPDATE items SET done=1 WHERE id=(SELECT alert FROM deadline_alert WHERE task=OLD.id);
    DELETE FROM deadline_alert WHERE task=OLD.id;
END;
"""


def inconclusive(status):
    return bool(status and ("não verificável" in status or status == "sem resposta verificável"))


def stamp(now):
    return now.astimezone(UTC).isoformat()


def setting(db, key, default=""):
    row = db.execute("SELECT value FROM settings WHERE name=?", (key,)).fetchone()
    return row[0] if row else default


def save(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, value))


def notice(db, text, due):
    ident = db.execute(
        "INSERT INTO items(kind,text,due) VALUES ('aviso',?,?)", (text, stamp(due))
    ).lastrowid
    changes.verify(db, "items", ident, kind="aviso", text=text, due=stamp(due), done=0)


def appointment(when, title, memory, now):
    if when <= now:
        raise HandError("Escolha uma data e hora futuras.")
    try:
        title, minutes = planning.duration_of(title)
    except ValueError:
        raise HandError("Escolha uma duração entre 1 e 1.440 minutos.") from None
    end = when + timedelta(minutes=minutes)
    with memory.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute(
            """SELECT id FROM items WHERE kind='agenda' AND done=0
               AND due=? AND duration=? AND text=?""",
            (stamp(when), minutes, title),
        ).fetchone()
        if previous:
            return f"O compromisso {previous['id']} já está na agenda local em {when:%d/%m/%Y às %H:%M}."
        overlaps = [label for _, _, label in planning.appointments(db, when, end)]
        changes.authorize(
            f"Agendar localmente em {when:%d/%m/%Y às %H:%M} por {minutes} min, com avisos do compromisso\n{title}"
            + "".join("\nConflito com " + item for item in overlaps)
        )
        ident = db.execute(
            "INSERT INTO items(kind,text,due,duration) VALUES ('agenda',?,?,?)",
            (title, stamp(when), minutes),
        ).lastrowid
        if when.date() > now.date():
            notice(db, f"Amanhã às {when:%H:%M} · {title}", max(now, when - timedelta(days=1)))
        notice(db, f"Agora · {title}", when)
        changes.verify(
            db, "items", ident, kind="agenda", due=stamp(when), text=title, done=0, duration=minutes
        )
    result = f"Compromisso {ident} na agenda local em {when:%d/%m/%Y às %H:%M} por {minutes} min."
    if overlaps:
        result += "\nConflito de horário com " + "\n".join(overlaps[:5])
    return result


class Routines:
    def __init__(self, bot, accounts):
        self.cfg = bot.cfg
        self.zone = bot.zone
        self.memory = bot.memory
        self.accounts = accounts
        self.alerts = Alerts(self.memory, accounts)
        self.stop = threading.Event()
        self.lock = threading.Lock()
        with self.memory.connect() as db:
            db.executescript(SCHEMA)
            for name, default in (("MEDYNX", self.cfg.medynx), ("OSSisten", self.cfg.ossisten)):
                url = setting(db, "url_" + name, default)
                if url and self.cfg.internet:
                    internet.validate(url)
                    self._configure(db, name, url)
        if self.cfg.morning:
            self.check_hour(self.cfg.morning)

    @staticmethod
    def _configure(db, name, url):
        existing = db.execute("SELECT id,url FROM watches WHERE label=?", (name,)).fetchone()
        if existing and existing["url"] == url:
            return
        duplicate = db.execute("SELECT label FROM watches WHERE url=?", (url,)).fetchone()
        if duplicate and duplicate["label"] != "site":
            raise HandError("Esse endereço já pertence a outro sistema.")
        if existing:
            db.execute("DELETE FROM probes WHERE watch=?", (existing["id"],))
            db.execute("DELETE FROM watches WHERE id=?", (existing["id"],))
        db.execute(
            """INSERT INTO watches(url,minutes,label) VALUES(?,15,?)
            ON CONFLICT(url) DO UPDATE SET label=excluded.label,enabled=1""",
            (url, name),
        )

    def configure(self, name, url, expected, minutes):
        if not self.cfg.internet:
            raise HandError("Acesso externo desativado em HULI_INTERNET.")
        internet.validate(url)
        if name not in {"MEDYNX", "OSSisten"} or not 5 <= minutes <= 1440:
            raise HandError("Confira o sistema e o intervalo de leitura.")
        with self.lock, self.memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._configure(db, name, url)
            save(db, "url_" + name, url)
            if setting(db, "expected_" + name) != expected:
                db.execute(
                    "DELETE FROM probes WHERE watch IN (SELECT id FROM watches WHERE label=?)",
                    (name,),
                )
                db.execute(
                    "UPDATE watches SET last_status=NULL,fingerprint=NULL WHERE label=?", (name,)
                )
            save(db, "expected_" + name, expected)
            db.execute(
                "UPDATE watches SET minutes=?,enabled=1,checked=NULL WHERE label=?", (minutes, name)
            )

    def address(self, name):
        with self.memory.connect() as db:
            row = db.execute(
                "SELECT url FROM watches WHERE lower(label)=lower(?)", (name,)
            ).fetchone()
        if not row:
            raise HandError("Cadastre o endereço HTTPS do sistema em Central.")
        return row["url"]

    def check_named(self, name, now):
        if not self.cfg.internet:
            raise HandError("Acesso externo desativado.")
        with self.lock:
            url = self.address(name)
            with self.memory.connect() as db:
                row = db.execute("SELECT * FROM watches WHERE url=?", (url,)).fetchone()
            if not row["enabled"]:
                raise HandError("Monitor pausado. Salve sua configuração em Central para reativar.")
            return self._check(row, now, force=True)

    def panel(self):
        since = stamp(datetime.now(UTC) - timedelta(hours=24))
        systems = []
        with self.memory.connect() as db:
            for label in ("MEDYNX", "OSSisten"):
                row = db.execute("SELECT * FROM watches WHERE label=?", (label,)).fetchone()
                item = {
                    "label": label,
                    "url": "",
                    "minutes": 15,
                    "expected": setting(db, "expected_" + label),
                    "enabled": False,
                    "samples": 0,
                    "history": [],
                }
                if row:
                    for key in ("id", "url", "minutes", "checked", "last_status", "enabled"):
                        item[key] = row[key]
                    db.create_function("inconclusive", 1, inconclusive)
                    stats = db.execute(
                        """SELECT count(*) AS samples,coalesce(sum(passed),0) AS good,
                            coalesce(sum(inconclusive(status)),0) AS unknown
                            FROM probes WHERE watch=? AND checked>=?""",
                        (row["id"], since),
                    ).fetchone()
                    item.update(dict(stats))
                    item["history"] = [
                        dict(x)
                        for x in db.execute(
                            """SELECT checked,status,latency,passed
                        FROM probes WHERE watch=? ORDER BY checked DESC LIMIT 8""",
                            (row["id"],),
                        )
                    ]
                systems.append(item)
        return {"systems": systems, "alerts": self.alerts.status()}

    @staticmethod
    def check_hour(hour):
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", hour):
            raise HandError("Use HH:MM no horário do resumo, por exemplo 07:00.")

    def set_morning(self, hour):
        if hour:
            self.check_hour(hour)
        with self.memory.connect() as db:
            changes.authorize(
                f"Programar resumo diário às {hour}" if hour else "Desligar o resumo diário"
            )
            save(db, "morning", hour)
            changes.require(setting(db, "morning", None) == hour)
        return f"Resumo diário às {hour}." if hour else "Resumo diário desligado."

    def watch(self, url, minutes):
        internet.validate(url)
        if not 5 <= minutes <= 1440:
            raise HandError("Escolha um intervalo entre 5 e 1440 minutos.")
        with self.memory.connect() as db:
            changes.authorize(f"Monitorar a cada {minutes} minutos\n{url}")
            db.execute(
                """INSERT INTO watches(url,minutes,label) VALUES(?,?,'site')
                       ON CONFLICT(url) DO UPDATE SET minutes=excluded.minutes,enabled=1,checked=NULL""",
                (url, minutes),
            )
            row = db.execute(
                "SELECT id,minutes,enabled FROM watches WHERE url=?", (url,)
            ).fetchone()
            changes.require(row and row["minutes"] == minutes and row["enabled"])
            ident = row["id"]
        return f"Monitor {ident} ativo a cada {minutes} min. Avisarei quando mudar."

    def cancel(self, ident):
        with self.memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT url FROM watches WHERE id=? AND enabled=1", (ident,)
            ).fetchone()
            if not row:
                return "Monitor ativo não encontrado."
            changes.authorize(f"Pausar monitor {ident}\n{row['url']}")
            found = db.execute(
                "UPDATE watches SET enabled=0 WHERE id=? AND enabled=1", (ident,)
            ).rowcount
            changes.verify(db, "watches", ident, enabled=0)
        return "Monitor desativado." if found else "Monitor ativo não encontrado."

    def overview(self):
        with self.memory.connect() as db:
            hour = setting(db, "morning", self.cfg.morning)
            rows = db.execute("SELECT * FROM watches WHERE enabled=1 ORDER BY id").fetchall()
        lines = ["Resumo diário · " + (hour or "desligado")]
        if not self.cfg.internet:
            lines.append("Consultas externas desativadas.")
        for row in rows:
            checked = "aguardando"
            if row["checked"]:
                instant = datetime.fromisoformat(row["checked"]).astimezone(self.zone)
                checked = f"{instant:%d/%m %H:%M} · {row['last_status']}"
            lines.append(f"Monitor {row['id']} · {row['url']} · {row['minutes']} min · {checked}")
        return "\n".join(lines)

    def digest(self, now, include_google=True, agenda_only=False):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        lines = [f"Agenda de {now:%d/%m/%Y}"]
        with self.memory.connect() as db:
            rows = db.execute(
                """SELECT kind,text,due FROM items
                WHERE done=0 AND kind IN ('agenda','lembrete') AND due>=? AND due<? ORDER BY due,id""",
                (stamp(start), stamp(end)),
            ).fetchall()
        for row in rows:
            if row["kind"] == "agenda" or not agenda_only:
                hour = datetime.fromisoformat(row["due"]).astimezone(self.zone)
                lines.append(f"{hour:%H:%M} · {row['kind']} · {row['text'][:220]}")
        if include_google and self.cfg.internet and self.accounts.calendar_authorized():
            try:
                lines.extend("Google · " + line for line in self.accounts.calendar(now))
            except (HandError, ValueError, KeyError, TypeError, AttributeError):
                lines.append("Google Agenda indisponível.")
        if len(lines) == 1:
            lines.append("Sem compromissos locais para o dia.")
        lines.extend(planning.conflicts(self.memory, start, end))
        if not agenda_only:
            tasks = planning.priorities(self.memory, now, limit=8)
            if tasks:
                lines.append("Ordem sugerida para as tarefas")
                lines.extend(tasks)
        return "\n".join(lines)

    def _morning(self, now):
        today = now.date().isoformat()
        with self.memory.connect() as db:
            hour = setting(db, "morning", self.cfg.morning)
            if not hour or now.strftime("%H:%M") < hour or setting(db, "last_day") == today:
                return
        text = self.digest(now)
        # Só marca o dia se o mesmo commit gravar o aviso. Recupera após reinício.
        with self.memory.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if (
                setting(db, "last_day") != today
                and setting(db, "morning", self.cfg.morning) == hour
            ):
                notice(db, text, now)
                save(db, "last_day", today)

    def _check(self, row, now, force=False):
        if (
            not force
            and row["checked"]
            and datetime.fromisoformat(row["checked"]) + timedelta(minutes=row["minutes"]) > now
        ):
            return
        with self.memory.connect() as db:
            expected = setting(db, "expected_" + row["label"])
        health = expected.casefold() == "json:ok"
        started = time.monotonic()
        try:
            inspect = internet.inspect_health if health else internet.inspect
            status, content = inspect(row["url"])
        except (HandError, ValueError):
            status, content = "sem resposta verificável", ""
        latency = round((time.monotonic() - started) * 1000)
        passed = bool(content)
        if expected and content and not health:
            passed = expected.casefold() in content.casefold()
            status = status.split(" · ")[0] + (
                " · texto confirmado" if passed else " · texto esperado ausente"
            )
        fingerprint = (
            hashlib.sha256(content.encode()).hexdigest() if content else row["fingerprint"]
        )
        changed = row["last_status"] != status if row["checked"] else not passed
        # Desafio de navegador e ausência de resposta são a mesma situação incerta.
        if inconclusive(row["last_status"]) and inconclusive(status):
            changed = False
        if content and row["fingerprint"] and row["fingerprint"] != fingerprint:
            changed = True
            detail = "conteúdo mudou · " + status
        else:
            detail = status
        with self.memory.connect() as db:
            updated = db.execute(
                """UPDATE watches SET checked=?,last_status=?,fingerprint=?
                WHERE enabled=1 AND id=? AND checked IS ?""",
                (stamp(now), status, fingerprint, row["id"], row["checked"]),
            ).rowcount
            if updated:
                db.execute(
                    "INSERT OR REPLACE INTO probes VALUES(?,?,?,?,?)",
                    (row["id"], stamp(now), status, latency, int(passed)),
                )
                db.execute(
                    "DELETE FROM probes WHERE watch=? AND checked<?",
                    (row["id"], stamp(now - timedelta(days=7))),
                )
            if updated and changed:
                notice(db, f"{row['label']} · {detail}\n{row['url']}", now)
        log.info("acao=monitor id=%s alteracao=%s", row["id"], bool(changed))
        hint = (
            "\nResultado inconclusivo. Confira a página no navegador ou configure uma rota de saúde na Central."
            if inconclusive(status)
            else ""
        )
        return f"{row['label']} · {status} · {latency} ms\n{row['url']}{hint}"

    def tick(self, now):
        with self.lock:
            materialize(self.memory, now)
            planning.deadlines(self.memory, now)
            self._morning(now)
            if not self.cfg.internet:
                return
            with self.memory.connect() as db:
                rows = db.execute("SELECT * FROM watches WHERE enabled=1").fetchall()
            for row in rows:
                if self.stop.is_set():
                    break
                self._check(row, now)
            self.alerts.deliver(now)

    def run(self):
        while not self.stop.is_set():
            try:
                self.tick(datetime.now(self.zone))
            except Exception as exc:
                # Um serviço externo com falha não deve matar o agendador.
                log.warning("acao=rotina falhou=%s", type(exc).__name__)
            self.stop.wait(30)
