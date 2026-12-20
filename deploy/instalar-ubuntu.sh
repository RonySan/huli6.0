#!/usr/bin/env bash
# Execute com sudo a partir da cópia baixada do GitHub, após instalar Python 3.11+.
set -euo pipefail
umask 027
if [[ $EUID -ne 0 ]]; then
    echo 'Use sudo bash deploy/instalar-ubuntu.sh'
    exit 1
fi
cd "$(dirname "$0")/.."
if [[ "$PWD" == /opt/huli ]]; then
    echo 'Execute a partir de uma cópia extraída fora de /opt/huli.'
    exit 1
fi
python3 -c "import sys; assert sys.version_info >= (3,11), 'Use Python 3.11 ou mais recente'"
if ! id -u huli >/dev/null 2>&1; then
    useradd --system --user-group --home-dir /var/lib/huli --shell /usr/sbin/nologin huli
fi
install -d -o huli -g huli -m 700 /var/lib/huli /var/lib/huli/area_de_trabalho
install -d -m 755 /opt/huli
# O serviço lê o código e a configuração. Só os dados pertencem ao usuário huli.
if systemctl is-active --quiet huli.service; then
    systemctl stop huli.service
fi
rsync -a --chown=root:huli --chmod=D750,F640 --exclude=.git --exclude=.venv \
    --exclude=.env --exclude=data --exclude=__pycache__ --exclude=personalidade.json \
    --exclude=.pytest_cache --exclude=.ruff_cache \
    huli deploy *.py requirements*.txt .env.example /opt/huli/
if [[ ! -e /opt/huli/personalidade.json ]]; then
    install -g huli -m 640 personalidade.json /opt/huli/
fi
cd /opt/huli
umask 022
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [[ ! -e .env ]]; then
    .venv/bin/python preparar.py
    sed -i 's|^HULI_DB=.*|HULI_DB=/var/lib/huli/huli.sqlite3|;s|^HULI_WORKSPACE=.*|HULI_WORKSPACE=/var/lib/huli/area_de_trabalho|' .env
fi
chown root:huli .env
chmod 640 .env
runuser -u huli -- env HULI_DATA_DIR=/var/lib/huli .venv/bin/python -c \
    "from huli.config import load; from huli.api import create_app; create_app(load())"
install -m 644 deploy/huli.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now huli.service
systemctl is-active huli.service
echo 'Consulte o token em /opt/huli/.env. Para acesso privado, siga a seção 9 do README.'
