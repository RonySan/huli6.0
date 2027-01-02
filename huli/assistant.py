"""Ponto de encontro entre comandos, conversa e memória de um único proprietário."""

import logging
import re
import sqlite3
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from . import changes, continuity, desktop, dialogue, intent, relationships
from .brain.router import Router
from .brain.transport import finish_generation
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

    def request(self, text, scope="local", topic="", *, on_delta=None):
        """Entrada de texto e voz dos clientes. O servidor decide se precisa de prévia."""
        now = datetime.now(self.zone)
        try:
            with changes.reviewing(text) as plan:
                return self.ask(text, scope, topic, on_delta=on_delta, now=now)
        except changes.Preview as proposal:
            preview = proposal.text

        def execute():
            with changes.reviewing(plan.command, preview) as approval:
                result = self.ask(plan.command, scope, topic, now=now)
                if not approval.used:
                    return {
                        "source": "local",
                        "text": "Não executei nada. O registro ou o pedido mudou. Confira e peça novamente.",
                    }
                return result

        return self._approval(self.hands.external("registro_local", preview, execute))

    def ask(self, text, scope="local", topic="", *, on_delta=None, now=None):
        """Executor interno. Os clientes entram por request para obter aprovação prévia."""
        try:
            return self._ask(text, scope, topic, on_delta, now or datetime.now(self.zone))
        except changes.Unverified as exc:
            return {"source": "verificação", "text": str(exc)}
        except sqlite3.Error:
            return {
                "source": "verificação",
                "text": "Não consegui conferir o banco local. Consulte o registro antes de repetir.",
            }

    def _ask(self, text, scope, topic, on_delta, now):
        text = re.sub(
            rf"^{re.escape(self.cfg.name)}[,\s:]+", "", text.strip(), flags=re.IGNORECASE
        ).strip()
        text = re.sub(r"^por favor,?\s+", "", text, flags=re.IGNORECASE)
        private = re.match(r"^(?:privad[oa]:|\[privad[oa]\])\s*", text, re.IGNORECASE)
        if private:
            text, scope = text[private.end() :].strip(), "private"
        if not text:
            return {"text": "Qual é o seu pedido?", "source": "local"}
        text = re.sub(r"^por favor,?\s+", "", text, flags=re.IGNORECASE)
        # O conteúdo de "lembre que" é um fato. "Me lembre de" continua sendo um lembrete.
        text = re.sub(r"^(?:me )?lembre(?:-se)? que\s+", "Guarde que ", text, flags=re.I)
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
            original = text
            text, clarification = self.follow_up.resolve(text, topic)
            if text != original:
                changes.resolve(text)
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
                ident = self.memory.set_profile(slot, record, topic)
                dialogue.point_to(self.memory, topic, ident, now)
                log.info("acao=perfil_atualizado")
                return {"source": "memória", "text": f"{reply} Atualizei a memória {ident}."}
            answer = dialogue.profile_answer(text, self.memory, self.cfg.user)
            if answer:
                return {"source": "memória", "text": answer}
            original = text
            text, clarification = dialogue.resolve(text, self.memory, topic, now)
            if text != original:
                changes.resolve(text)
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
        result = dispatch(text, self.memory, now, topic if scope == "local" else "")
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
            if re.match(
                r"^(?:busque|buscar|procure|procurar|pesquise|pesquisar|encontre)\b", text, re.I
            ) and re.search(r"\b(?:notas|anotacoes|memorias)\b", plain(text)):
                return {
                    "source": "notas",
                    "text": "Use “busque portão nas minhas notas” ou “busque nas memórias portão”.",
                }
            if search := file_search(text):
                return self._hands_command(text, search)
            connected = self.connections.ask(text, scope, now)
            if connected is not None:
                return connected
            action = intent.requested(text)
            # Um alvo local malformado jamais é interpretado como nome de arquivo para apagar.
            if (
                action
                and re.match(r"^(?:apag|exclu)", plain(text))
                and not re.search(r"\b(?:arquivo|pasta)\b", plain(text))
                and intent.TARGET.search(plain(text))
            ):
                return {"source": "local", "text": intent.guidance(text)}
            hand = self._hands_command(text)
            if hand is not None:
                return hand
            # Pedidos de arquivos compostos podem propor uma ferramenta, nunca um recibo livre.
            if action and not re.search(
                r"\b(?:arquivo|pasta|diretorio|leia|terminal|git|pytest)\b", plain(text)
            ):
                return {"source": "local", "text": intent.guidance(text)}
            proposal = None if action else self.brain.propose(text, scope)
            if proposal:
                log.info("acao=proposta_openai")
                return {
                    "source": "revisão",
                    "proposal": proposal,
                    "text": "A OpenAI usa créditos. Confira a prévia e confirme somente uma tarefa pública.",
                }
            # As mãos só existem no motor local: conteúdo de arquivo nunca
            # acompanha uma tarefa para a nuvem.
            stream = intent.SafeStream(on_delta) if on_delta and not action else None
            source, answer, hand_proposal = self.brain.local_answer(
                text, self.hands, topic if scope == "local" else None, on_delta=stream
            )
            finish_generation()
            if hand_proposal:
                return self._approval(hand_proposal)
            if action or (
                source == "ollama" and (intent.claim(answer) or (stream and stream.blocked))
            ):
                return {"source": "local", "text": intent.guidance(text)}
            if stream and source == "ollama":
                stream.flush()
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
        ids = self.memory.set_profiles({key: record for key, (record, _) in family.items()}, topic)
        log.info("acao=perfil_atualizado quantidade=%d", len(ids))
        confirmation = "Guardei na memória. " + " ".join(reply for _, reply in family.values())
        ident = next(iter(ids.values())) if len(ids) == 1 else None
        dialogue.point_to(self.memory, topic, ident, now)
        if not remaining:
            return {"source": "memória", "text": confirmation}
        # O trecho restante admite apenas consultas e conversa, nunca ações.
        if intent.requested(remaining):
            return {
                "source": "memória",
                "text": confirmation
                + "\n\nQuanto ao segundo pedido, "
                + intent.guidance(remaining),
            }
        report = ledger.query(remaining, self.memory, now)
        if report:
            return {"source": "finanças", "text": confirmation + "\n\n" + report}
        source, answer, _ = self.brain.local_answer(
            remaining, hands=None, topic=topic, on_delta=on_delta
        )
        if source == "ollama" and intent.claim(answer):
            return {"source": "memória", "text": confirmation + "\n\n" + intent.guidance(remaining)}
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
            detail = str(error)
            if intent.requested(text):
                detail += "\n" + intent.guidance(text)
            return {"text": detail, "source": "mãos"}

    def decide_hand(self, ticket, approve):
        result, _, tool = self.hands.decide(ticket, approve)
        log.info("acao=decisao_maos ferramenta=%s aprovado=%s", tool, approve)
        # A confirmação vem exclusivamente da ferramenta, inclusive na recusa ou falha.
        if isinstance(result, dict):
            return result
        return {"text": result, "source": "mãos"}

    def confirm(self, ticket, action):
        source, answer = self.brain.decide(ticket, action)
        log.info("acao=decisao_creditos origem=%s", source)
        if source in {"ollama", "openai"} and intent.claim(answer):
            return {
                "text": "A resposta do modelo não comprova nenhuma ação. Confira os registros locais e use um comando de ajuda.",
                "source": "verificação",
            }
        return {"text": answer, "source": source}

    def due(self):
        now = datetime.now(UTC).isoformat()
        notices = self.memory.items("aviso", now)
        for row in notices:
            row["kind"] = "aviso"
        return notices + self.memory.items("lembrete", now)
