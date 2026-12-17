"""Analyse autonome du cache Azure et relecture anonymisée d'un export."""
import argparse
import json
from pathlib import Path

from smart_ids.anomaly import aggregate
from smart_ids.azure_baseline import load_profile, publish, scope, score_windows
from smart_ids.azure_flow_logs import MAX_BYTES, import_files
from smart_ids.pipeline import detect


def analyse(paths, cidr, mac, profile=None):
    scope([cidr], mac)

    def blobs():
        for path in paths:
            if path.is_symlink() or not path.is_file():
                raise ValueError("Export absent ou lien symbolique.")
            with path.open("rb") as stream:
                yield path.name, stream.read(MAX_BYTES + 1)

    lot = import_files(blobs(), [cidr], mac)
    diag = lot.diagnostics
    print(f"Journal Azure    {len(diag)} entrées examinées", flush=True)
    for reason, group in diag[diag.status == "exclu"].groupby("reason"):
        print(f"Exclusion        {len(group):3}   {reason}", flush=True)
    invalid = int((diag.status == "invalide").sum())
    print(f"Mesures          {len(lot.flows)} retenues   |   {invalid} invalides", flush=True)
    if lot.flows.empty:
        raise ValueError("Aucune mesure exploitable pour ce périmètre.")
    windows = aggregate(lot.flows)
    alerts = detect(lot.flows)
    print(f"Fenêtres UTC     {len(windows)} de 5 min   |   début {windows.window.min():%Y-%m-%d %H:%M}",
          flush=True)
    print(f"Règles           {len(alerts)} alerte(s)", flush=True)
    for row in alerts.head(8).itertuples():
        print(f"{row.rule:16} {row.value:,} {row.unit}   |   seuil {row.threshold:,}".replace(",", " "),
              flush=True)
    state, anomalies = "profil absent", []
    if profile is not None and profile.exists():
        try:
            scored = score_windows(windows, load_profile(profile), [cidr], mac)
            state = f"{len(scored)} fenêtre(s) après calibration"
            if not scored.empty:
                anomalies = json.loads(scored[scored.alerte_IA].to_json(orient="records", date_format="iso"))
        except (ValueError, KeyError, TypeError, OSError):
            state = "profil incompatible"
    print(f"Isolation Forest {state}", flush=True)
    return dict(latest=lot.flows.timestamp.max().isoformat(), invalid=invalid,
                observations=len(lot.flows), windows=len(windows), profile=state,
                alerts=json.loads(alerts.to_json(orient="records", date_format="iso")),
                anomalies=anomalies)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--cidr", required=True)
    parser.add_argument("--mac", required=True)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--output", type=Path, help="Rapport local privé JSON, hors du dossier des journaux.")
    args = parser.parse_args()
    try:
        paths = ([args.input] if args.input.is_file() else
                 sorted(args.input.glob("????????T??_*.json"), reverse=True)[:6])
        if args.output and args.output.resolve().parent == args.input.resolve():
            parser.error("Séparer le rapport du dossier d’entrée.")
        if args.output and any(args.output.resolve() == f.resolve() for f in paths + [args.profile] if f):
            parser.error("Le rapport écraserait un fichier source.")
        result = analyse(paths, args.cidr, args.mac, args.profile)
        if args.output:
            publish(args.output, json.dumps(result, ensure_ascii=False).encode())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
