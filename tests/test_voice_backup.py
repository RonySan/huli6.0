import io
import shutil
import wave
from dataclasses import replace
from pathlib import Path

import pytest

from backup import snapshot
from huli import voice
from huli.memory import Memory


def test_snapshots_and_retention(memory, tmp_path):
    directory = tmp_path / "copies"
    memory.add("preferência", "roxo")
    first = snapshot(memory.path, directory, keep=1)
    assert Memory(first).list()[0]["text"] == "roxo"
    memory.add_item("tarefa", "verificar")
    last = snapshot(memory.path, directory, keep=1)
    assert len(Memory(last).items("tarefa")) == 1
    assert not first.exists()


def test_unconfigured_recognition(cfg):
    with pytest.raises(voice.VoiceError):
        voice.LocalVoice(cfg).listen(b"teste")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg opcional")
def test_real_ffmpeg_temporary_files(cfg, tmp_path, monkeypatch):
    model = tmp_path / "model.bin"
    model.touch()
    local = voice.LocalVoice(replace(cfg, whisper_model=str(model), whisper_bin="ffmpeg"))
    audio = io.BytesIO()
    with wave.open(audio, "wb") as file:
        file.setparams((1, 2, 8000, 0, "NONE", ""))
        file.writeframes(bytes(16000))
    real_run = voice.run
    files = []

    def adapter(command, data=None):
        if "-otxt" not in command:
            return real_run(command, data)
        wav = Path(command[command.index("-f") + 1])
        with wave.open(str(wav)) as file:
            assert file.getframerate() == 16000
        files.append(wav)
        Path(command[-1] + ".txt").write_text("oi", encoding="utf-8")

    monkeypatch.setattr(voice, "run", adapter)
    assert local.listen(audio.getvalue()) == "oi"
    assert not files[0].exists()


def test_helena_updates_only_voice_and_keeps_backup(tmp_path):
    from dotenv import dotenv_values
    from instalar_helena import activate

    env = tmp_path / ".env"
    original = "HULI_ENGINE=rules\nHULI_VOICE_SAMPLE=antiga.wav\nHULI_PIPER_MODEL=outra.onnx\n"
    env.write_text(original, encoding="utf-8")
    model = Path("data/vozes/pt_BR-helena-medium.onnx")
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, 22050, 0, "NONE", ""))
        wav.writeframes(b"\x01\x00" * 12000)
    for _ in range(2):
        activate(env, model, stream.getvalue())
    cfg = dotenv_values(env)
    assert cfg["HULI_ENGINE"] == "rules"
    assert cfg["HULI_VOICE_SAMPLE"] == ""
    assert cfg["HULI_PIPER_MODEL"] == model.as_posix()
    backups = list(tmp_path.glob(".env.antes-helena-*"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == original


def test_helena_rejects_invalid_voice(tmp_path):
    from instalar_helena import activate, prepare_voice, MODEL

    env = tmp_path / ".env"
    env.write_text("HULI_ENGINE=rules", encoding="utf-8")
    model = tmp_path / MODEL
    model.write_bytes(b"incorreto")
    with pytest.raises(RuntimeError):
        prepare_voice(tmp_path)
    with pytest.raises(wave.Error):
        activate(env, model, b"audio ausente")
    assert env.read_text(encoding="utf-8") == "HULI_ENGINE=rules"
    assert not list(tmp_path.glob(".env.antes-helena-*"))
