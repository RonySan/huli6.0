from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal

import pytest

from huli.assistant import Assistant
from huli.brain import engines
from huli.brain.budget import LimitReached
from huli.brain.router import eligible
from huli.brain.transport import TransportError


@pytest.fixture
def enabled(cfg):
    return replace(
        cfg,
        cloud_enabled=True,
        cloud_key="somente-teste",
        engine="ollama",
        monthly=Decimal(1),
        input_rate=Decimal(1),
        output_rate=Decimal(2),
    )


def test_private_traffic(enabled, monkeypatch):
    captured = []

    def local(url, body, *args):
        assert url.startswith("http://127.0.0.1:")
        captured.append(body)
        return {"message": {"content": "resposta"}}

    monkeypatch.setattr(engines, "post", local)
    bot = Assistant(enabled)
    bot.ask("Guarde: gosto de café")
    bot.ask("Fale sobre café")
    assert "gosto de café" in captured[-1]["messages"][0]["content"]
    assert bot.ask("privado: openai: resolva", "work")["source"] == "ollama"
    assert bot.ask("openai: minha família", "work")["source"] == "ollama"
    assert bot.ask("openai: resolva", "private")["source"] == "ollama"
    assert bot.ask("openai: resolva", "local")["source"] == "ollama"
    assert len(bot.memory.list()) == 3
    assert not eligible("bom dia", enabled, "work")
    assert eligible("Refatore código " + "x" * 1800, enabled, "work")
    assert not eligible("privado " + "x" * 7000, enabled, "work")


def test_ollama_receives_real_history(enabled, monkeypatch):
    captured = []

    def local(url, body, *args):
        captured.append(body)
        return {"message": {"content": "resposta"}}

    monkeypatch.setattr(engines, "post", local)
    bot = Assistant(enabled)
    bot.ask("meu cachorro se chama Rex")
    bot.ask("e qual é o nome dele?")
    messages = captured[-1]["messages"]
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[1]["content"] == "meu cachorro se chama Rex"
    assert messages[2]["content"] == "resposta"
    assert messages[3]["content"] == "e qual é o nome dele?"
    # Conversa privada não é gravada, então não entra no histórico seguinte.
    bot.ask("privado: segredo qualquer")
    bot.ask("continue")
    assert "segredo qualquer" not in str(captured[-1]["messages"])


def test_confirm_once_and_cost(enabled, monkeypatch):
    sent = []

    def fake(url, body, timeout, key):
        sent.append(body)
        return {
            "output": [{"content": [{"type": "output_text", "text": "Certo"}]}],
            "usage": {"input_tokens": 20, "output_tokens": 8},
        }

    monkeypatch.setattr(engines, "post", fake)
    bot = Assistant(enabled)
    bot.ask("guarde: conteúdo restrito")
    task = bot.ask("OpenAI: ordene a lista", "work")["proposal"]
    assert not sent
    assert bot.confirm(task["ticket"], "public_work_confirmed")["text"] == "Certo"
    assert sent[0]["input"] == "ordene a lista" and sent[0]["store"] is False
    assert "restrito" not in str(sent) and enabled.user not in str(sent)
    assert bot.brain.budget.summary()["measured_usd"] == 0.000036
    with pytest.raises(ValueError):
        bot.confirm(task["ticket"], "public_work_confirmed")
    assert len(sent) == 1


def test_cancel_timeout_and_failure(enabled, monkeypatch):
    bot = Assistant(enabled)

    def task():
        return bot.ask("openai: texto de exemplo", "work")["proposal"]["ticket"]

    bot.confirm(task(), "cancel")
    assert bot.brain.budget.summary()["requests"] == 0
    ticket = task()
    bot.brain.pending[ticket] = (0, "expirou")
    with pytest.raises(ValueError):
        bot.confirm(ticket, "public_work_confirmed")

    def fail(*args):
        raise TransportError(404)

    monkeypatch.setattr(engines, "post", fail)
    assert "ollama pull" in bot.ask("oi")["text"]
    assert "reserva" in bot.confirm(task(), "public_work_confirmed")["text"]
    assert bot.brain.budget.summary()["reserved_usd"] > 0


def test_concurrent_monthly_limit(enabled):
    bot = Assistant(replace(enabled, monthly=Decimal("0.005")))
    budget = bot.brain.budget

    def reserve(_):
        try:
            budget.reserve("abc")
            return True
        except LimitReached:
            return False

    with ThreadPoolExecutor(max_workers=5) as pool:
        assert sum(pool.map(reserve, range(5))) == 1
    assert budget.summary()["reserved_usd"] <= 0.005


def test_missing_ollama_and_remote(enabled, monkeypatch):
    bot = Assistant(enabled)

    def offline(*args):
        raise TransportError()

    monkeypatch.setattr(engines, "post", offline)
    assert "ollama serve" in bot.ask("Bom dia")["text"]
    assert bot.ask("Que horas são?")["source"] == "relógio"
    monkeypatch.setattr(engines, "post", lambda *args: {"remote_host": "remoto"})
    assert "execução local" in bot.ask("Converse")["text"]


def test_scope_and_model_selection(enabled):
    request = "analise a arquitetura " + "x" * 750
    assert not eligible(request, enabled, "work")
    assert eligible(request, replace(enabled, engine="openai"), "work")
    assert not eligible("openai: tarefa", replace(enabled, engine="rules"), "work")
    assert not eligible("openai: tarefa", replace(enabled, cloud_enabled=False), "work")
    assert not eligible(f"openai: dados de {enabled.user}.", enabled, "work")
    assert not eligible("openai: teste@exemplo.org", enabled, "work")


def test_month_rollover(enabled, monkeypatch):
    budget = Assistant(enabled).brain.budget
    monkeypatch.setattr(budget, "month", lambda: "2026-12")
    budget.reserve("abc")
    assert budget.summary()["requests"] == 1
    monkeypatch.setattr(budget, "month", lambda: "2027-01")
    assert budget.summary()["requests"] == 0


def test_insufficient_budget_never_sends(enabled, monkeypatch):
    def forbidden(*args):
        pytest.fail("O orçamento deveria ter barrado a chamada HTTP.")

    monkeypatch.setattr(engines, "post", forbidden)
    bot = Assistant(replace(enabled, monthly=Decimal("0.000001")))
    ticket = bot.ask("openai: tarefa pública", "work")["proposal"]["ticket"]
    assert "saldo mensal" in bot.confirm(ticket, "public_work_confirmed")["text"]
    assert bot.brain.budget.summary()["requests"] == 0
