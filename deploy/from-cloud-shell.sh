#!/usr/bin/env bash
# Depuis le clone Git officiel vérifié, dans Azure Cloud Shell (Bash).
set -euo pipefail
cd "$(dirname "$0")/.."
group=${1:?groupe de ressources}
vm=${2:?nom de la VM}
account=${3:?nom de stockage}
log=${4:?nom du journal}
sha=$(git rev-parse HEAD)
[[ $sha =~ ^[0-9a-f]{40}$ && $account =~ ^[a-z0-9]{3,24}$ && $log =~ ^[a-zA-Z0-9._-]+$ ]]
state=$(az vm get-instance-view -g "$group" -n "$vm" --query "instanceView.statuses[?starts_with(code,'PowerState/')].code | [0]" -o tsv)
if [[ "$state" != "PowerState/running" ]]; then
    echo "Démarrer la VM source dans le portail puis réessayer. État $state"
    exit 1
fi
nic=$(az vm show -g "$group" -n "$vm" --query 'networkProfile.networkInterfaces[0].id' -o tsv)
mac=$(az network nic show --ids "$nic" --query macAddress -o tsv | tr -d ':-')
ip=$(az network nic show --ids "$nic" --query 'ipConfigurations[0].privateIPAddress' -o tsv)
[[ $mac =~ ^[0-9a-fA-F]{12}$ && $ip =~ ^[0-9.]+$ ]]
bash deploy/authorize.sh "$group" "$vm" "$account"
# Le transfert du code et des dépendances a lieu directement depuis la VM.
script=$(cat <<'INSTALL'
set -eu
work=$(mktemp -d)
cd "$work"
git init -q
git fetch -q --depth=1 https://github.com/ELHAMI-Mahmoud/smart-ids-for-cloud.git "$1"
git checkout -q --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$1"
bash deploy/install.sh "$2" "$3" "$4" "$5"
echo "DASHBOARD_OK $1"
INSTALL
)
output=$(az vm run-command invoke -g "$group" -n "$vm" --command-id RunShellScript \
    --scripts "$script" --parameters "$sha" "$account" "$log" "$mac" "$ip/32" \
    --query 'value[0].message' -o tsv)
printf '%s\n' "$output"
grep -Fq "DASHBOARD_OK $sha" <<<"$output" || exit 1
echo "Interface lancée. Contrôler les compteurs et la date du dernier journal séparément."
