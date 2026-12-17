"""Vue quasi temps réel des exports Azure déposés sur disque."""
from datetime import datetime, timezone
import os
from pathlib import Path

import streamlit as st

from smart_ids.anomaly import aggregate
from smart_ids.azure_flow_logs import MAX_BYTES, import_files
from smart_ids.pipeline import ROOT, detect

INBOX = Path(os.environ.get("SMART_IDS_INBOX", ROOT / "data" / "azure_live"))
FILE_LIMIT = 6
REFRESH_SECONDS = 15


def read_snapshots(directory):
    """Lire un lot borné d'instantanés complets, du plus récent au plus ancien."""
    candidates = []
    failures = []
    for path in directory.glob('*.json'):
        try:
            if not path.is_symlink() and path.is_file():
                candidates.append((path.stat().st_mtime_ns, path))
        except OSError:
            failures.append(path.name)
    candidates.sort(reverse=True)
    files = []
    for _, path in candidates[:FILE_LIMIT]:
        try:
            with path.open('rb') as stream:
                files.append((path.name, stream.read(MAX_BYTES + 1)))
        except OSError:
            failures.append(path.name)
    return files, failures, max(0, len(candidates) - FILE_LIMIT)


@st.fragment(run_every=REFRESH_SECONDS)
def refresh_live(cidrs, mac):
    now = datetime.now(timezone.utc)
    st.caption(f'Dernière actualisation · {now:%H:%M:%S} UTC')
    try:
        files, failures, omitted = read_snapshots(INBOX)
    except OSError as exc:
        st.error(f'Impossible de lire le dossier Azure. {exc}')
        return
    if failures:
        st.warning(f'{len(failures)} fichier(s) inaccessible(s) lors de cette actualisation.')
    if omitted:
        st.caption(f'{omitted} fichier(s) plus anciens hors du lot courant.')
    if not files:
        st.info('En attente d’un export JSON dans data/azure_live/.')
        return
    try:
        result = import_files(files, cidrs, mac)
    except ValueError as exc:
        st.error(str(exc))
        return
    diagnostics = result.diagnostics
    if not diagnostics.empty:
        counts = diagnostics.status.value_counts()
        st.caption(f'{len(files)} fichier(s) · {counts.get("retenu", 0)} ligne(s) retenue(s) · '
                   f'{counts.get("exclu", 0)} exclue(s) · {counts.get("invalide", 0)} invalide(s)')
        with st.expander('Diagnostic de collecte'):
            st.dataframe(diagnostics, hide_index=True)
    flows = result.flows
    if flows.empty:
        st.warning('Aucun événement utilisable dans le lot. Vérifiez les exports et le périmètre.')
        return
    latest = flows.timestamp.max()
    age_minutes = (now - latest).total_seconds() / 60
    st.write(f'Dernier événement retenu · {latest:%Y-%m-%d %H:%M:%S} UTC')
    if age_minutes >= 10:
        st.warning(f'Dernier événement retenu il y a {age_minutes:.0f} min. '
                   'Vérifiez si le trafic est calme ou si la collecte est en retard.')
    if age_minutes < -1:
        st.warning('L’horodatage Azure dépasse l’heure locale. Vérifiez les horloges.')
    windows = aggregate(flows)
    show_profile(windows, cidrs, mac)
    timeline = windows.groupby('window')['bytes_out'].sum() / 1_000_000
    st.line_chart(timeline, x_label='Fenêtre UTC', y_label='Mo sortants par fenêtre de 5 min')
    alerts = detect(flows).sort_values('window', ascending=False)
    st.subheader('Alertes du lot courant')
    if alerts.empty:
        st.info('Aucune règle déclenchée sur les événements retenus.')
    else:
        st.dataframe(alerts, hide_index=True)
    with st.expander('Indicateurs par hôte'):
        st.dataframe(windows, hide_index=True)


def show_profile(windows, cidrs, mac):
    from smart_ids.azure_baseline import PROFILE, load_profile, score_windows
    path = Path(os.environ.get("SMART_IDS_PROFILE", PROFILE))
    if not path.exists():
        st.caption("Profil IA Azure absent. Les règles restent actives. "
                   "Calibrez le profil sur une période normale vérifiée.")
        return
    try:
        profile = load_profile(path)
        scored = score_windows(windows, profile, cidrs, mac)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        st.warning(f"Profil IA inutilisable ({exc}). Les règles restent actives.")
        return
    st.subheader("Isolation Forest · profil Azure")
    st.caption("Analyse après calibration uniquement. Un score élevé indique un écart au "
               "trafic habituel. Les écarts à la médiane décrivent la fenêtre, sans prouver une attaque.")
    if scored.empty:
        st.info("En attente de fenêtres postérieures à la calibration.")
    else:
        st.dataframe(scored.sort_values('window', ascending=False), hide_index=True)


def render_live():
    st.header('Azure Network Watcher · Suivi en direct')
    st.caption('Dossier local actualisé toutes les 15 s pendant que cette vue est ouverte. '
               'Les fenêtres de cinq minutes peuvent évoluer quand de nouveaux événements arrivent.')
    with st.form('azure_live_scope_form'):
        st.caption("Pour voir les échanges entre deux VM, indiquer uniquement l’IP /32 de la VM observée. "
                   "Si les deux IP sont internes, leurs échanges sont exclus par le parseur.")
        scope = st.text_area('CIDR du laboratoire (un par ligne)', value=os.getenv('SMART_IDS_CIDR', ''),
                             placeholder='10.0.0.6/32')
        mac = st.text_input('Adresse MAC de l’interface', value=os.getenv('SMART_IDS_MAC', ''),
                            placeholder='02:00:00:00:00:06')
        if st.form_submit_button('Suivre ce périmètre', type='primary'):
            try:
                import_files([], scope.split(), mac)
            except ValueError as exc:
                st.session_state.pop('azure_live_scope', None)
                st.error(str(exc))
            else:
                st.session_state.azure_live_scope = (scope.split(), mac)
    if 'azure_live_scope' in st.session_state:
        refresh_live(*st.session_state.azure_live_scope)
    else:
        st.info('Saisissez les CIDR et la MAC pour commencer le suivi.')
