"""Adaptador local para áudio bruto. O navegador também tem seu próprio adaptador."""

import importlib.util
import sys
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from typing import Protocol


class Voice(Protocol):
    @property
    def can_listen(self) -> bool: ...

    @property
    def can_speak(self) -> bool: ...

    def listen(self, audio: bytes) -> str: ...
    def speak(self, text: str) -> bytes: ...


class VoiceError(Exception):
    pass


def run(command, data=None):
    try:
        return subprocess.run(
            command,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=90,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        raise VoiceError(
            "Falha no áudio local. Confira os executáveis, o modelo e o formato."
        ) from None


class LocalVoice:
    """Um trabalho de áudio por vez. Os arquivos temporários somem ao sair do bloco."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.slot = BoundedSemaphore(1)

    @property
    def can_listen(self):
        return bool(
            self.cfg.whisper_model
            and Path(self.cfg.whisper_model).is_file()
            and shutil.which(self.cfg.whisper_bin)
            and shutil.which(self.cfg.ffmpeg_bin)
        )

    @property
    def can_speak(self):
        cfg = self.cfg
        if cfg.voice_sample:
            return bool(
                cfg.consent
                and Path(cfg.voice_sample).is_file()
                and shutil.which(cfg.xtts_python)
                and cfg.xtts_model
                and (Path(cfg.xtts_model) / "model.pth").is_file()
                and (Path(cfg.xtts_model) / "config.json").is_file()
            )
        if cfg.piper_model:
            available = (
                importlib.util.find_spec("piper")
                if cfg.piper_bin == "piper"
                else shutil.which(cfg.piper_bin)
            )
            return bool(
                available
                and Path(cfg.piper_model).is_file()
                and Path(cfg.piper_model + ".json").is_file()
            )
        return bool(shutil.which(cfg.espeak_bin))

    def _synthesize(self, text, wav):
        cfg = self.cfg
        if cfg.voice_sample:
            command = [
                cfg.xtts_python,
                "-I",
                str(Path(__file__).with_name("xtts_local.py")),
                cfg.xtts_model,
                cfg.voice_sample,
                str(wav),
            ]
            run(command, text.encode("utf-8"))
        elif cfg.piper_model:
            # Arquivo UTF-8 evita depender da página de código do Windows.
            source = wav.with_suffix(".txt")
            source.write_text(" ".join(text.split()), encoding="utf-8")
            command = (
                [sys.executable, "-m", "piper"] if cfg.piper_bin == "piper" else [cfg.piper_bin]
            )
            run([*command, "-m", cfg.piper_model, "-i", str(source), "-f", str(wav)])
        else:
            run(
                [cfg.espeak_bin, "-v", "pt-br", "-b", "1", "-s", "165", "-w", str(wav), "--stdin"],
                text.encode("utf-8"),
            )

    def listen(self, audio):
        if not self.can_listen:
            raise VoiceError(
                "Instale FFmpeg e whisper-cli e configure HULI_WHISPER_MODEL para receber áudio."
            )
        if not self.slot.acquire(blocking=False):
            raise VoiceError("Voz ocupada. Tente novamente em instantes.")
        try:
            with TemporaryDirectory(prefix="huli-") as folder:
                wav = Path(folder) / "voz.wav"
                out = Path(folder) / "fala"
                # A entrada é um fluxo, sem URLs, arquivos externos ou playlists.
                run(
                    [
                        self.cfg.ffmpeg_bin,
                        "-v",
                        "error",
                        "-protocol_whitelist",
                        "pipe",
                        "-format_whitelist",
                        "wav,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,ogg,mp3,flac",
                        "-i",
                        "pipe:0",
                        "-vn",
                        "-t",
                        "45",
                        "-ar",
                        "16000",
                        "-ac",
                        "1",
                        "-c:a",
                        "pcm_s16le",
                        str(wav),
                    ],
                    audio,
                )
                run(
                    [
                        self.cfg.whisper_bin,
                        "-m",
                        self.cfg.whisper_model,
                        "-l",
                        "pt",
                        "-t",
                        "4",
                        "-f",
                        str(wav),
                        "-otxt",
                        "-of",
                        str(out),
                    ]
                )
                text = out.with_suffix(".txt").read_text(encoding="utf-8").strip()
                if not text or len(text) > 16000:
                    raise VoiceError("Não consegui entender a frase. Tente gravar novamente.")
                return text
        except (OSError, UnicodeError):
            raise VoiceError("Não foi possível ler a transcrição local.") from None
        finally:
            self.slot.release()

    def speak(self, text):
        if not self.can_speak:
            if self.cfg.voice_sample:
                raise VoiceError("Confira o consentimento, a amostra e os arquivos locais do XTTS.")
            if self.cfg.piper_model:
                raise VoiceError("Confira o Piper e o par de arquivos .onnx e .onnx.json.")
            raise VoiceError("Instale espeak-ng ou use uma voz local do navegador.")
        if not self.slot.acquire(blocking=False):
            raise VoiceError("Voz ocupada. Tente novamente em instantes.")
        try:
            with TemporaryDirectory(prefix="huli-") as folder:
                wav = Path(folder) / "resposta.wav"
                self._synthesize(text, wav)
                if not wav.exists() or wav.stat().st_size > 24_000_000:
                    raise VoiceError("Áudio ausente ou extenso demais. Tente um texto menor.")
                audio = wav.read_bytes()
                if audio[:4] != b"RIFF":
                    raise VoiceError("O sintetizador não gerou um WAV válido.")
                return audio
        except OSError:
            raise VoiceError("Não consegui abrir o áudio da resposta.") from None
        finally:
            self.slot.release()
