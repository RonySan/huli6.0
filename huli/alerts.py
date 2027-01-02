"""Permissão persistente e revogável para um único tipo de mensagem da Meta."""

import json
import logging
import re
import threading
from datetime import UTC, timedelta, datetime

from . import changes
from .hands import HandError

log = logging.getLogger("huli")

SCHEMA = """
CREATE TABLE IF NOT EXISTS alert_grant (
 id INTEGER PRIMARY KEY CHECK(id=1), policy TEXT NOT NULL, since TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alert_log (
 item INTEGER PRIMARY KEY, attempted TEXT NOT NULL, state TEXT NOT NULL
);
"""


class Alerts:
    def __init__(self, memory, accounts):
        self.memory = memory
        self.accounts = accounts
        self.cfg = accounts.cfg
        self.lock = threading.Lock()
        with memory.connect() as db:
            db.executescript(SCHEMA)
            if not self.ready:
                db.execute("DELETE FROM alert_grant")
            else:
                db.execute("DELETE FROM alert_grant WHERE policy<>?", (self.policy,))

    @property
    def ready(self):
        cfg = self.cfg
        return bool(
            cfg.internet
            and cfg.wa_token
            and cfg.wa_phone.isdigit()
            and re.fullmatch(r"v\d+\.\d+", cfg.wa_version)
            and re.fullmatch(r"[1-9][0-9]{7,14}", cfg.wa_dest)
            and re.fullmatch(r"[a-z0-9_]{1,100}", cfg.wa_template)
        )

    @property
    def policy(self):
        return json.dumps(
            [
                "aviso-generico-v1",
                self.cfg.wa_phone,
                self.cfg.wa_dest,
                self.cfg.wa_template,
                "pt_BR",
            ]
        )

    def status(self):
        with self.memory.connect() as db:
            active = db.execute(
                "SELECT 1 FROM alert_grant WHERE policy=?", (self.policy,)
            ).fetchone()
            last = db.execute(
                "SELECT state,attempted FROM alert_log ORDER BY attempted DESC LIMIT 1"
            ).fetchone()
        return {"ready": self.ready, "enabled": bool(active), "last": dict(last) if last else None}

    def propose(self, hands):
        if not self.ready:
            raise HandError(
                "Configure HULI_WA_PHONE_ID, HULI_WA_TOKEN, HULI_WA_DESTINO e HULI_WA_MODELO no .env."
            )
        preview = (
            f"Autorizar alertas automáticos via WhatsApp Business para +{self.cfg.wa_dest}\n"
            f"Modelo da Meta: {self.cfg.wa_template} · pt_BR · sem parâmetros.\n"
            "Confira o texto publicado desse modelo na Meta. A HULI pede um envio por lote de "
            "avisos ou lembretes vencidos, sem incluir conversas, compromissos, URLs ou títulos. "
            "Podem incidir tarifas da Meta. Vale até ‘desativar alertas WhatsApp’ ou troca da configuração."
        )
        return hands.external("alertas_whatsapp", preview, self.enable)

    def enable(self):
        with self.lock, self.memory.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO alert_grant VALUES(1,?,?)",
                (self.policy, datetime.now(UTC).isoformat()),
            )
            changes.verify(db, "alert_grant", 1, policy=self.policy)
        return "Alertas automáticos ativados. Para revogar, diga desativar alertas WhatsApp."

    def disable(self):
        with self.lock, self.memory.connect() as db:
            changes.authorize("Desativar os alertas automáticos por WhatsApp")
            db.execute("DELETE FROM alert_grant")
            changes.absent(db, "alert_grant", 1)
        return "Alertas automáticos desativados."

    def deliver(self, now):
        if not self.ready:
            return
        with self.lock:
            stamp = now.astimezone(UTC).isoformat()
            with self.memory.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                grant = db.execute(
                    "SELECT since FROM alert_grant WHERE policy=?", (self.policy,)
                ).fetchone()
                if not grant:
                    return
                last = (now.astimezone(UTC) - timedelta(minutes=5)).isoformat()
                if db.execute(
                    "SELECT 1 FROM alert_log WHERE attempted>? LIMIT 1", (last,)
                ).fetchone():
                    return
                rows = db.execute(
                    """SELECT id FROM items WHERE kind IN ('aviso','lembrete') AND done=0
                    AND due>=? AND due<=? AND NOT EXISTS(SELECT 1 FROM alert_log WHERE item=items.id)""",
                    (grant["since"], stamp),
                ).fetchall()
                if not rows:
                    return
                # A reserva precede o POST. Uma queda após o envio não dispara outro pagamento.
                db.executemany(
                    "INSERT INTO alert_log VALUES(?,?,'sem confirmação')",
                    [(r["id"], stamp) for r in rows],
                )
            try:
                self.accounts.whatsapp_template()
                state = "aceito pela Meta"
            except HandError:
                state = "sem confirmação"
            with self.memory.connect() as db:
                db.execute("UPDATE alert_log SET state=? WHERE attempted=?", (state, stamp))
            log.info("acao=alerta_whatsapp estado=%s", state)
