"""Webhook opcional. Mensagens da Meta são dados para leitura, nunca comandos."""

import hashlib
import hmac
import json
import secrets

from fastapi import HTTPException, Request
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool


def store(db, phone, obj):
    if not isinstance(obj, dict) or obj.get("object") != "whatsapp_business_account":
        raise ValueError
    rows = []
    for entry in obj.get("entry", []):
        for change in entry.get("changes", []):
            value = change["value"]
            if value.get("metadata", {}).get("phone_number_id") != phone:
                continue
            for msg in value.get("messages", []):
                if msg.get("type") == "text":
                    rows.append((msg["id"], msg["from"], msg["text"]["body"][:4096]))
    with db.connect() as conn:
        conn.executemany("INSERT OR IGNORE INTO inbox(remote_id,sender,body) VALUES(?,?,?)", rows)
        conn.execute(
            "DELETE FROM inbox WHERE id NOT IN (SELECT id FROM inbox ORDER BY id DESC LIMIT 100)"
        )


def register(app, cfg, db):
    if not (cfg.internet and cfg.wa_phone.isdigit() and cfg.wa_verify and cfg.wa_secret):
        return

    @app.get("/webhooks/whatsapp")
    def verify(request: Request):
        params = request.query_params
        if params.get("hub.mode") != "subscribe" or not secrets.compare_digest(
            params.get("hub.verify_token", "").encode(), cfg.wa_verify.encode()
        ):
            raise HTTPException(403)
        return PlainTextResponse(params.get("hub.challenge", ""))

    @app.post("/webhooks/whatsapp")
    async def receive(request: Request):
        data = bytearray()
        async for part in request.stream():
            if len(data) + len(part) > 512000:
                raise HTTPException(413)
            data.extend(part)
        expected = "sha256=" + hmac.new(cfg.wa_secret.encode(), data, hashlib.sha256).hexdigest()
        signature = request.headers.get("x-hub-signature-256", "")
        if not secrets.compare_digest(expected.encode(), signature.encode()):
            raise HTTPException(403)
        try:
            await run_in_threadpool(store, db, cfg.wa_phone, json.loads(data))
        except (KeyError, AttributeError, TypeError, ValueError, RecursionError):
            raise HTTPException(400) from None
        return {"ok": True}
