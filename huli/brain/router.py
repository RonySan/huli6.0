"""Decide se vale propor uma tarefa externa. Conversas ficam isoladas desse fluxo."""

import re
import secrets
import threading
import time

from .budget import Budget
from .engines import Engine, EngineError, Ollama, OpenAI, Rules

PRIVATE = re.compile(
    r"\b(?:privad[oa]s?|sigiloso|confidencial|pessoal|meu|minha|meus|minhas|eu|comigo|"
    r"fam[ií]lia|esposa|marido|filh[oa]s?|sogr[oa]s?|pai|m[ãa]e|di[aá]rio|sa[uú]de|paciente|endere[cç]o|"
    r"telefone|senha|token|segredo|cpf|cnpj|pix|api[_ -]?key|sal[aá]rio|d[ií]vida)\b"
    r"|[\w.+-]+@[\w.-]+|\bsk-[\w-]+|(?:\d[\s.()+-]*){9,}",
    re.IGNORECASE,
)
TECHNICAL = re.compile(
    r"\b(?:c[oó]digo|algoritmo|refatore|arquitetura|programa[cç][aã]o|sql|python|"
    r"laravel|demonstre|racioc[ií]nio|complexidade|analise|compare|revise)\b",
    re.IGNORECASE,
)


def eligible(text, cfg, scope):
    if scope != "work" or cfg.engine == "rules" or not cfg.cloud_enabled:
        return False
    # Defesa adicional. O isolamento principal vem do modo e da revisão explícita.
    if PRIVATE.search(text) or re.search(r"\b" + re.escape(cfg.user) + r"\b", text, re.IGNORECASE):
        return False
    explicit = re.match(r"^openai\s*:", text, re.IGNORECASE)
    technical = TECHNICAL.search(text)
    minimum = 700 if cfg.engine == "openai" else 1500
    return bool(explicit or len(text) >= 6000 or (technical and len(text) >= minimum))


class Router:
    def __init__(self, cfg, memory):
        self.cfg = cfg
        self.rules: Engine = Rules(cfg, memory)
        self.local = Ollama(cfg, memory)
        self.budget = Budget(cfg, memory)
        self.cloud: Engine = OpenAI(cfg, self.budget)
        self.pending = {}
        self.lock = threading.Lock()

    def diagnose(self):
        if self.cfg.engine == "rules":
            return "A HULI está no modo de regras. Para conversar, defina HULI_ENGINE=ollama no .env e reinicie a HULI."
        try:
            return self.local.diagnose()
        except EngineError as exc:
            return str(exc)

    def local_answer(self, text, hands=None, topic=None, on_delta=None):
        """Devolve (origem, resposta, proposta_das_mãos_ou_None)."""
        if self.cfg.engine == "rules":
            return "regras", self.rules.answer(text, topic)[0], None
        try:
            answer, proposal = self.local.answer(text, hands, topic, on_delta=on_delta)
            return "ollama", answer, proposal
        except EngineError as exc:
            return "regras", f"{exc}\n{self.rules.answer(text, topic)[0]}", None

    def continue_after_tool(self, context, tool, result, hands):
        answer, proposal = self.local.continue_after_tool(context, tool, result, hands)
        return "ollama", answer, proposal

    def propose(self, text, scope):
        if not eligible(text, self.cfg, scope):
            return None
        task = re.sub(r"^openai\s*:\s*", "", text, count=1, flags=re.IGNORECASE).strip()
        if not task:
            return None
        # Apenas uma referência aleatória sai no protocolo, junto da prévia exata.
        ticket = secrets.token_urlsafe(24)
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
            if len(self.pending) >= 16:
                self.pending.pop(next(iter(self.pending)))
            self.pending[ticket] = (now + 120, task)
        return {
            "ticket": ticket,
            "preview": task,
            "model": self.cfg.cloud_model,
            "reserve_usd": self.budget.estimate(task) / 1_000_000,
        }

    def decide(self, ticket, action):
        with self.lock:
            entry = self.pending.pop(ticket, None)
        if not entry or entry[0] <= time.monotonic():
            raise ValueError("Confirmação expirada ou já usada. Reenvie a tarefa.")
        if action == "cancel":
            return "local", "Envio cancelado."
        if action == "local":
            source, answer, _ = self.local_answer(entry[1])
            return source, answer
        if action != "public_work_confirmed":
            raise ValueError("Confirmação inválida.")
        try:
            return "openai", self.cloud.answer(entry[1])
        except EngineError as error:
            return "aviso", str(error)
