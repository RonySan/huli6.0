"""Ponto de encontro entre comandos, conversa e memória de um único proprietário."""

import logging
import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from . import continuity, desktop, dialogue, relationships
from .brain.engines import EngineError
from .brain.router import Router
from .connections import HELP, Connections
from .hands import READ_TOOLS, HandError, Hands, file_search, parse
from .memory import Memory
from .recall import plain
from .skills import ledger, projects
from .skills.router import dispatch
from .skills.schedule import FollowUp

log = logging.getLogger("huli")


class Assistant:
    def __init__(self, cfg):
        self.cfg = cfg
        self.zone = ZoneInfo(cfg.tz)
        self.memory = Memory(cfg.db)
        self.brain = Router(cfg, self.memory)
        self.hands = Hands(cfg.workspace)
        self.follow_up = FollowUp()
        self.preferences = continuity.Preferences()
        self.connections = Connections(self)

    def ask(self, text, scope="local", topic="", *, on_delta=None):
        text = re.sub(
            rf"^{re.escape(self.cfg.name)}[,\s:]+", "", text.strip(), flags=re.IGNORECASE
        ).strip()
        text = re.sub(r"^por favor,?\s+", "", text, flags=re.IGNORECASE)
        private = re.match(r"^(?:privad[oa]:|\[privad[oa]\])\s*", text, re.IGNORECASE)
        if private:
            text, scope = text[private.end() :].strip(), "private"
        if not text:
            return {"text": "Qual é o seu pedido?", "source": "local"}
        now = datetime.now(self.zone)
        text = re.sub(r"^por favor,?\s+", "", text, flags=re.IGNORECASE)
        if scope == "local":
            text = continuity.shortcut(text)
            preference = self.preferences.handle(text, self.memory, topic, now)
            if preference:
                return {"source": "memória", "text": preference}
            greeting = re.sub(
                rf"[, ]+{re.escape(self.cfg.name)}[!.?]*$", "", text, flags=re.I
            ).strip()
            if greeting != text and plain(greeting).rstrip("!?.") in {
                "oi",
                "ola",
                "bom dia",
                "boa tarde",
                "boa noite",
                "obrigado",
                "obrigada",
                "valeu",
            }:
                reply, _ = self.brain.rules.answer(greeting, topic)
                self.memory.exchange(text, self.cfg.name, reply, topic)
                return {"source": "regras", "text": reply}
            if plain(text).rstrip("?.! ") in {
                "diagnostico ollama",
                "testar ollama",
                "teste do ollama",
            }:
                log.info("acao=diagnostico_ollama")
                return {"source": "diagnóstico", "text": self.brain.diagnose()}
            text, clarification = self.follow_up.resolve(text, topic)
            if clarification:
                return {"source": "lembretes", "text": clarification}
            project = projects.progress(text, self.memory, topic, now)
            if project:
                return {"source": "projetos", "text": project}
            found = (
                continuity.timeline(text, self.memory, topic, now)
                or relationships.answer(text, self.memory, topic, now)
                or dialogue.recall_command(text, self.memory, topic)
            )
            if found:
                return {"source": "memória", "text": found}
            family, remaining = dialogue.family_request(text)
            if family:
                return self._remember_family(family, remaining, topic, now, on_delta)
            statement = dialogue.profile_statement(text)
            if statement:
                slot, record, reply = statement
                ident = self.memory.set_profile(slot, record)
                dialogue.point_to(self.memory, topic, ident, now)
                log.info("acao=perfil_atualizado")
                return {"source": "memória", "text": f"{reply} Atualizei a memória {ident}."}
            answer = dialogue.profile_answer(text, self.memory, self.cfg.user)
            if answer:
                return {"source": "memória", "text": answer}
            text, clarification = dialogue.resolve(text, self.memory, topic, now)
            if clarification:
                return {"source": "contexto", "text": clarification}
        # "Pesquise nas notas" e "busque nas memórias" nunca são buscas na internet.
        if re.match(
            r"^(?:busque|pesquise|buscar|procure|encontre) (?:nas )?mem[oó]rias\b",
            text,
            re.IGNORECASE,
        ):
            return {
                "source": "memória",
                "text": "No modo Local, diga “busque nas memórias” e o assunto que deseja encontrar.",
            }
        result = dispatch(text, self.memory, now)
        if result:
            source, answer = result
            if scope == "local":
                dialogue.remember_item(self.memory, topic, source, answer, now)
            if source == "ajuda":
                answer += (
                    "\n\nConversa · O que conversamos ontem? • Minhas preferências • Minha família"
                    "\nPlanejamento · Minhas prioridades • Conflitos de agenda • Como anda o projeto Oficina?"
                    "\nTestar o modelo local · diagnóstico ollama\n\n" + HELP
                )
        else:
            if re.match(
                r"^(?:busque|pesquise) (?:nas |as )?(?:notas|anota[cç][oõ]es)\b",
                text,
                re.IGNORECASE,
            ):
                return {"source": "notas", "text": "Que termo devo procurar nas notas?"}
            if search := file_search(text):
                return self._hands_command(text, search)
            connected = self.connections.ask(text, scope, now)
            if connected is not None:
                return connected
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
            source, answer, hand_proposal = self.brain.local_answer(
                text, self.hands, topic if scope == "local" else None, on_delta=on_delta
            )
            if hand_proposal:
                return self._approval(hand_proposal)
            if re.match(r"^openai\s*:", text, re.IGNORECASE):
                answer = (
                    "Pedido mantido localmente pelo modo ou pela regra de privacidade.\n" + answer
                )
            if scope == "local" and (source == "ollama" or self.cfg.engine == "rules"):
                # Comandos e ações de exclusão não geram uma segunda cópia no histórico.
                self.memory.exchange(text, self.cfg.name, answer, topic)
        log.info("acao=responder origem=%s modo=%s", source, scope)
        return {"text": answer, "source": source}

    def _remember_family(self, family, remaining, topic, now, on_delta):
        # O perfil já estará persistido se o modelo demorar ou estiver desligado.
        ids = self.memory.set_profiles({key: record for key, (record, _) in family.items()})
        log.info("acao=perfil_atualizado quantidade=%d", len(ids))
        confirmation = "Guardei na memória. " + " ".join(reply for _, reply in family.values())
        ident = next(iter(ids.values())) if len(ids) == 1 else None
        dialogue.point_to(self.memory, topic, ident, now)
        if not remaining:
            return {"source": "memória", "text": confirmation}
        # O trecho restante admite apenas consultas e conversa, nunca ações.
        report = ledger.query(remaining, self.memory, now)
        if report:
            return {"source": "finanças", "text": confirmation + "\n\n" + report}
        source, answer, _ = self.brain.local_answer(
            remaining, hands=None, topic=topic, on_delta=on_delta
        )
        if source == "ollama" or self.cfg.engine == "rules":
            self.memory.exchange(remaining, self.cfg.name, answer, topic)
        return {"source": source, "text": confirmation + "\n\n" + answer}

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

    def _hands_command(self, text, parsed=None):
        """Pedidos diretos em português; leitura executa, escrita propõe."""
        parsed = parsed or parse(text)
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
