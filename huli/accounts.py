"""Integrações opcionais. Somente o dono pode transformar uma prévia em escrita."""

import base64
import json
import re
import threading
import time
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.policy import SMTP
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from .brain.transport import NoRedirect
from .hands import HandError


def request(url, token=None, payload=None, form=None):
    headers = {"Accept": "application/json"}
    data = None
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode(form).encode()
    try:
        req = Request(url, data, headers)
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=10) as response:
            raw = response.read(2_000_001)
        if len(raw) <= 2_000_000:
            result = json.loads(raw)
            if isinstance(result, dict) and "error" not in result:
                return result
    except HTTPError as exc:
        exc.close()
        raise HandError(
            f"Serviço respondeu HTTP {exc.code}. Confira a autorização e os dados."
        ) from None
    except (OSError, HTTPException, ValueError, RecursionError):
        pass
    raise HandError("Sem confirmação do serviço. Confira a conta antes de repetir.")


class Accounts:
    def __init__(self, cfg):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.access = ""
        self.expires = 0

    def calendar_authorized(self):
        if not self.cfg.google_file:
            return False
        try:
            auth = json.loads(Path(self.cfg.google_file).read_text(encoding="utf-8"))
            return "agenda" in auth.get("services", ["agenda"])
        except (OSError, ValueError, AttributeError, TypeError):
            return False

    def google_token(self):
        with self.lock:
            if time.monotonic() < self.expires:
                return self.access
            try:
                auth = json.loads(Path(self.cfg.google_file).read_text(encoding="utf-8"))
                form = {key: auth[key] for key in ("client_id", "client_secret", "refresh_token")}
                result = request(
                    "https://oauth2.googleapis.com/token",
                    form={**form, "grant_type": "refresh_token"},
                )
                self.access = result["access_token"]
                self.expires = time.monotonic() + max(0, int(result["expires_in"]) - 90)
                return self.access
            except (OSError, KeyError, ValueError, TypeError):
                raise HandError(
                    "Conecte sua conta em conectar_google.py e ajuste HULI_GOOGLE_FILE."
                ) from None

    def google(self, path, payload=None):
        return request("https://www.googleapis.com/" + path, self.google_token(), payload)

    def calendar(self, day):
        start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        params = urlencode(
            {
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 30,
                "timeMin": start.isoformat(),
                "timeMax": (start + timedelta(days=1)).isoformat(),
                "timeZone": str(day.tzinfo),
            }
        )
        data = self.google("calendar/v3/calendars/primary/events?" + params)
        lines = []
        for event in data.get("items", []):
            when = event.get("start", {}).get("dateTime")
            hour = when[11:16] if when else "dia todo"
            lines.append(f"{hour} · {event.get('summary', 'Ocupado')[:200]}")
        return lines

    def create_event(self, start, title):
        if start <= datetime.now(start.tzinfo):
            raise HandError("O horário do compromisso passou.")
        result = self.google(
            "calendar/v3/calendars/primary/events",
            {
                "summary": title,
                "start": {"dateTime": start.isoformat()},
                "end": {"dateTime": (start + timedelta(hours=1)).isoformat()},
                "reminders": {
                    "useDefault": False,
                    "overrides": [{"method": "popup", "minutes": 1440}],
                },
            },
        )
        if not result.get("id"):
            raise HandError("Confira o compromisso no Google Agenda antes de repetir.")
        return "Compromisso criado na agenda principal do Google, com aviso 24 horas antes."

    def emails(self):
        path = "gmail/v1/users/me/messages"
        records = self.google(path + "?maxResults=5&labelIds=INBOX").get("messages", [])
        lines = []
        for record in records[:5]:
            item = self.google(
                path
                + "/"
                + record["id"]
                + "?format=metadata&metadataHeaders=Subject&metadataHeaders=From"
            )
            fields = {
                h["name"].lower(): h["value"] for h in item.get("payload", {}).get("headers", [])
            }
            lines.append(
                f"{fields.get('from', 'Remetente')} · {fields.get('subject', 'Sem assunto')}\n"
                + item.get("snippet", "")[:200]
            )
        return "\n\n".join(lines)

    def mail(self, to, subject, body, draft):
        message = EmailMessage(policy=SMTP)
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        raw = {"raw": base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")}
        path = "drafts" if draft else "messages/send"
        response = self.google("gmail/v1/users/me/" + path, {"message": raw} if draft else raw)
        if not response.get("id"):
            raise HandError("Confira a conta do Gmail antes de repetir.")
        return "Rascunho salvo no Gmail." if draft else "E-mail aceito pelo Gmail."

    def whatsapp(self, to, body):
        data = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        return self._send_whatsapp(data)

    def whatsapp_template(self):
        return self._send_whatsapp(
            {
                "messaging_product": "whatsapp",
                "to": self.cfg.wa_dest,
                "type": "template",
                "template": {"name": self.cfg.wa_template, "language": {"code": "pt_BR"}},
            }
        )

    def _send_whatsapp(self, data):
        cfg = self.cfg
        if (
            not cfg.wa_token
            or not cfg.wa_phone.isdigit()
            or not re.fullmatch(r"v\d+\.\d+", cfg.wa_version)
        ):
            raise HandError("Configure o número e as credenciais do WhatsApp Business no servidor.")
        url = f"https://graph.facebook.com/{cfg.wa_version}/{cfg.wa_phone}/messages"
        if not request(url, cfg.wa_token, data).get("messages"):
            raise HandError("Confira o WhatsApp Business antes de repetir.")
        return "Mensagem aceita pela API do WhatsApp Business. Entrega ainda não confirmada."
