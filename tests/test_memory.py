from huli.memory import Memory


def test_reopen_correct_delete(memory):
    first = memory.add("fato", "estudo Python")
    second = memory.add("preferência", "café sem açúcar")
    other = Memory(memory.path)
    assert "café" in other.context("cafe")
    assert "Python" not in other.context("café")
    assert other.list(before=second)[0]["id"] == first
    assert other.correct(first, "estudo SQL")
    assert memory.list()[1]["text"] == "estudo SQL"
    assert memory.delete(second) and not memory.delete(second)
    assert memory.delete() == 1
    assert not other.list()


def test_conversations_and_parameterization(memory):
    memory.add("conversa", "Usuário: falamos do portão\nHULI: sim, o azul")
    memory.add("fato", "'); DROP TABLE memory; --")
    # Conversa não vai mais misturada no contexto; vai como histórico.
    assert "portão" not in memory.context("continue")
    assert memory.history() == [
        {"role": "user", "content": "falamos do portão"},
        {"role": "assistant", "content": "sim, o azul"},
    ]
    assert len(memory.list()) == 2


def test_old_facts_are_not_displaced_by_history(memory):
    memory.add("fato", "A oficina fica no bairro das flores")
    with memory.connect() as db:
        db.executemany(
            "INSERT INTO memory(kind, text, created) VALUES ('conversa', ?, 'hoje')",
            [(str(i),) for i in range(300)],
        )
    assert "oficina" in memory.context("Onde fica a oficina?")
