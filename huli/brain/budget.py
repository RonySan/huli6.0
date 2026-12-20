"""Contabilidade em milionésimos de dólar. Arredondamento sempre para cima no custo."""

from datetime import datetime
from decimal import ROUND_CEILING
from zoneinfo import ZoneInfo

OUTPUT_LIMIT = 2048


class LimitReached(Exception):
    pass


class Budget:
    def __init__(self, cfg, memory):
        self.cfg = cfg
        self.memory = memory

    def month(self):
        return datetime.now(ZoneInfo(self.cfg.tz)).strftime("%Y-%m")

    def cost(self, incoming, outgoing):
        value = incoming * self.cfg.input_rate + outgoing * self.cfg.output_rate
        return int(value.to_integral_value(rounding=ROUND_CEILING))

    def estimate(self, text):
        # Margem para o formato da requisição. Não se envia contexto à nuvem.
        return self.cost(len(text.encode("utf-8")) + 512, OUTPUT_LIMIT)

    def reserve(self, text):
        month = self.month()
        amount = self.estimate(text)
        with self.memory.connect() as db:
            # Uma segunda conexão deve esperar o primeiro cálculo e a gravação.
            db.execute("BEGIN IMMEDIATE")
            spent = db.execute(
                "SELECT COALESCE(SUM(micros),0) FROM usage WHERE month=?",
                (month,),
            ).fetchone()[0]
            if spent + amount > int(self.cfg.monthly * 1_000_000):
                raise LimitReached()
            return db.execute(
                "INSERT INTO usage(month,micros,status,model) VALUES (?,?,'reservado',?)",
                (month, amount, self.cfg.cloud_model),
            ).lastrowid

    def settle(self, ident, incoming, outgoing):
        with self.memory.connect() as db:
            db.execute(
                """UPDATE usage SET micros=?, status='medido', input_tokens=?, output_tokens=?
                   WHERE id=? AND status='reservado'""",
                (self.cost(incoming, outgoing), incoming, outgoing, ident),
            )

    def summary(self):
        month = self.month()
        with self.memory.connect() as db:
            rows = db.execute(
                """SELECT status, sum(micros) amount, count(*) calls,
                   sum(input_tokens) inputs, sum(output_tokens) outputs
                   FROM usage WHERE month=? GROUP BY status""",
                (month,),
            ).fetchall()
        result = {
            "month": month,
            "limit_usd": float(self.cfg.monthly),
            "measured_usd": 0,
            "reserved_usd": 0,
            "requests": 0,
            "input_tokens": 0,
            "output_tokens": 0,
        }
        for row in rows:
            key = "measured_usd" if row["status"] == "medido" else "reserved_usd"
            result[key] = row["amount"] / 1_000_000
            result["requests"] += row["calls"]
            result["input_tokens"] += row["inputs"] or 0
            result["output_tokens"] += row["outputs"] or 0
        return result
