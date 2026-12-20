from datetime import datetime, timedelta, timezone

import pytest

from huli.skills.router import dispatch

NOW = datetime(2026, 12, 20, 9, 10, tzinfo=timezone(timedelta(hours=-3)))


@pytest.mark.parametrize(
    "command,source,part",
    [
        ("Que horas são?", "relógio", "09:10"),
        ("que dia é hoje", "relógio", "domingo"),
        ("calcule (10,5 + 2) * 2", "calculadora", "25"),
        ("quanto é 5 / 2?", "calculadora", "2,5"),
        ("calcule 15% de 200", "calculadora", "Resultado: 30"),
        ("15% de 200", "calculadora", "Resultado: 30"),
        ("quanto é 15% de 200?", "calculadora", "Resultado: 30"),
        ("calcule 200 + 10% de 50", "calculadora", "Resultado: 205"),
        ("calcule 50%", "calculadora", "Resultado: 0,5"),
        ("calcule 3 / 0", "calculadora", "Confira"),
        ("calcule 2**900000", "calculadora", "Confira"),
        ("calcule __import__('os')", "calculadora", "Confira"),
        ("calcule -3 + 4", "calculadora", "Resultado: 1"),
        ("lembrete 25:98 ligar", "lembretes", "inválida"),
        ("me lembre hoje às 09:00 de ligar", "lembretes", "passou"),
        ("ajuda", "ajuda", "lembrete"),
    ],
)
def test_commands(memory, command, source, part):
    name, answer = dispatch(command, memory, NOW)
    assert name == source and part in answer


def test_routing_and_lists(memory):
    def ask(text):
        return dispatch(text, memory, NOW)[1]

    assert dispatch("Explique o que é Python", memory, NOW) is None
    assert "1" in ask("tarefa: trocar filtro")
    assert "2" in ask("Anote: revisão")
    assert "trocar filtro" in ask("tarefas")
    assert "revisão" in ask("notas")
    assert "Não encontrei" in ask("apagar nota 1")
    ask("concluir tarefa 1")
    ask("apagar nota 2")
    assert not memory.items("nota") and not memory.items("tarefa")
    ask("guarde que estudo Python")
    ask("prefiro: chá")
    assert "preferência" in ask("memórias")
    ask("corrigir memória 1: estudo SQL")
    assert "SQL" in ask("memórias")
    ask("apagar memória 1")
    assert "SQL" not in ask("memórias")
    ask("apagar todas as memórias")
    assert memory.list()
    ask("apagar todas as memórias CONFIRMO")
    assert not memory.list()


def test_reminders(memory):
    dispatch("me lembre amanhã às 08:05 de comprar café", memory, NOW)
    dispatch("lembrete 07:00 ligar", memory, NOW)
    assert "21/12/2026" in dispatch("lembretes", memory, NOW)[1]
    assert memory.items("lembrete", "2026-12-20T12:00:00+00:00") == []
    assert len(memory.items("lembrete", "2026-12-21T10:30:00+00:00")) == 1
    assert "encerrado" in dispatch("dispensar lembrete 2", memory, NOW)[1]
    assert memory.items("lembrete")[0]["text"] == "comprar café"
