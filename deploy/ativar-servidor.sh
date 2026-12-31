#!/usr/bin/env bash
# Complementos para uma instalação em /opt/huli. Cada recurso é opcional.
set -euo pipefail
if [[ $EUID -ne 0 || $# -eq 0 ]]; then
    echo 'Use sudo bash deploy/ativar-servidor.sh voz ollama vpn backup'
    exit 1
fi
cd /opt/huli
python_huli=/opt/huli/.venv/bin/python
dados=/var/lib/huli

voz() {
    "$python_huli" -m pip install -r requirements-voz.txt -r requirements-escuta.txt
    runuser -u huli -- "$python_huli" instalar_escuta.py "$dados/whisper-base"
    runuser -u huli -- "$python_huli" - <<'PY'
from pathlib import Path
from instalar_helena import prepare_voice
prepare_voice(Path("/var/lib/huli/vozes"))
PY
    "$python_huli" - <<'PY'
from dotenv import dotenv_values,set_key
from pathlib import Path
cfg=dotenv_values(".env")
if not cfg.get("HULI_VOICE_SAMPLE") and Path(cfg.get("HULI_PIPER_MODEL") or "").name in ("","pt_BR-faber-medium.onnx"):
    path=Path("/var/lib/huli/vozes/pt_BR-helena-medium.onnx")
    if not path.is_file() or not Path(str(path)+".json").is_file():
        raise SystemExit("Confira o download do Piper.")
    set_key(".env","HULI_PIPER_MODEL",str(path),quote_mode="never")
PY
    chown root:huli .env
    chmod 640 .env
    systemctl restart huli
}

modelo() {
    if ! command -v ollama >/dev/null; then
        echo "Instale o Ollama conforme a seção 7 do README e repita este comando."
        return 1
    fi
    systemctl enable --now ollama
    local model
    model=$("$python_huli" -c "from huli.config import load; print(load().model)")
    if [[ ! $model =~ ^[[:alnum:]][[:alnum:]_./:-]*$ || $model == *cloud* ]]; then
        echo "Escolha um modelo local em HULI_OLLAMA_MODEL."
        return 1
    fi
    ollama pull "$model"
    ollama list
}

vpn() {
    if ! command -v tailscale >/dev/null; then
        echo "Instale o Tailscale para Ubuntu conforme a seção 9 do README."
        return 1
    fi
    local port
    port=$("$python_huli" -c "from dotenv import dotenv_values; print(int(dotenv_values('.env').get('HULI_PORT','8000')))")
    systemctl enable --now tailscaled
    tailscale up
    tailscale serve --bg "http://127.0.0.1:$port"
    tailscale serve status
}

backup() {
    for disk in /srv/huli-arquivos /srv/huli-backup; do
        if ! mountpoint -q "$disk"; then
            echo "Monte primeiro $disk conforme a seção 8 do README."
            return 1
        fi
    done
    install -d -m 700 -o huli -g huli /srv/huli-arquivos/{documentos,banco} /srv/huli-backup/{banco,documentos,anteriores}
    install -m 644 deploy/huli-backup.service deploy/huli-backup.timer /etc/systemd/system/
    systemctl daemon-reload
    systemctl start huli-backup.service
    systemctl enable --now huli-backup.timer
}

for recurso in "$@"; do
    case "$recurso" in
        voz) voz ;;
        ollama) modelo ;;
        vpn) vpn ;;
        backup) backup ;;
        *) echo "Opção desconhecida: $recurso"; exit 1 ;;
    esac
done
systemctl is-active huli
