import asyncio
import secrets

import httpx
import pytest

from huli.api import create_app
from huli.config import Config
from huli.memory import Memory


@pytest.fixture
def cfg(tmp_path):
    return Config(token=secrets.token_urlsafe(32), db=tmp_path / "huli.db", workspace=tmp_path / "area", engine="rules")


@pytest.fixture
def memory(cfg):
    return Memory(cfg.db)


@pytest.fixture
def api(cfg):
    return create_app(cfg)


@pytest.fixture
def request_api(cfg, api):
    # Transporte ASGI em processo, sem porta nem rede externa.
    def call(method, path, auth=True, **kwargs):
        async def run():
            transport = httpx.ASGITransport(app=api)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                if auth:
                    client.headers["Authorization"] = "Bearer " + cfg.token
                return await client.request(method, path, **kwargs)

        return asyncio.run(run())

    return call
