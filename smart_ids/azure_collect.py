"""Collecte Azure explicite, à exécuter séparément de Streamlit."""
import argparse
import os
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil
import subprocess
import time
from tempfile import TemporaryDirectory

from smart_ids.azure_flow_logs import MAX_BYTES, normalize_mac
from smart_ids.pipeline import ROOT

CONTAINER = 'insights-logs-flowlogflowevent'


def blob_name(prefix, mac, hour):
    return f'{prefix.rstrip("/")}/y={hour:%Y/m=%m/d=%d/h=%H}/m=00/macAddress={mac}/PT1H.json'


def download_snapshot(account, blob, destination):
    """Publier seulement après un téléchargement complet et un contrôle JSON."""
    with TemporaryDirectory(dir=destination.parent) as temp:
        candidate = Path(temp) / 'snapshot.json'
        subprocess.run([
            'az', 'storage', 'blob', 'download', '--auth-mode', 'login',
            '--account-name', account, '--container-name', CONTAINER,
            '--name', blob, '--file', str(candidate), '--only-show-errors',
            '--no-progress', '--output', 'none',
        ], check=True, timeout=45)
        if candidate.stat().st_size > MAX_BYTES:
            raise ValueError('Export supérieur à 20 Mio.')
        payload = json.loads(candidate.read_bytes())
        if not isinstance(payload, dict) or not isinstance(payload.get('records'), list):
            raise ValueError('Export VNet Flow Logs invalide.')
        candidate.replace(destination)


def collect_once(account, prefix, mac, inbox, now):
    hours = [now - timedelta(hours=1), now] if now.minute < 10 else [now]
    failures = 0
    for hour in hours:
        # Séparer les noms locaux par interface et par heure UTC.
        target = inbox / f'{hour:%Y%m%dT%H}_{mac.lower()}.json'
        try:
            download_snapshot(account, blob_name(prefix, mac, hour), target)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f'{hour:%Y-%m-%d %H} UTC · Copie non actualisée ({exc})')
            failures += 1
        else:
            print(f'{hour:%Y-%m-%d %H} UTC · Instantané publié')
    return int(failures > 0)


def main():
    parser = argparse.ArgumentParser(description='Copier les exports Azure horaires vers le tableau local.')
    parser.add_argument('--account', required=True, help='Nom du compte de stockage Azure.')
    parser.add_argument('--prefix', help='Chemin du blob avant /y=, avec la casse Azure.')
    parser.add_argument('--auth', choices=['existing', 'identity'], default='existing')
    parser.add_argument('--flow-log', help='Nom du journal Network Watcher pour le mode identity.')
    parser.add_argument('--hours', type=int, default=2, help='Heures UTC à relire avec identity (1 à 168).')
    parser.add_argument('--inbox', type=Path, default=ROOT / 'data' / 'azure_live')
    parser.add_argument('--mac', required=True, help='Valeur MAC exacte du chemin Azure, casse comprise.')
    parser.add_argument('--watch', action='store_true',
                        help='Relire le stockage toutes les 60 secondes ; arrêt avec Ctrl+C.')
    args = parser.parse_args()
    try:
        normalize_mac(args.mac)
    except ValueError as exc:
        parser.error(str(exc))
    if args.prefix and (not args.prefix.startswith('flowLogResourceID=/') or '/y=' in args.prefix):
        parser.error('Le préfixe doit commencer par flowLogResourceID=/ et s’arrêter avant /y=.')
    # Le chemin Blob est sensible à la casse et la MAC Azure est sans séparateurs.
    mac = args.mac.replace(':', '').replace('-', '')
    inbox = args.inbox
    if __name__ == '__main__':
        os.umask(0o077)
    inbox.mkdir(parents=True, exist_ok=True)
    if args.auth == 'identity':
        if not args.flow_log or not 1 <= args.hours <= 168:
            parser.error('Indiquer --flow-log et une période de 1 à 168 heures.')
        try:
            from smart_ids.azure_identity import container_for, sync
            from azure.core.exceptions import AzureError
            client = container_for(args.account, CONTAINER)
        except ImportError:
            parser.error('Installer requirements-azure.txt pour utiliser le SDK Azure.')
        except ValueError as exc:
            parser.error(str(exc))
    elif not args.prefix:
        parser.error('--prefix requis avec une session CLI existante.')
    elif shutil.which('az') is None:
        parser.error('Azure CLI est nécessaire sur la machine du collecteur. Installez-la puis lancez az login.')
    try:
        while True:
            started = time.monotonic()
            now = datetime.now(timezone.utc)
            if args.auth == 'identity':
                try:
                    status = sync(client, args.flow_log, mac, inbox, now, args.hours, args.prefix)
                except (AzureError, OSError, ValueError) as exc:
                    reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                    print(f'Collecte non actualisée ({reason}). Vérifier identité, rôle et réseau.', flush=True)
                    status = 1
            else:
                status = collect_once(args.account, args.prefix, mac, inbox, now)
            if not args.watch:
                return status
            time.sleep(max(0, 60 - (time.monotonic() - started)))
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
