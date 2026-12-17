"""Import manuel des VNet Flow Logs et analyse locale."""
import streamlit as st

from smart_ids.anomaly import aggregate
from smart_ids.azure_flow_logs import import_files
from smart_ids.pipeline import detect
from smart_ids.research_dashboard import render_research


def render_azure():
    st.header('Azure Network Watcher · Import manuel')
    st.caption('Exports JSON VNet Flow Logs v4/v5. Indiquez les CIDR du laboratoire et la MAC '
               'd’une interface de charge de travail. Les fichiers sont traités localement.')
    st.caption("Pour analyser la VM source vers la cible, saisir uniquement l’adresse de la source en /32.")
    cidrs = st.text_area('CIDR du laboratoire (un par ligne)', placeholder='10.0.0.6/32')
    mac = st.text_input('Adresse MAC de l’interface', placeholder='02:00:00:00:00:06')
    files = st.file_uploader('Exports Azure (.json)', type=['json'], accept_multiple_files=True)
    if not files:
        return
    try:
        result = import_files([(file.name, file.getvalue()) for file in files],
                              cidrs.split(), mac)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.subheader('Diagnostic d’import')
    diagnostics = result.diagnostics
    st.dataframe(diagnostics.groupby(['status', 'reason']).size().rename('Nombre').reset_index(),
                 hide_index=True)
    with st.expander('Consulter le détail'):
        st.dataframe(diagnostics, hide_index=True)
    st.download_button('Télécharger le diagnostic', diagnostics.to_csv(index=False),
                       'azure_import_diagnostics.csv', 'text/csv')
    if result.flows.empty:
        st.info('Aucun enregistrement utilisable. Consultez le diagnostic.')
        return
    st.caption('Les compteurs sont rattachés à l’heure de mise à jour. Les indicateurs comptent '
               'les lignes retenues et les octets dans le sens source → destination.')
    st.subheader('Indicateurs par hôte et fenêtre de cinq minutes UTC')
    windows = aggregate(result.flows)
    st.dataframe(windows, hide_index=True)
    from smart_ids.azure_live import show_profile
    show_profile(windows, cidrs.split(), mac)
    st.subheader('Alertes par règles')
    alerts = detect(result.flows)
    if alerts.empty:
        st.info('Aucune alerte parmi les enregistrements retenus.')
    st.dataframe(alerts, hide_index=True)
    st.download_button('Télécharger les alertes par règles', alerts.to_csv(index=False),
                       'azure_rule_alerts.csv', 'text/csv')
    if st.checkbox('Essayer les modèles entraînés sur données synthétiques'):
        st.warning('Scores exploratoires. Les seuils sont calibrés sur trafic synthétique et '
                   'les journaux importés ne disposent pas de vérité terrain.')
        render_research(result.flows)
