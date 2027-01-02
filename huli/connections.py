"""Comandos explícitos para o mundo externo. Nenhuma resposta recebida é reexecutada."""

import logging
import re
from datetime import datetime, timedelta
from functools import partial
from urllib.parse import parse_qsl

from . import changes, internet, planning
from .accounts import Accounts
from .brain.router import PRIVATE
from .brain.engines import EngineError
from .hands import HandError
from .routines import Routines, appointment

log = logging.getLogger("huli")
HELP = """Internet · tempo em São Paulo • pesquise café • preço de café • MEDYNX está no ar?
Leia a página https://example.org • compare https://example.org e https://example.com
Vigie https://example.org a cada 30 minutos • rotinas • parar monitor 1
Agenda · agende amanhã às 15:30 visita • agenda amanhã • resumo do dia • resumo diário às 07:00
Computador · listar programas • abra o VS Code • busque contrato nos arquivos • organize os arquivos • mova teste.txt para Pasta/teste.txt
Sistemas · status OSSisten • status MEDYNX • ativar alertas WhatsApp • desativar alertas WhatsApp
Contas · agenda Google • resumir e-mails • resumir WhatsApp • ajuda contas"""
ACCOUNT_HELP = """Agende no Google amanhã às 15:30 visita
Rascunhe e-mail para pessoa@example.org | Assunto | Texto
Envie e-mail para pessoa@example.org | Assunto | Texto
Envie WhatsApp para +5511999999999 | Texto
Envie formulário https://example.org/contato | assunto=Teste&texto=Olá
A prévia completa aparece antes da confirmação. Para configurar as contas, consulte o README."""


def when(date, hour, now):
    try:
        if "/" in date:
            day = datetime.strptime(date, "%d/%m/%Y").date()
        else:
            day = now.date() + timedelta(days=int(date.lower().startswith("amanh")))
        normalized = hour.lower().replace("h", ":").rstrip(":")
        clock = datetime.strptime(normalized, "%H:%M" if ":" in normalized else "%H").time()
        return datetime.combine(day, clock, tzinfo=now.tzinfo)
    except ValueError:
        raise HandError("Use uma data válida e hora no formato HH:MM.") from None


class Connections:
    def __init__(self, bot):
        self.bot = bot
        self.cfg = bot.cfg
        self.accounts = Accounts(bot.cfg)
        self.jobs = Routines(bot, self.accounts)

    def ask(self, text, scope, now):
        try:
            result = self.route(text, scope, now)
        except HandError as exc:
            result = str(exc)
        except (AttributeError, TypeError, KeyError, IndexError, ValueError, RecursionError):
            result = "Formato inesperado. Confira o comando em ajuda ou tente outra fonte."
        if result is None:
            return None
        if isinstance(result, dict):
            return self.bot._approval(result)
        log.info("acao=consulta_ou_rotina modo=%s", scope)
        return {"source": "assistente", "text": result}

    def summary(self, excerpts):
        if self.cfg.engine != "rules" and excerpts:
            try:
                return self.bot.brain.local.summarize(excerpts)
            except EngineError:
                pass
        return excerpts

    def route(self, text, scope, now):
        def match(pattern):
            return re.fullmatch(pattern, text, re.I | re.S)

        def external():
            if scope == "private":
                raise HandError("Modo privado ativo. A consulta externa foi bloqueada.")
            if not self.cfg.internet:
                raise HandError("Acesso externo desativado em HULI_INTERNET.")

        approve = self.bot.hands.external
        jobs = self.jobs
        overview = planning.overview(text, self.bot.memory, now)
        if overview:
            return overview
        if match(r"(?:ativar|ative) alertas (?:no |pelo )?whatsapp[.!]?"):
            external()
            return jobs.alerts.propose(self.bot.hands)
        if match(r"(?:desativar|desative|parar) alertas (?:no |pelo )?whatsapp[.!]?"):
            return jobs.alerts.disable()
        if match(r"ajuda contas"):
            return ACCOUNT_HELP
        if match(r"rotinas|monitores|listar rotinas"):
            return jobs.overview()
        if m := match(r"(?:parar|cancelar) monitor (\d{1,15})"):
            return jobs.cancel(int(m[1]))
        if m := match(r"resumo di[aá]rio (?:[àa]s )?(\d\d:\d\d)"):
            return jobs.set_morning(m[1])
        if match(r"(?:parar|cancelar) resumo di[aá]rio"):
            return jobs.set_morning("")
        if match(
            r"(?:resumo (?:da manh[ãa]|do dia|de hoje)|como (?:est[aá]|vai ser) (?:o )?meu dia|planeje (?:o )?meu dia|o que tenho (?:para |pra )?hoje)[?.!]?"
        ):
            return jobs.digest(now, include_google=scope != "private")
        if m := match(r"agenda(?: (hoje|amanh[ãa]))?[?]?"):
            day = now + timedelta(days=int(bool(m[1] and m[1].lower() != "hoje")))
            return jobs.digest(day, include_google=scope != "private", agenda_only=True)
        if m := match(
            r"(?:agende|agendar|compromisso)( no google)? (hoje|amanh[ãa]|\d\d/\d\d/\d{4}) "
            r"(?:[àa]s )?(\d{1,2}(?::\d\d|h(?:\d\d)?)?) (.+)"
        ):
            start = when(m[2], m[3], now)
            title = m[4].strip()
            if not title or len(title) > 250 or start <= now:
                raise HandError("Informe um título curto e uma data futura.")
            if not m[1]:
                return appointment(start, title, self.bot.memory, now)
            external()
            return approve(
                "agenda_google",
                f"Google Agenda principal · {start:%d/%m/%Y %H:%M} "
                f"({self.cfg.tz}) · 1 hora · aviso 24 h antes\n{title}",
                partial(self.accounts.create_event, start, title),
            )
        if match(r"(?:resumir |resuma |ler )?(?:mensagens (?:do )?)?whatsapp"):
            with self.bot.memory.connect() as db:
                msgs = db.execute(
                    "SELECT sender,body FROM inbox ORDER BY id DESC LIMIT 10"
                ).fetchall()
            excerpts = "\n".join(f"{r['sender']} · {r['body'][:220]}" for r in msgs)
            if match(r"resum(?:ir|a) .*"):
                excerpts = self.summary(excerpts)
            return excerpts or "Sem mensagens do webhook."
        if match(r"apagar mensagens (?:do )?whatsapp"):
            with self.bot.memory.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                count = db.execute("SELECT count(*) FROM inbox").fetchone()[0]
                changes.authorize(f"Apagar todas as {count} mensagens da caixa local de WhatsApp")
                db.execute("DELETE FROM inbox")
                changes.require(not db.execute("SELECT 1 FROM inbox LIMIT 1").fetchone())
            return "Mensagens removidas da caixa local."
        if match(r"agenda google"):
            external()
            return "\n".join(self.accounts.calendar(now)) or "Sem compromissos hoje no Google."
        if match(r"(?:resumir |resuma |ler )?(?:meus )?e-?mails"):
            external()
            excerpts = self.accounts.emails()
            if match(r"resum(?:ir|a) .*"):
                excerpts = self.summary(excerpts)
            return excerpts or "Caixa de entrada vazia."
        if m := match(
            r"(rascunhe|envie) e-?mail para ([\w.+-]+@[\w.-]+\.[a-z]{2,})\s*\|\s*([^|\r\n]{1,200})\|\s*(.+)"
        ):
            external()
            draft = m[1].casefold() == "rascunhe"
            to, subject, body = m[2], m[3].strip(), m[4]
            action = "Salvar rascunho no Gmail" if draft else "ENVIAR pelo Gmail"
            return approve(
                "gmail",
                f"{action}\nPara: {to}\nAssunto: {subject}\n\n{body}",
                partial(self.accounts.mail, to, subject, body, draft),
            )
        if m := match(
            r"(?:envie|enviar) (?:mensagem (?:no )?)?whatsapp para \+?([1-9]\d{7,14})\s*\|\s*(.{1,4096})"
        ):
            external()
            return approve(
                "whatsapp",
                f"ENVIAR pelo WhatsApp Business para +{m[1]}\n\n{m[2]}",
                partial(self.accounts.whatsapp, m[1], m[2]),
            )
        if m := match(r"envie formul[aá]rio (\S+) \|\s*(.+)"):
            external()
            url = m[1]
            internet.validate(url)
            fields = parse_qsl(m[2], keep_blank_values=True, strict_parsing=True, max_num_fields=20)
            if not fields or len(m[2]) > 5000:
                raise HandError("Confira os campos do formulário em ajuda contas.")
            preview = "\n".join(f"{key!r} = {value!r}" for key, value in fields)
            return approve(
                "formulario",
                f"POST para {url}\n{preview}",
                partial(internet.post_form, url, fields),
            )
        if match(r"(?:envie|enviar|rascunhe) (?:e-?mail|whatsapp|formul[aá]rio|mensagem)\b.*"):
            return ACCOUNT_HELP
        if m := match(r"(?:vigie|monitore|monitorar) (\S+)(?: a cada (\d{1,5}) min(?:utos?)?)?"):
            external()
            return jobs.watch(self.address(m[1]), int(m[2] or 15))
        if m := match(
            r"(?:o )?(\S+) est[aá] no ar\??|(?:status|verifique) (?:do )?(medynx|ossisten|https://\S+)"
        ):
            external()
            target = m[1] or m[2]
            if target.lower() in {"medynx", "ossisten"}:
                return jobs.check_named(target, now)
            url = self.address(target)
            return f"{url}\n{internet.inspect(url)[0]}"
        if m := match(r"(?:leia|ler|abra) (?:(?:a )?(?:p[aá]gina|site) )?(https://\S+)"):
            external()
            return internet.read(m[1])
        if m := match(r"compare (https://\S+) (?:e |com )?(https://\S+)"):
            external()
            return internet.compare(m[1], m[2])
        if m := match(
            r"(?:(?:como est[aá] |qual (?:[eé] )?)?[oa] )?(?:tempo|clima|previs[aã]o do tempo|temperatura) em ([^?\n]{1,80})\??"
        ):
            external()
            if PRIVATE.search(m[1]) or not re.fullmatch(r"[\w .,\'-]{1,80}", m[1]):
                return "Informe apenas a cidade, por exemplo tempo em São Paulo."
            return internet.weather(m[1])
        definition = match(r"o que [eé] (?:[oa] )?([\w+#-]{2,64})[?.!]*")
        if m := definition or match(
            r"(?:pesquise na internet|busque na internet|pesquise|pesquisar|busque|buscar na internet|pre[cç]o de|quanto custa)[: ]+(.+)"
        ):
            external()
            if PRIVATE.search(m[1]) or re.search(
                r"\b" + re.escape(self.cfg.user) + r"\b", m[1], re.I
            ):
                raise HandError("Essa busca parece pessoal. Use apenas termos públicos.")
            if definition and self.bot.memory.list(1, query=m[1]):
                return "Esse termo aparece na sua memória local. Para consultar seus registros, use “o que você sabe sobre” e o termo."
            query = m[1]
            if text.lower().startswith(("preço", "preco", "quanto custa")):
                query += " preço em reais"
            try:
                return internet.search(query, self.cfg.search_key)
            except (HandError, ValueError, AttributeError, KeyError, TypeError):
                return "Não encontrei resultado confiável. Envie o endereço HTTPS de uma página específica para eu ler."
        return None

    def address(self, value):
        url = self.jobs.address(value) if value.lower() in {"medynx", "ossisten"} else value
        internet.validate(url)
        return url
