#!/bin/sh
# Démarre l’API locale si nécessaire et garde la recharge à chaud de Vite.
set -eu
cd "$(dirname "$0")/../.."
api_pid=
vite_pid=
cleanup() {
  if [ -n "$vite_pid" ]; then kill "$vite_pid" 2>/dev/null || true; fi
  if [ -n "$api_pid" ]; then kill "$api_pid" 2>/dev/null || true; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

api_ready() {
  # Une requête sans périmètre doit être refusée par le validateur Smart IDS.
  curl --noproxy '*' -s --max-time 2 -X POST http://127.0.0.1:8765/api/azure/import |
    grep -Fq '{"error":"Définir les CIDR'
}

if ! api_ready; then
  .venv/bin/python -m smart_ids.azure_console &
  api_pid=$!
  attempts=0
  until api_ready; do
    attempts=$((attempts + 1))
    if ! kill -0 "$api_pid" 2>/dev/null || [ "$attempts" -ge 50 ]; then
      echo "Démarrage de l’API impossible. Vérifiez .venv et le port 8765." >&2
      exit 1
    fi
    sleep 0.2
  done
fi

cd frontend
./node_modules/.bin/vite "$@" &
vite_pid=$!
wait "$vite_pid"
