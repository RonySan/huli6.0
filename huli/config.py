"""Lê a configuração apenas na inicialização do processo."""

import json
import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    token: str
    db: Path = Path("data/huli.sqlite3")
    workspace: Path = Path("data/area_de_trabalho")
    tz: str = "America/Sao_Paulo"
    name: str = "HULI"
    tone: str = "Natural, cordial e direto."
    user: str = "Usuário"
    engine: str = "ollama"
    model: str = "qwen3:8b"
    ollama_port: int = 11434
    ollama_timeout: int = 90
    voice: str = "browser"
    whisper_bin: str = "whisper-cli"
    whisper_model: str = ""
    ffmpeg_bin: str = "ffmpeg"
    espeak_bin: str = "espeak-ng"
    internet: bool = True
    search_key: str = ""
    medynx: str = ""
    morning: str = ""
    ossisten: str = ""
    wa_dest: str = ""
    wa_template: str = ""
    speech_dir: str = ""
    profiles: str = ""
    google_file: str = ""
    wa_token: str = ""
    wa_phone: str = ""
    wa_version: str = "v23.0"
    wa_verify: str = ""
    wa_secret: str = ""
    piper_bin: str = "piper"
    piper_model: str = ""
    xtts_python: str = ""
    xtts_model: str = ""
    voice_sample: str = ""
    consent: bool = False
    cloud_enabled: bool = False
    cloud_key: str = ""
    cloud_model: str = "gpt-5.4-mini"
    monthly: Decimal = Decimal(0)
    input_rate: Decimal = Decimal(0)
    output_rate: Decimal = Decimal(0)
    wake_aliases: tuple[str, ...] = ()

    def __post_init__(self):
        if len(self.token) < 32 or not self.token.isascii() or any(c.isspace() for c in self.token):
            raise ValueError("Defina HULI_TOKEN com pelo menos 32 caracteres ASCII, sem espaços.")
        ZoneInfo(self.tz)
        if self.engine not in {"ollama", "rules", "openai"}:
            raise ValueError("HULI_ENGINE deve ser ollama, rules ou openai.")
        if self.voice not in {"browser", "server"}:
            raise ValueError("HULI_VOICE deve ser browser ou server.")
        if self.voice == "server" and not Path(self.whisper_model).is_file():
            raise ValueError("No modo server, configure o caminho de um modelo Whisper existente.")
        if not 1 <= self.ollama_port <= 65535 or not 1 <= self.ollama_timeout <= 300:
            raise ValueError("Porta ou tempo limite do Ollama inválido.")
        for value in (self.monthly, self.input_rate, self.output_rate):
            if not value.is_finite() or not 0 <= value <= 100_000:
                raise ValueError("Valores de orçamento e tarifas inválidos.")
        if self.cloud_enabled and not all(
            (self.cloud_key, self.monthly, self.input_rate, self.output_rate)
        ):
            raise ValueError("Para habilitar OpenAI, configure chave, orçamento e as duas tarifas.")


def load():
    load_dotenv()
    env = os.getenv
    path = Path(env("HULI_PERSONALITY", "personalidade.json"))
    personality = json.loads(path.read_text(encoding="utf-8-sig"))
    for key in ("nome", "tom", "usuario"):
        if not isinstance(personality.get(key), str) or not personality[key].strip():
            raise ValueError(f"Preencha {key} no arquivo de personalidade.")
    workspace = Path(env("HULI_WORKSPACE", "data/area_de_trabalho"))
    aliases = personality.get("chamados", [])
    if (
        not isinstance(aliases, list)
        or len(aliases) > 5
        or not all(
            isinstance(alias, str) and alias.isalpha() and 3 <= len(alias) <= 24
            for alias in aliases
        )
    ):
        raise ValueError("Use até cinco chamados de uma palavra com 3 a 24 letras.")
    if env("HULI_DATA_DIR") and workspace == Path("data/area_de_trabalho"):
        workspace = Path(env("HULI_DATA_DIR")) / "area_de_trabalho"
    return Config(
        token=env("HULI_TOKEN", ""),
        db=Path(env("HULI_DB", "data/huli.sqlite3")),
        workspace=workspace,
        tz=env("HULI_TIMEZONE", "America/Sao_Paulo"),
        name=personality["nome"],
        tone=personality["tom"],
        user=personality["usuario"],
        wake_aliases=tuple(alias.lower() for alias in aliases),
        engine=env("HULI_ENGINE", "ollama"),
        model=env("HULI_OLLAMA_MODEL", "qwen3:8b"),
        ollama_port=int(env("HULI_OLLAMA_PORT", "11434")),
        ollama_timeout=int(env("HULI_OLLAMA_TIMEOUT", "90")),
        voice=env("HULI_VOICE", "browser"),
        whisper_bin=env("HULI_WHISPER_BIN", "whisper-cli"),
        whisper_model=env("HULI_WHISPER_MODEL", ""),
        ffmpeg_bin=env("HULI_FFMPEG_BIN", "ffmpeg"),
        espeak_bin=env("HULI_ESPEAK_BIN", "espeak-ng"),
        internet=env("HULI_INTERNET", "true").lower() == "true",
        search_key=env("HULI_BRAVE_KEY", ""),
        medynx=env("HULI_MEDYNX_URL", "https://medynx.site.je/?i=1").strip(),
        ossisten=env("HULI_OSSISTEN_URL", "").strip(),
        wa_dest=env("HULI_WA_DESTINO", "").strip().lstrip("+"),
        wa_template=env("HULI_WA_MODELO", "").strip(),
        speech_dir=env("HULI_ESCUTA", str(Path(env("HULI_DATA_DIR", "data")) / "whisper-base")),
        profiles=env(
            "HULI_PERFIS_VOZ", str(Path(env("HULI_DATA_DIR", "data")) / "vozes/perfis.json")
        ),
        morning=env("HULI_MORNING", "07:00").strip(),
        google_file=env("HULI_GOOGLE_FILE", ""),
        wa_token=env("HULI_WA_TOKEN", ""),
        wa_phone=env("HULI_WA_PHONE_ID", ""),
        wa_version=env("HULI_WA_VERSION", "v23.0"),
        wa_verify=env("HULI_WA_VERIFY_TOKEN", ""),
        wa_secret=env("HULI_WA_APP_SECRET", ""),
        piper_bin=env("HULI_PIPER_BIN", "piper"),
        piper_model=env("HULI_PIPER_MODEL", ""),
        xtts_python=env("HULI_XTTS_PYTHON", ""),
        xtts_model=env("HULI_XTTS_MODEL", ""),
        voice_sample=env("HULI_VOICE_SAMPLE", ""),
        consent=env("HULI_VOICE_CONSENT", "false").lower() == "true",
        cloud_enabled=env("HULI_OPENAI_ENABLED", "false").lower() == "true",
        cloud_key=env("OPENAI_API_KEY", ""),
        cloud_model=env("HULI_OPENAI_MODEL", "gpt-5.4-mini"),
        monthly=Decimal(env("HULI_MONTHLY_USD", "0")),
        input_rate=Decimal(env("HULI_INPUT_USD_PER_MILLION", "0")),
        output_rate=Decimal(env("HULI_OUTPUT_USD_PER_MILLION", "0")),
    )
