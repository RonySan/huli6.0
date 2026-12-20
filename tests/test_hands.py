"""Mãos fase 1: ler é livre; escrever e comandar só com aprovação."""

import os
from dataclasses import replace

import pytest

from huli.assistant import Assistant
from huli.brain import engines
from huli.hands import HandError, Hands, parse


@pytest.fixture
def hands(tmp_path):
    return Hands(tmp_path / "area")


def approve(hands, tool, args):
    proposal = hands.propose(tool, args)
    result, _, _ = hands.decide(proposal["ticket"], True)
    return result


def test_read_is_free_and_write_needs_approval(hands):
    assert "vazia" in hands.run_read("list_files", {})
    proposal = hands.propose("write_file", {"path": "notas.txt", "content": "olá"})
    assert "notas.txt" in proposal["preview"] and "olá" in proposal["preview"]
    # Antes da aprovação, nada existe.
    assert not (hands.root / "notas.txt").exists()
    result, _, _ = hands.decide(proposal["ticket"], True)
    assert "escrito" in result
    assert "olá" in hands.run_read("read_file", {"path": "notas.txt"})
    assert "notas.txt" in hands.run_read("list_files", {})
    assert "notas.txt:1" in hands.run_read("search_text", {"query": "olá"})


def test_refusal_never_executes_and_ticket_is_single_use(hands):
    proposal = hands.propose("write_file", {"path": "x.txt", "content": "x"})
    result, _, _ = hands.decide(proposal["ticket"], False)
    assert "não fiz nada" in result
    assert not (hands.root / "x.txt").exists()
    with pytest.raises(ValueError):
        hands.decide(proposal["ticket"], True)


def test_confinement_traversal_absolute_and_symlink(hands, tmp_path):
    outside = tmp_path / "fora.txt"
    outside.write_text("segredo de fora", encoding="utf-8")
    for bad in ("../fora.txt", "pasta/../../fora.txt", str(outside), "C:\\Windows\\win.ini"):
        with pytest.raises(HandError):
            hands.run_read("read_file", {"path": bad})
        with pytest.raises(HandError):
            hands.propose("write_file", {"path": bad, "content": "x"})
    hands.root.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(tmp_path, hands.root / "atalho")
    except (OSError, NotImplementedError):
        pytest.skip("symlink indisponível neste sistema")
    with pytest.raises(HandError):
        hands.run_read("read_file", {"path": "atalho/fora.txt"})


def test_secret_files_are_blocked_even_inside(hands):
    hands.root.mkdir(parents=True, exist_ok=True)
    (hands.root / ".env").write_text("TOKEN=nao-mostrar", encoding="utf-8")
    (hands.root / "chave.pem").write_text("nao-mostrar", encoding="utf-8")
    for name in (".env", ".env.local", "chave.pem", "id_rsa", "banco.sqlite3"):
        with pytest.raises(HandError):
            hands.run_read("read_file", {"path": name})
    listing = hands.run_read("list_files", {})
    assert ".env" not in listing and "chave.pem" not in listing
    assert "Nada encontrado" in hands.run_read("search_text", {"query": "nao-mostrar"})


def test_edit_folder_and_trash(hands):
    approve(hands, "make_folder", {"path": "projeto"})
    approve(hands, "write_file", {"path": "projeto/a.txt", "content": "um dois um"})
    with pytest.raises(HandError):  # trecho repetido exige mais contexto
        approve(hands, "edit_file", {"path": "projeto/a.txt", "old": "um", "new": "três"})
    approve(hands, "edit_file", {"path": "projeto/a.txt", "old": "dois", "new": "2"})
    assert "um 2 um" in hands.run_read("read_file", {"path": "projeto/a.txt"})
    result = approve(hands, "trash_file", {"path": "projeto/a.txt"})
    assert "lixeira interna" in result
    assert not (hands.root / "projeto" / "a.txt").exists()
    assert list((hands.root / ".lixeira").glob("*-a.txt"))  # nada apagado de vez


def test_command_allowlist(hands):
    assert "Python" in approve(hands, "run_command", {"command": "python --version"})
    for bad in (
        "rm -rf .",
        "pip install requests",
        "curl https://exemplo.org",
        "python -c 'print(1)'",
        "python --version; echo oi",
        "git push",
        "git -c core.sshCommand=x status",
        "pytest --collect-only -p no:cacheprovider",
        "shutdown /s",
    ):
        with pytest.raises(HandError):
            hands.propose("run_command", {"command": bad})


def test_command_runs_pytest_inside_workspace(hands):
    approve(
        hands,
        "write_file",
        {"path": "test_exemplo.py", "content": "def test_soma():\n    assert 1 + 1 == 2\n"},
    )
    result = approve(hands, "run_command", {"command": "python -m pytest -q"})
    assert "Código de saída: 0" in result and "1 passed" in result


def test_command_timeout_and_output_limit(tmp_path):
    hands = Hands(tmp_path / "area", timeout=1)
    approve(
        hands,
        "write_file",
        {
            "path": "test_lento.py",
            "content": "import time\n\ndef test_lento():\n    time.sleep(10)\n",
        },
    )
    result = approve(hands, "run_command", {"command": "python -m pytest -q"})
    assert "limite de 1 segundos" in result

    approve(
        hands,
        "write_file",
        {
            "path": "test_barulhento.py",
            "content": "def test_barulho():\n    print('x' * 50000)\n    assert False\n",
        },
    )
    hands2 = Hands(tmp_path / "area")
    proposal = hands2.propose("run_command", {"command": "python -m pytest -q test_barulhento.py"})
    output, _, _ = hands2.decide(proposal["ticket"], True)
    assert "saída cortada" in output and len(output) < 9_000


def test_portuguese_commands_parse():
    assert parse("liste os arquivos") == ("list_files", {"path": ""})
    assert parse("leia o arquivo notas.txt") == ("read_file", {"path": "notas.txt"})
    assert parse("crie o arquivo teste.txt com olá mundo") == (
        "write_file",
        {"path": "teste.txt", "content": "olá mundo"},
    )
    assert parse("rode os testes")[0] == "run_command"
    assert parse("apague o arquivo velho.txt") == ("trash_file", {"path": "velho.txt"})
    assert parse("apagar nota 2") is None  # comando das notas, não das mãos
    assert parse("procure um restaurante perto") is None  # conversa normal


def test_assistant_portuguese_flow_and_privacy(cfg):
    bot = Assistant(cfg)
    created = bot.ask("crie o arquivo recado.txt com comprar pilhas")
    assert created["source"] == "aprovação" and "hand_proposal" in created
    assert not (cfg.workspace / "recado.txt").exists()
    done = bot.decide_hand(created["hand_proposal"]["ticket"], True)
    assert "escrito" in done["text"]
    read = bot.ask("leia o arquivo recado.txt")
    assert "comprar pilhas" in read["text"]
    # Conteúdo de arquivo não entra no histórico nem na memória.
    assert all("comprar pilhas" not in row["text"] for row in bot.memory.list())


def test_model_tool_calling_read_write_and_refusal(cfg, monkeypatch):
    bot = Assistant(replace(cfg, engine="ollama"))
    (cfg.workspace).mkdir(parents=True, exist_ok=True)
    (cfg.workspace / "dados.txt").write_text("o código é 42", encoding="utf-8")
    calls = []

    def fake(url, body, *args):
        calls.append(body)
        messages = body.get("messages", [])
        tools = [m for m in messages if m.get("role") == "tool"]
        if url.endswith("show"):
            return {}
        if not tools:
            return {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {"function": {"name": "read_file", "arguments": {"path": "dados.txt"}}}
                    ],
                }
            }
        if len(tools) == 1:
            assert "código é 42" in tools[0]["content"]  # leitura voltou ao modelo
            return {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "write_file",
                                "arguments": {"path": "resumo.txt", "content": "resumo: 42"},
                            }
                        }
                    ],
                }
            }
        return {"message": {"content": "Pronto, conforme aprovado."}}

    monkeypatch.setattr(engines, "post", fake)
    result = bot.ask("leia os dados e grave um resumo")
    assert result["source"] == "aprovação"
    assert "resumo.txt" in result["hand_proposal"]["preview"]
    assert not (cfg.workspace / "resumo.txt").exists()  # ainda não executou
    # Recusa: não escreve, e o modelo é avisado para concluir.
    refused = bot.decide_hand(result["hand_proposal"]["ticket"], False)
    assert not (cfg.workspace / "resumo.txt").exists()
    assert "não fiz nada" in refused["text"]


def test_model_write_approved_continues_conversation(cfg, monkeypatch):
    bot = Assistant(replace(cfg, engine="ollama"))
    state = {"step": 0}

    def fake(url, body, *args):
        if url.endswith("show"):
            return {}
        state["step"] += 1
        if state["step"] == 1:
            assert body["tools"]  # ferramentas oferecidas ao modelo local
            return {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "write_file",
                                "arguments": {"path": "oi.txt", "content": "oi"},
                            }
                        }
                    ],
                }
            }
        tool_messages = [m for m in body["messages"] if m.get("role") == "tool"]
        assert "escrito" in tool_messages[-1]["content"]
        return {"message": {"content": "Arquivo criado com a sua aprovação."}}

    monkeypatch.setattr(engines, "post", fake)
    result = bot.ask("crie um arquivo de saudação")
    done = bot.decide_hand(result["hand_proposal"]["ticket"], True)
    assert (cfg.workspace / "oi.txt").read_text(encoding="utf-8") == "oi"
    assert "Arquivo criado" in done["text"]


def test_api_hands_decision_and_pending(cfg, request_api):
    created = request_api(
        "POST", "/api/chat", json={"text": "crie o arquivo api.txt com via api"}
    ).json()
    assert created["hand_proposal"]["tool"] == "write_file"
    pending = request_api("GET", "/api/hands/pending").json()
    assert len(pending) == 1 and "api.txt" in pending[0]["preview"]
    refused = request_api(
        "POST",
        "/api/hands/decision",
        json={"ticket": created["hand_proposal"]["ticket"], "action": "refuse"},
    )
    assert refused.status_code == 200 and "não fiz nada" in refused.json()["text"]
    assert not (cfg.workspace / "api.txt").exists()
    # Sem token, nem listar pendentes.
    assert request_api("GET", "/api/hands/pending", auth=False).status_code == 401
