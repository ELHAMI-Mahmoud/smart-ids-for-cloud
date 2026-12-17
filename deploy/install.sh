#!/usr/bin/env bash
# À exécuter sur Ubuntu depuis un checkout vérifié et détenu par root.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Utiliser sudo."; exit 1; }
cd "$(dirname "$0")/.."
account=${1:?nom du stockage}
log=${2:?nom du journal}
mac=${3:?MAC sans séparateurs}
cidr=${4:?IPv4 source /32}
[[ "$account" =~ ^[a-z0-9]{3,24}$ && "$log" =~ ^[A-Za-z0-9._-]+$ && "$mac" =~ ^[0-9a-fA-F]{12}$ ]]
python3 -c 'from ipaddress import IPv4Network; import sys; assert IPv4Network(sys.argv[1]).prefixlen == 32' "$cidr"
if ! systemctl is-active --quiet smart-ids-dashboard.service && [[ -n "$(ss -H -lnt 'sport = :8501')" ]]; then
    echo "Le port 8501 est déjà utilisé. Vérifier le processus avant de le remplacer."
    exit 1
fi
base=/opt/smart-ids
state=/var/lib/smart-ids
if ! id smartids >/dev/null 2>&1; then
    useradd --system --user-group --home-dir "$state" --shell /usr/sbin/nologin smartids
fi
install -d -m 0755 "$base" "$base/releases"
install -d -m 0700 -o smartids -g smartids "$state" "$state/inbox"
release=$(mktemp -d "$base/releases/ids-XXXXXXXX")
chmod 755 "$release"
cp -R app.py smart_ids docs "$release/"
chown -R root:root "$release"
chmod -R go-w,a+rX "$release"
if [[ ! -x "$base/venv/bin/python" ]]; then
    python3 -m venv "$base/venv"
fi
"$base/venv/bin/python" -m pip install --disable-pip-version-check -q -r requirements-azure.txt
"$base/venv/bin/python" -m pip check
(cd "$release" && "$base/venv/bin/python" -c 'import streamlit, azure.identity, azure.storage.blob, smart_ids.azure_monitor')
cat > /etc/smart-ids.conf <<EOF
SMART_IDS_ACCOUNT=$account
SMART_IDS_LOG=$log
SMART_IDS_MAC=$mac
SMART_IDS_CIDR=$cidr
SMART_IDS_INBOX=$state/inbox
SMART_IDS_PROFILE=$state/profile.json
EOF
chmod 600 /etc/smart-ids.conf
ln -sfnT "$release" "$base/current"
install -m 0644 deploy/*.service deploy/*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now smart-ids-collect.timer smart-ids-dashboard.service
systemctl restart smart-ids-dashboard.service
systemctl start --no-block smart-ids-collect.service
curl -fsS --retry 10 --retry-delay 2 --retry-connrefused http://127.0.0.1:8501/_stcore/health
echo
systemctl is-active smart-ids-dashboard.service smart-ids-collect.timer
echo "Vérifier séparément le rapport et le journal du collecteur."
