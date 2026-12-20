import shutil
import sqlite3
from pathlib import Path
from dataclasses import replace

import pytest

import atualizar_windows
from huli import voice
from huli.config import load
from huli.memory import Memory


def test_upgrade_keeps_history_and_roles(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE memory(id INTEGER PRIMARY KEY,kind TEXT,text TEXT,created TEXT)")
        db.execute(
            "INSERT INTO memory VALUES(1,'conversa',?,'hoje')",
            ("Usuário: Como começo?\nHULI: Abra o painel.\nExemplo: digite ajuda",),
        )
    db.close()
    mem = Memory(path)
    mem.exchange("Pergunta\nHULI: rótulo citado", "Minha HULI", "Sim\nExemplo: Nova linha")
    assert [m["content"] for m in Memory(path).history()] == [
        "Como começo?",
        "Abra o painel.\nExemplo: digite ajuda",
        "Pergunta\nHULI: rótulo citado",
        "Sim\nExemplo: Nova linha",
    ]
    mem.correct(2, "Usuário: Correção\nHULI: texto novo")
    assert mem.history()[-1]["content"] == "texto novo"
    mem.delete()
    assert mem.history() == []


def test_service_workspace(monkeypatch, tmp_path, cfg):
    monkeypatch.setenv("HULI_TOKEN", cfg.token)
    monkeypatch.setenv("HULI_WORKSPACE", "data/area_de_trabalho")
    monkeypatch.setenv("HULI_DATA_DIR", str(tmp_path))
    assert load().workspace == tmp_path / "area_de_trabalho"
    monkeypatch.setenv("HULI_WORKSPACE", str(tmp_path / "outro"))
    assert load().workspace == tmp_path / "outro"


def test_windows_migration_and_repeat(tmp_path):
    source = Path(atualizar_windows.__file__).parent
    target = tmp_path / "huli"
    (target / "huli/web").mkdir(parents=True)
    (target / "huli/web/app.js.txt").write_text("legado")
    (target / ".env").write_text("anterior")
    (target / "personalidade.json").write_text("personalizado")
    (target / "data").mkdir()
    (target / "data/huli.sqlite3").write_bytes(b"antigo")
    for n in (1, 2):
        atualizar_windows.update(source, target, tmp_path / f"backup{n}")
        assert not (target / "huli/web/app.js.txt").exists()
        assert (target / "huli/web/app.js").read_bytes() == (
            source / "huli/web/app.js"
        ).read_bytes()
        assert (target / ".env").read_text() == "anterior"
        assert (target / "personalidade.json").read_text() == "personalizado"
        assert (target / "data/huli.sqlite3").read_bytes() == b"antigo"
    assert (tmp_path / "backup1/huli/web/app.js.txt").read_text() == "legado"


def test_update_rollback(monkeypatch, tmp_path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    src.mkdir()
    for f in ["antigo.py", "novo.py", "personalidade.json"]:
        (src / f).write_text("novo")
    shutil.copytree(src, dst)
    (dst / "novo.py").unlink()
    (dst / "antigo.py").write_text("antigo")
    (dst / "personalidade.json").unlink()
    real = atualizar_windows.replace_file

    def fail(source, target):
        if target.name == "personalidade.json":
            raise PermissionError
        real(source, target)

    monkeypatch.setattr(atualizar_windows, "replace_file", fail)
    with pytest.raises(PermissionError):
        atualizar_windows.update(src, dst, tmp_path / "backup")
    assert (dst / "antigo.py").read_text() == "antigo"
    assert not (dst / "novo.py").exists()


def test_neural_adapters_and_consent(cfg, tmp_path, monkeypatch):
    for f in ["voz.onnx", "voz.onnx.json", "model.pth", "config.json", "amostra.wav"]:
        (tmp_path / f).touch()
    monkeypatch.setattr(voice.shutil, "which", lambda binary: binary)
    commands = []

    def execute(argv, data=None):
        commands.append(argv)
        if "-i" in argv:
            assert Path(argv[argv.index("-i") + 1]).read_text(encoding="utf-8") == "Olá"
        else:
            assert data.decode() == "Olá"
        Path(argv[-1]).write_bytes(b"RIFFteste")

    monkeypatch.setattr(voice, "run", execute)
    local = voice.LocalVoice(
        replace(cfg, piper_bin="voz-bin", piper_model=str(tmp_path / "voz.onnx"))
    )
    assert local.speak("Olá") == b"RIFFteste" and commands[0][0] == "voz-bin"
    clone = replace(
        cfg,
        voice_sample=str(tmp_path / "amostra.wav"),
        xtts_model=str(tmp_path),
        xtts_python="python",
    )
    with pytest.raises(voice.VoiceError):
        voice.LocalVoice(clone).speak("Olá")
    assert len(commands) == 1
    assert voice.LocalVoice(replace(clone, consent=True)).speak("Olá") == b"RIFFteste"
    assert commands[1][2].endswith("xtts_local.py")
