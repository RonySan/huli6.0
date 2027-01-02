"""Regressões encontradas no uso pelo navegador e em comandos do dia a dia."""

import json
from dataclasses import replace
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

import pytest

import atualizar_windows
from huli import internet
from huli.assistant import Assistant
from huli.brain import engines, transport
from huli.skills.router import dispatch


def test_transcricao_de_contas(cfg):
    bot = Assistant(cfg)
    for text in (
        "Huli, calcule 15, por cento de 200.",
        "Calcule 15 por cento de 200",
        "Calcule 15. Por cento de 200.",
        "Calcule 5 vezes 6.",
        "Calcule 3x10",
    ):
        assert bot.ask(text) == {"source": "calculadora", "text": "Resultado: 30"}


def test_prazo_sem_horario_na_virada(memory):
    now = datetime(2026, 12, 31, 14, tzinfo=ZoneInfo("America/Sao_Paulo"))
    for n in range(15):
        memory.add_item("tarefa", f"Tarefa {n + 1}")
    for when, clock in [
        ("para amanhã", "23:59"),
        ("pra amanhã às 9h", "09:00"),
        ("amanhã 9h15", "09:15"),
        ("para 01/01/2027 às 16:30", "16:30"),
    ]:
        _, answer = dispatch("Prazo da tarefa 15 " + when, memory, now)
        assert f"01/01/2027 às {clock}" in answer
    assert "inválido" in dispatch("Prazo da tarefa 15 amanhã às 24:00", memory, now)[1]
    assert "futuro" in dispatch("Prazo da tarefa 15 hoje às 10h", memory, now)[1]


def test_busca_local_antes_da_web(cfg, monkeypatch):
    def unexpected(*args):
        pytest.fail("O termo saiu da busca local")

    monkeypatch.setattr(internet, "search", unexpected)
    bot = Assistant(cfg)
    cfg.workspace.mkdir(exist_ok=True)
    (cfg.workspace / "cores.txt").write_text("verde turquesa", encoding="utf-8")
    for text in (
        "busque verde nos arquivos",
        "buscar texto em arquivos: VERDE",
        "pesquise nos arquivos a palavra verde",
        "encontre por verde em meus arquivos",
        'procure "verde"',
    ):
        reply = bot.ask(text)
        assert reply["source"] == "mãos"
        assert "cores.txt" in reply["text"]
    for text in ("busque nos arquivos", "busque no arquivo cores.txt a palavra verde"):
        assert bot.ask(text)["source"] == "mãos"


def test_previa_completa_antes_da_aprovacao(cfg):
    hands = Assistant(cfg).hands
    cfg.workspace.mkdir(exist_ok=True)
    content = "azul\n" * 700 + "Última linha"
    args = {"path": "cores.txt", "content": content}
    assert content in hands.preview("write_file", args)
    target = cfg.workspace / args["path"]
    assert not target.exists()
    target.write_text(content, encoding="utf-8")
    new = content + " com mudanças"
    preview = hands.preview("edit_file", {"path": args["path"], "old": content, "new": new})
    assert new in preview and target.read_text(encoding="utf-8") == content


def test_sem_chave_fontes_e_privacidade(cfg, monkeypatch):
    calls = []

    def fetch(url):
        calls.append(url)
        if "duckduckgo" in url:
            return internet.Page(url, 202, "Desafio")
        assert "pt.wikipedia.org" in url
        row = {"title": "Linguagem de programação Python", "snippet": "Um <b>exemplo</b>."}
        return internet.Page(url, 200, json.dumps({"query": {"search": [row]}}))

    monkeypatch.setattr(internet, "fetch", fetch)
    bot = Assistant(cfg)
    bot.ask("Privado: pesquise Python")
    assert not calls
    answer = bot.ask("pesquise Python")["text"]
    assert "Wikipédia" in answer and "Um exemplo." in answer
    assert "https://pt.wikipedia.org/wiki/Linguagem_de_programa" in answer
    assert "google.com/search?" in internet.search("preço de arroz hoje")
    assert len(calls) == 3


def test_preco_a_vista_sem_confundir_parcela(monkeypatch):
    texts = iter(["10x de R$ 18,00 ou R$ 160,00 no Pix", "À vista R$ 140,00"])
    monkeypatch.setattr(internet, "fetch", lambda url: internet.Page(url, 200, next(texts)))
    answer = internet.compare("https://example.org", "https://example.com")
    assert "página 2" in answer and "R$ 20,00" in answer
    assert internet._cash_price("12 x de R$ 22,50") is None
    assert internet._cash_price("R$ 34,00 e R$ 56,00") is None


@pytest.mark.parametrize(
    "status, body, expected",
    [
        (200, '{"ok":true}', True),
        (200, '{"status":"ok","time":1}', True),
        (200, '{"status":"ok","ok":false}', False),
        (200, '{"status":"erro"}', False),
        (503, '{"ok":true}', False),
        (200, "<html>OK</html>", False),
    ],
)
def test_saude_com_contrato_json(monkeypatch, status, body, expected):
    monkeypatch.setattr(internet, "fetch", lambda url: internet.Page(url, status, body))
    _, content = internet.inspect_health("https://example.org/saude")
    assert bool(content) is expected


def test_central_agrupa_inconclusivos(api, request_api, monkeypatch):
    data = {"label": "MEDYNX", "url": "https://example.org", "expected": "", "minutes": 15}
    assert request_api("PUT", "/api/monitors", json=data).is_success
    results = iter([("HTTP 200 · conteúdo não verificável", ""), ("sem resposta verificável", "")])
    monkeypatch.setattr(internet, "inspect", lambda url: next(results))
    bot = api.state.assistant
    for _ in range(2):
        assert "inconclusivo" in bot.ask("status MEDYNX")["text"]
    row = request_api("GET", "/api/central").json()["systems"][0]
    assert row["samples"] == row["unknown"] == 2 and row["good"] == 0
    assert len(bot.due()) == 1
    data.update(expected="json:ok", url="https://example.org/saude")
    assert request_api("PUT", "/api/monitors", json=data).is_success
    monkeypatch.setattr(internet, "fetch", lambda url: internet.Page(url, 200, '{"ok":true}'))
    assert "saúde confirmada" in bot.ask("status MEDYNX")["text"]


@pytest.mark.parametrize("interrupted", [False, True])
def test_fluxo_so_persiste_resposta_final(cfg, api, request_api, monkeypatch, interrupted):
    bot = api.state.assistant
    bot.cfg = bot.brain.cfg = replace(cfg, engine="ollama")

    def fake(url, payload, timeout, *, on_delta=None):
        if url.endswith("/show"):
            return {}
        assert payload["stream"] and on_delta
        frames = [{"message": {"content": "Café "}}]
        if not interrupted:
            frames.append({"message": {"content": "à tarde!"}, "done": True})
        data = "\n".join(json.dumps(frame, ensure_ascii=False) for frame in frames)
        return transport._read_chat(BytesIO(data.encode()), on_delta)

    monkeypatch.setattr(engines, "post", fake)
    payload = {"text": "Qual bebida combina com o lanche?", "topic": "Passeio"}
    path = "/api/chat?stream=true"
    assert request_api("POST", path, json=payload, auth=False).status_code == 401
    response = request_api("POST", path, json=payload)
    assert response.headers["content-type"].startswith("application/x-ndjson")
    frames = [json.loads(line) for line in response.iter_lines()]
    assert frames[0] == {"delta": "Café "}
    answer = frames[-1]["result"]
    history = bot.memory.history(topic="Passeio")
    if interrupted:
        assert answer["source"] == "regras" and not history
        assert "Café" not in answer["text"]
    else:
        assert frames[1] == {"delta": "à tarde!"}
        assert len(history) == 2
        assert history[-1]["content"] == answer["text"] == "Café à tarde!"


def test_modo_leve_respeita_porta_e_modelo_original(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    settings = "HULI_OLLAMA_MODEL=qwen3:8b\nHULI_OLLAMA_PORT=12345\n"
    env.write_text(settings)
    calls = []

    def run(args, **kwargs):
        assert kwargs["env"]["OLLAMA_HOST"] == "127.0.0.1:12345"
        calls.append(args)
        return atualizar_windows.subprocess.CompletedProcess(args, int(args[1] == "show"))

    monkeypatch.setattr(atualizar_windows.shutil, "which", lambda name: "ollama")
    monkeypatch.setattr(atualizar_windows.subprocess, "run", run)
    atualizar_windows.model_download(tmp_path, "qwen3:4b-instruct")
    assert calls == [["ollama", cmd, "qwen3:4b-instruct"] for cmd in ("show", "pull")]
    assert env.read_text() == settings


def test_modelo_antigo_mantem_apenas_a_resposta(cfg, monkeypatch):
    bot = Assistant(replace(cfg, engine="ollama", model="qwen3:4b"))

    def post(url, payload, timeout):
        if url.endswith("/show"):
            return {"template": "<think>anterior</think>\n<|im_start|>assistant\n<think>"}
        assert payload["messages"][-1]["content"].endswith("/no_think")
        return {"message": {"content": "rascunho</think>\nResposta final."}}

    monkeypatch.setattr(engines, "post", post)
    reply = bot.ask("Como fazer uma pipa?", on_delta=lambda _: pytest.fail("Prévia indevida"))
    assert reply["text"] == "Resposta final."
    assert bot.memory.history()[0]["content"] == "Como fazer uma pipa?"
    assert bot.memory.history()[-1]["content"] == "Resposta final."
