"""Collecte Blob avec l'identité système de la VM uniquement."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from smart_ids.azure_baseline import publish
from smart_ids.azure_flow_logs import MAX_BYTES, normalize_mac

PATH = re.compile(
    r"flowLogResourceID=/(?:.+/flowlogs/|[0-9a-f-]{36}_[^/]+/NetworkWatcher_[a-z0-9]+_)"
    r"([^/]+)/y=(\d{4})/m=(\d{2})/d=(\d{2})/h=(\d{2})/"
    r"m=00/macAddress=([0-9a-f]{12})/PT1H\.json", re.IGNORECASE)


def container_for(account, container):
    from azure.identity import ManagedIdentityCredential
    from azure.storage.blob import ContainerClient
    if not re.fullmatch("[a-z0-9]{3,24}", account):
        raise ValueError("Nom de compte de stockage incorrect.")
    return ContainerClient(f"https://{account}.blob.core.windows.net", container,
                           credential=ManagedIdentityCredential(), retry_total=2,
                           connection_timeout=10, read_timeout=30)


def sync(client, log_name, mac, inbox: Path, now, hours, prefix=None):
    mac = normalize_mac(mac)
    cutoff = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=hours - 1)
    selected = {}
    for blob in client.list_blobs(name_starts_with=prefix or "flowLogResourceID=/"):
        match = PATH.fullmatch(blob.name)
        if not match or match[1].casefold() != log_name.casefold() or match[6].lower() != mac:
            continue
        hour = datetime(*map(int, match.groups()[1:5]), tzinfo=timezone.utc)
        if cutoff <= hour <= now:
            if hour in selected:
                raise ValueError("Plusieurs journaux correspondent. Préciser --prefix.")
            selected[hour] = blob
    if not selected:
        raise ValueError("Aucun blob récent. Vérifier le journal, la MAC et la période.")
    updated = 0
    for hour, blob in sorted(selected.items(), reverse=True):
        target = inbox / f"{hour:%Y%m%dT%H}_{mac}.json"
        tag = target.with_suffix(".etag")
        if (target.is_file() and not target.is_symlink() and tag.is_file()
                and tag.read_text(encoding="utf8") == blob.etag):
            continue
        if blob.size > MAX_BYTES:
            raise ValueError("Export supérieur à 20 Mio.")
        payload = client.download_blob(blob.name, offset=0, length=MAX_BYTES + 1).readall()
        if len(payload) > MAX_BYTES:
            raise ValueError("Export supérieur à 20 Mio.")
        obj = json.loads(payload)
        if not isinstance(obj, dict) or not isinstance(obj.get("records"), list):
            raise ValueError("Format de journal invalide.")
        publish(target, payload)
        publish(tag, blob.etag.encode())
        updated += 1
    print(f"{len(selected)} instantané(s) disponible(s), {updated} actualisé(s).", flush=True)
    return 0
