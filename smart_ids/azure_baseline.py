"""Profil local par interface. Aucun chargement de modèle Python sérialisé."""
import argparse
import ipaddress
import json
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from smart_ids.anomaly import BASE_FEATURES, aggregate
from smart_ids.azure_flow_logs import MAX_BYTES, import_files, normalize_mac
from smart_ids.pipeline import ROOT, detect

PROFILE = ROOT / "models" / "azure_baseline.json"
FEATURES = list(BASE_FEATURES)
STEP = pd.Timedelta(minutes=5)


def scope(cidrs, mac):
    nets = {ipaddress.ip_network(c, strict=True) for c in cidrs}
    if len(nets) != 1 or next(iter(nets)).num_addresses != 1:
        raise ValueError("Sélectionner une seule IP hôte (/32 ou /128) pour la MAC observée.")
    return {"cidr": str(next(iter(nets))), "mac": normalize_mac(mac)}


def split_chronological(windows):
    times = sorted(windows.window.unique())
    if len(times) < 50:
        raise ValueError("50 fenêtres actives minimum, dont 10 pour la calibration.")
    edge = times[int(len(times) * .8)]
    return windows[windows.window < edge], windows[windows.window >= edge]


@lru_cache(maxsize=2)
def _forest(rows):
    return IsolationForest(n_estimators=160, random_state=42, n_jobs=1).fit(np.asarray(rows))


def forest(profile):
    values = np.asarray(profile["normal"], dtype=float)
    if (values.ndim != 2 or values.shape[1] != len(FEATURES)
            or not 40 <= len(values) <= 2500 or not np.isfinite(values).all()
            or (values < 0).any()):
        raise ValueError("Profil invalide ou hors limites.")
    return _forest(tuple(map(tuple, values)))


def train_baseline(flows, cidrs, mac, quantile=.95):
    if not .5 < quantile < 1 or flows.empty:
        raise ValueError("Trafic normal requis et quantile strictement entre 0,5 et 1.")
    identity = scope(cidrs, mac)
    if not detect(flows).empty:
        raise ValueError("Des règles se déclenchent dans la référence. Examiner la période choisie.")
    train, calibration = split_chronological(aggregate(flows))
    if len(train[FEATURES].drop_duplicates()) < 2:
        raise ValueError("Trafic trop uniforme pour apprendre un profil.")
    profile = dict(version=1, scope=identity, features=FEATURES, quantile=quantile,
                   normal=train[FEATURES].values.tolist(), train_windows=len(train),
                   calibration_windows=len(calibration), start=train.window.min().isoformat(),
                   valid_from=(calibration.window.max() + STEP).isoformat())
    scores = -forest(profile).score_samples(calibration[FEATURES].values)
    profile["threshold"] = float(np.quantile(scores, quantile, method="higher"))
    return profile


def score_windows(windows, profile, cidrs, mac):
    if (profile["scope"] != scope(cidrs, mac) or profile["features"] != FEATURES
            or profile["version"] != 1 or not 0 < profile["threshold"] <= 1):
        raise ValueError("Profil incompatible avec cette interface ou cette version.")
    result = windows.loc[windows.window >= pd.Timestamp(profile["valid_from"])].copy()
    if result.empty:
        return result
    values = result[FEATURES].to_numpy(dtype=float)
    result["score"] = -forest(profile).score_samples(values)
    result["seuil"] = profile["threshold"]
    result["alerte_IA"] = result.score > result.seuil
    normal = np.array(profile["normal"])
    med = np.median(normal, axis=0)
    delta = np.abs(values - med) / np.maximum(1., normal.std(axis=0))
    result["écarts descriptifs"] = [
        " · ".join(f"{FEATURES[j]} = {v[j]:.0f} (médiane {med[j]:g})"
                   for j in np.argsort(-d)[:2] if d[j] > 0) or "Proche de la médiane"
        for v, d in zip(values, delta)]
    return result


def publish(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / "result"
        tmp.write_bytes(data)
        tmp.chmod(0o600)
        tmp.replace(path)


def load_profile(path):
    if path.is_symlink() or path.stat().st_size > 1_000_000:
        raise ValueError("Fichier de profil inattendu.")
    return json.loads(path.read_bytes())


def read_logs(directory, cidrs, mac):
    paths = sorted(p for p in directory.glob("*.json") if not p.is_symlink() and p.is_file())
    if not paths or len(paths) > 200:
        raise ValueError("Sélectionner un dossier de 1 à 200 exports horaires.")
    def chunks():
        for path in paths:
            with path.open("rb") as stream:
                yield path.name, stream.read(MAX_BYTES + 1)
    result = import_files(chunks(), cidrs, mac)
    counts = result.diagnostics.status.value_counts().to_dict()
    print("Diagnostic du lot", counts)
    if result.flows.empty or counts.get("invalide"):
        raise ValueError("Lot vide ou invalide. Vérifier la MAC, le CIDR et le format.")
    return result.flows


def utc(value):
    ts = pd.Timestamp(value)
    if ts.tzinfo is None or ts.floor("5min") != ts:
        raise ValueError("Date avec fuseau, alignée sur cinq minutes.")
    return ts.tz_convert("UTC")


def main(argv=None):
    p = argparse.ArgumentParser(description="Référence Azure par hôte et fenêtre UTC de 5 min.")
    p.add_argument("command", choices=["train", "score"])
    p.add_argument("--input", type=Path, default=ROOT / "data/azure_live")
    p.add_argument("--cidr", required=True)
    p.add_argument("--mac", required=True)
    p.add_argument("--profile", type=Path, default=PROFILE)
    p.add_argument("--start")
    p.add_argument("--end")
    p.add_argument("--confirm-normal", action="store_true")
    p.add_argument("--quantile", type=float, default=.95)
    p.add_argument("--output", type=Path, default=ROOT / "reports/azure_scores.csv")
    a = p.parse_args(argv)
    cidrs = [a.cidr]
    try:
        scope(cidrs, a.mac)
        if a.command == "train" and not (a.start and a.end and a.confirm_normal):
            p.error("Indiquer --start et --end puis confirmer la période normale avec --confirm-normal.")
        flows = read_logs(a.input, cidrs, a.mac)
        if a.start:
            flows = flows[flows.timestamp >= utc(a.start)]
        if a.end:
            flows = flows[flows.timestamp < utc(a.end)]
        if flows.empty:
            raise ValueError("Aucun événement sur cette période.")
        if a.command == "train":
            if utc(a.end) > pd.Timestamp.now(tz="UTC").floor("5min"):
                raise ValueError("La période doit être terminée.")
            profile = train_baseline(flows, cidrs, a.mac, a.quantile)
            profile["valid_from"] = utc(a.end).isoformat()
            publish(a.profile, json.dumps(profile).encode())
            print({k: v for k, v in profile.items() if k != "normal"})
        else:
            result = score_windows(aggregate(flows), load_profile(a.profile), cidrs, a.mac)
            if result.empty:
                raise ValueError("Aucune nouvelle fenêtre après la calibration.")
            publish(a.output, result.to_csv(index=False).encode())
            print(len(result), "fenêtres analysées,", result.alerte_IA.sum(), "alertes IA")
    except (ValueError, TypeError, KeyError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
