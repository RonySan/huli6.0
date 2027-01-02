"""As consultas pessoais precisam funcionar até quando o modelo estiver ocupado."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from huli.assistant import Assistant
from huli.brain import engines
from huli.skills.router import dispatch


@pytest.fixture
def local(cfg, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Uma consulta de registro foi enviada ao modelo.")

    monkeypatch.setattr(engines, "post", unexpected)
    return Assistant(replace(cfg, engine="ollama"))


@pytest.mark.parametrize(
    "question",
    [
        "Quanto foi a despesa de teste?",
        "Huli, qual foi o valor da despesa de teste?",
        "Você lembra da despesa de teste?",
        "Quanto foi a despesa teste?",
        "Quanto gastei com teste hoje?",
        "Qual foi a despesa que fiz no teste?",
        "A despesa de teste foi de R$ 150,00?",
        "Me diga o valor do lançamento 1.",
    ],
)
def test_real_amount_over_wrong_history(local, question):
    local.ask("Gastei 1 real em teste.")
    local.ask("Despesa: 200,00 mercado")
    local.ask("Recebi 50 por teste")
    local.memory.exchange("Qual a despesa de teste?", "HULI", "R$ 150,00")
    result = local.ask(question)
    assert result["source"] == "finanças"
    assert "R$ 1,00" in result["text"] and "#1" in result["text"]
    assert result["text"].count("R$") == 1
    assert len(local.memory.history()) == 2


@pytest.mark.parametrize(
    "question",
    [
        "O que você lembra do teste?",
        "Você se lembra do nosso teste?",
        "Huli, lembra do teste que fizemos?",
        "O que te pedi para guardar sobre o teste?",
    ],
)
def test_recall_fact_without_generation(local, question):
    local.ask("Guarde: a palavra do teste é girassol.", topic="Obra")
    for _ in range(10):
        local.memory.exchange("Teste", "HULI", "Um palpite", topic="Obra")
    result = local.ask(question, topic="Obra")
    assert result["source"] == "memória" and "girassol" in result["text"]
    assert "palpite" not in result["text"]
    local.ask("apagar memória 1")
    assert "girassol" not in local.ask(question, topic="Obra")["text"]
    assert "palpite" not in local.ask(question, topic="Outro")["text"]


def test_missing_or_cancelled_never_guessed(local):
    assert "Não encontrei" in local.ask("qual a despesa de teste?")["text"]
    local.ask("Despesa: 1,00 teste")
    assert "outro tipo" in local.ask("Apagar entrada 1")["text"]
    assert "número" in local.ask("Remova a despesa de teste")["text"]
    assert "número" in local.ask("Apague o lançamento de teste")["text"]
    assert "número" in local.ask("Apagar lançamento 1?")["text"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(local.ask, ["Apagar lançamento 1", "Estornar lançamento 1"]))
    assert sum("saiu dos totais" in r["text"] for r in replies) == 1
    assert "Não encontrei" in local.ask("quanto foi a despesa de teste?")["text"]
    assert "estornado" in local.ask("Qual o valor do lançamento 1?")["text"]
    assert "Saldo R$ 0,00" in local.ask("balanço do mês")["text"]


def test_question_cannot_create_expense_or_budget(local):
    local.ask("Gastei 50 em mercado?")
    local.ask("Recebi 500 por serviço, certo?")
    local.ask("Orçamento do mês 1000?")
    with local.memory.connect() as db:
        assert db.execute("SELECT count(*) FROM ledger").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM limits_monthly").fetchone()[0] == 0


def test_daily_and_monthly_scope(memory):
    now = datetime(2027, 1, 1, 0, 30, tzinfo=ZoneInfo("America/Sao_Paulo"))
    dispatch("Despesa: 1,00 teste", memory, now - timedelta(hours=1))
    dispatch("Recebi 900 por serviço", memory, now)
    dispatch("Gastei R$ 123,45 em mercado", memory, now)
    dispatch("Orçamento do mês: 300,00", memory, now)

    def ask(question):
        return dispatch(question, memory, now)[1]

    assert "Saldo R$ 776,55" in ask("Qual é o meu saldo?")
    assert "Despesas R$ 123,45" in ask("Quanto eu já gastei nesse mês?")
    assert "Despesas R$ 1,00" in ask("Quanto eu gastei ontem?")
    assert "Despesas R$ 1,00" in ask("Me diga meus gastos do mês passado")
    assert "R$ 123,45" in ask("Quanto gastei hoje no mercado?")
    assert "R$ 176,55" in ask("E o que sobrou do orçamento?")
    assert "R$ 1,00" in ask("Quanto foi a despesa de teste?")
    assert "Não encontrei" in ask("Quanto foi a despesa de teste este mês?")
    assert "R$" not in ask("Quanto gastei no ano passado?")
    assert "R$" not in ask("Qual o meu saldo no banco?")


def test_repeated_description_counts_all_active_rows(local):
    for i in range(18):
        local.ask("Gastei 0,10 em Café da tarde")
    local.ask("Apague a despesa 1")
    local.ask("Gastei 35 em cafeteria")
    result = local.ask("Quanto gastei em cafe?")["text"]
    assert "17 lançamentos" in result and "Total R$ 1,70" in result
    assert "cafeteria" not in result
    assert "R$ 36,70" in local.ask("Quanto eu já gastei?")["text"]


def test_mixed_turn_uses_read_only_query(local):
    local.ask("Despesa: 1,00 teste")
    reply = local.ask("Grave que meu pai se chama Tom. Quanto foi a despesa de teste?")
    assert "Tom" in reply["text"] and "R$ 1,00" in reply["text"]
    local.ask("Grave que minha mãe se chama Lia. Apagar lançamento 1.")
    assert "R$ 1,00" in local.ask("Quanto foi a despesa de teste?")["text"]


def test_voice_punctuation_and_counts(local):
    for i in range(32):
        local.ask(f"Tarefa: item {i}")
    local.ask("concluir tarefa 2")
    assert "31 tarefas" in local.ask("Quantas tarefas eu tenho?")["text"]
    assert local.ask("Huli, que horas são ?")["source"] == "relógio"
    assert local.ask("Huli, minhas tarefas!")["source"] == "tarefas"
    assert local.ask("Quais são as minhas tarefas pendentes?")["source"] == "tarefas"


def test_read_and_reverse_via_http(request_api):
    def ask(text, preview=None):
        result = request_api("POST", "/api/chat", json={"text": text}).json()
        if preview:
            proposed = result["hand_proposal"]
            assert preview in proposed["preview"]
            return request_api(
                "POST",
                "/api/hands/decision",
                json={"ticket": proposed["ticket"], "action": "approve"},
            ).json()
        return result

    assert "registrada" in ask("Despesa: R$ 1,00 teste", "R$ 1,00")["text"]
    assert "R$ 1,00" in ask("Qual o valor da despesa de teste?")["text"]
    assert "estornado" in ask("Apagar o lançamento 1.", "Estornar lançamento 1")["text"]
    assert "Saldo R$ 0,00" in ask("balanço do mês")["text"]
