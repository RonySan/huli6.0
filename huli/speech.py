"""Entrada por segmentos de fala e seleção de vozes autorizadas no servidor."""

import hashlib
import importlib.util
import io
import json
import threading
import wave
from dataclasses import replace
from pathlib import Path

from .voice import LocalVoice, VoiceError


class Listener:
    def __init__(self, cfg, voice):
        self.cfg = cfg
        self.voice = voice
        self.model = None
        self.lock = threading.Lock()
        self.use_whisper = bool(
            cfg.speech_dir
            and importlib.util.find_spec("faster_whisper")
            and (Path(cfg.speech_dir) / "model.bin").is_file()
        )

    @property
    def ready(self):
        return self.use_whisper or self.voice.can_listen

    def transcribe(self, data, *, interrupt=False):
        try:
            with wave.open(io.BytesIO(data), "rb") as stream:
                if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (
                    1,
                    2,
                    16000,
                ):
                    raise ValueError
                samples = stream.readframes(480001)
                if not 3200 <= len(samples) <= 960000 or len(samples) % 2:
                    raise ValueError
        except (EOFError, ValueError, wave.Error):
            raise VoiceError("Use WAV mono PCM de 16 bits, 16 kHz e até 30 segundos.") from None
        if not self.use_whisper:
            return self.voice.listen(data)
        if not self.lock.acquire(blocking=False):
            raise VoiceError("Já estou transcrevendo uma fala.")
        try:
            import numpy as np
            from faster_whisper import WhisperModel

            audio = np.frombuffer(samples, dtype="<i2").astype("float32") / 32768
            if np.max(np.abs(audio)) < 0.01:
                return ""
            if self.model is None:
                self.model = WhisperModel(
                    self.cfg.speech_dir,
                    device="cpu",
                    compute_type="int8",
                    local_files_only=True,
                    cpu_threads=3,
                )
            name = self.cfg.name.title()
            prompt = (
                f"{name}. Que horas são? Minhas tarefas, lembretes, saldo, gastos, pausar."
                " Calcule, por cento de, mais, vezes, menos."
            )
            if interrupt:
                prompt = f"{name}, pare de falar. {name}, silêncio. {name}, pausar."
            segments, _ = self.model.transcribe(
                audio,
                language="pt",
                beam_size=3,
                temperature=0,
                # Exemplos de pronúncia e pontuação ajudam em trechos muito curtos.
                # A transcrição ainda precisa conter o nome para acordar o cliente.
                initial_prompt=prompt,
                condition_on_previous_text=False,
                without_timestamps=True,
            )
            return " ".join(s.text.strip() for s in segments if s.no_speech_prob < 0.75).strip()[
                :2000
            ]
        except (OSError, ImportError, RuntimeError, ValueError):
            raise VoiceError(
                "Falha na escuta local. Confira o modelo e requirements-escuta.txt."
            ) from None
        finally:
            self.lock.release()


def profiles(cfg):
    if not cfg.profiles:
        return {}
    try:
        source = Path(cfg.profiles)
        settings = json.loads(source.read_text(encoding="utf-8-sig"))
        if not isinstance(settings, dict):
            return {}
    except (ValueError, OSError):
        return {}
    available = {}
    for name, record in settings.items():
        if (
            not name.strip()
            or len(name) > 40
            or not isinstance(record, dict)
            or record.get("consent") is not True
        ):
            continue
        try:
            path = (source.parent / record["wav"]).resolve()
            if path.suffix.lower() != ".wav" or path.stat().st_size > 10_000_000:
                continue
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != record["sha256"]:
                    continue
            adapter = LocalVoice(replace(cfg, voice_sample=str(path), consent=True))
            if adapter.can_speak:
                available[name] = adapter
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return available
