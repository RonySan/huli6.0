"""Ponto de encontro entre comandos, conversa e memória de um único proprietário."""

import logging
import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from . import desktop
from .brain.engines import EngineError
from .brain.router import Router
from .connections import Connections, HELP
from .hands import READ_TOOLS, HandError, Hands, parse
from .memory import Memory
from .skills.router import dispatch

log = logging.getLogger("huli")


class Assistant:
    def __init__(self, cfg):
        self.cfg = cfg
        self.zone = ZoneInfo(cfg.tz)
        self.memory = Memory(cfg.db)
        self.brain = Router(cfg, self.memory)
        self.hands = Hands(cfg.workspace)
        self.connections = Connections(self)

    def ask(self, text, scope="local"):
        text = re.sub(
            rf"^{re.escape(self.cfg.name)}[,\s:]+", "", text.strip(), flags=re.IGNORECASE
        ).strip()
        private = re.match(r"^(?:privad[oa]:|\[privad[oa]\])\s*", text, re.IGNORECASE)
        if private:
            text, scope = text[private.end() :].strip(), "private"
        if not text:
            return {"text": "Qual é o seu pedido?", "source": "local"}
        now = datetime.now(self.zone)
        connected = self.connections.ask(text, scope, now)
        if connected is not None:
            return connected
        result = dispatch(text, self.memory, now)
        if result:
            source, answer = result
            if source == "ajuda":
                answer += "\n\n" + HELP
        else:
            hand = self._hands_command(text)
            if hand is not None:
                return hand
            proposal = self.brain.propose(text, scope)
            if proposal:
                log.info("acao=proposta_openai")
                return {
                    "source": "revisão",
                    "proposal": proposal,
                    "text": "A OpenAI usa créditos. Confira a prévia e confirme somente uma tarefa pública.",
                }
            # As mãos só existem no motor local: conteúdo de arquivo nunca
            # acompanha uma tarefa para a nuvem.
            source, answer, hand_proposal = self.brain.local_answer(text, self.hands)
            if hand_proposal:
                return self._approval(hand_proposal)
            if re.match(r"^openai\s*:", text, re.IGNORECASE):
                answer = (
                    "Pedido mantido localmente pelo modo ou pela regra de privacidade.\n" + answer
                )
            if scope == "local":
                # Comandos e ações de exclusão não geram uma segunda cópia no histórico.
                self.memory.exchange(text, self.cfg.name, answer)
        log.info("acao=responder origem=%s modo=%s", source, scope)
        return {"text": answer, "source": source}

    def _approval(self, proposal):
        log.info("acao=maos_aguardando ferramenta=%s", proposal["tool"])
        return {
            "source": "aprovação",
            "hand_proposal": proposal,
            "text": (
                "Quero usar as mãos. Confira exatamente o que será feito e "
                "aprove ou recuse; nada acontece sem a sua aprovação."
            ),
        }

    def _hands_command(self, text):
        """Pedidos diretos em português; leitura executa, escrita propõe."""
        parsed = parse(text)
        try:
            if parsed is None:
                result = desktop.route(self.hands, text)
                if result is None:
                    return None
                if isinstance(result, dict):
                    return self._approval(result)
                return {"source": "computador", "text": result}
            tool, args = parsed
            if tool in READ_TOOLS:
                answer = self.hands.run_read(tool, args)
                log.info("acao=maos_leitura ferramenta=%s", tool)
                return {"text": answer, "source": "mãos"}
            return self._approval(self.hands.propose(tool, args))
        except HandError as error:
            return {"text": str(error), "source": "mãos"}

    def decide_hand(self, ticket, approve):
        result, context, tool = self.hands.decide(ticket, approve)
        log.info("acao=decisao_maos ferramenta=%s aprovado=%s", tool, approve)
        if context is None:
            return {"text": result, "source": "mãos"}
        # O modelo pediu a ferramenta: o resultado volta para ele concluir.
        try:
            source, answer, proposal = self.brain.continue_after_tool(
                context, tool, result, self.hands
            )
        except EngineError:
            return {"text": result, "source": "mãos"}
        if proposal:
            combined = self._approval(proposal)
            combined["text"] = result + "\n\n" + combined["text"]
            return combined
        return {"text": result + "\n\n" + answer, "source": source}

    def confirm(self, ticket, action):
        source, answer = self.brain.decide(ticket, action)
        log.info("acao=decisao_creditos origem=%s", source)
        return {"text": answer, "source": source}

    def due(self):
        now = datetime.now(UTC).isoformat()
        notices = self.memory.items("aviso", now)
        for row in notices:
            row["kind"] = "aviso"
        return notices + self.memory.items("lembrete", now)
