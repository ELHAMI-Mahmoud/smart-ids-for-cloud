"""Sélection des blocs et affichage des scores dans Streamlit."""
import streamlit as st

from smart_ids.research import BLOCKS, run_experiment


def render_research(observations=None):
    blocks = st.multiselect('Blocs de détection', list(BLOCKS), default=list(BLOCKS),
                            format_func=BLOCKS.__getitem__)
    if not blocks:
        st.info('Sélectionnez au moins un bloc.')
        return
    windows, reports, thresholds = st.cache_data(run_experiment)(
        tuple(blocks), observations=observations)
    st.caption('Seuils choisis sur validation synthétique. La fusion signale une fenêtre si au moins '
               'un bloc sélectionné l’alerte. L’erreur de reconstruction est un score non probabiliste.')
    st.dataframe([{'Bloc': BLOCKS[block], 'Seuil': threshold}
                  for block, threshold in thresholds.items()], hide_index=True)
    if observations is None:
        st.dataframe(reports, hide_index=True)
        period = st.selectbox('Période affichée', ['validation', 'test'])
        windows = windows.loc[windows.split.eq(period)]
    st.dataframe(windows, hide_index=True)
    name = 'synthetic_research_windows.csv' if observations is None else 'azure_research_windows.csv'
    st.download_button('Télécharger les fenêtres affichées', windows.to_csv(index=False),
                       name, 'text/csv')
