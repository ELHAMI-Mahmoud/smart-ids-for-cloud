"""Lecture seule des rapports publics. TensorFlow reste sur le poste d'étude."""
import json

import pandas as pd
import streamlit as st

from smart_ids.pipeline import ROOT


def render_benchmarks():
    st.header("Évaluation sur les jeux publics")
    st.caption("Ces résultats proviennent d’expériences hors ligne. "
               "Ils ne mesurent pas la précision sur votre réseau Azure.")
    choices = {"CICIDS2017": "cic", "NSL-KDD": "nsl", "KDD Cup 99 · 10 %": "kdd"}
    dataset = choices[st.selectbox("Jeu de données", list(choices))]
    path = ROOT / "docs" / "benchmarks" / f"{dataset}.json"
    if not path.is_file():
        st.warning("Rapport absent. Voir le protocole de reproduction dans docs/.")
        return
    report = json.loads(path.read_bytes())
    variants = {report["model"]: "test"}
    if dataset == "cic":
        variants.update({"CNN 1D": "cnn", "Autoencodeurs + forêt": "auto_rf",
                         "OU des trois modèles": "logical_or", "Fusion apprise": "main_model"})
        st.write("Les mêmes flux sont soumis aux trois modèles. La fusion apprend à "
                 "pondérer leurs sorties sur un lot distinct du test.")
        st.dataframe(pd.DataFrame([{"Modèle": name, "Exactitude": report[key]["accuracy"],
                                    "F1 macro": report[key]["macro_f1"],
                                    "Fausses alertes": report[key]["matrix"][0][1],
                                    "Attaques manquées": report[key]["matrix"][1][0]}
                                   for name, key in variants.items()]), hide_index=True)
        with st.expander("27 variables retenues sur 78"):
            st.write(", ".join(report["selected"]))
    chosen = st.selectbox("Modèle à examiner", list(variants))
    test = report[variants[chosen]]
    cols = st.columns(3)
    cols[0].metric("Exemples de test", test["n"])
    cols[1].metric("Exactitude", f"{test['accuracy']:.2%}")
    cols[2].metric("F1 macro", f"{test['macro_f1']:.2%}")
    st.caption("L’exactitude compte toutes les bonnes réponses. Le F1 macro donne le même "
               "poids à chaque classe, même rare.")
    st.subheader("Matrice de confusion")
    st.caption("Lignes = classes réelles. Colonnes = prédictions. La diagonale indique les bonnes réponses.")
    labels = test["labels"]
    st.dataframe(pd.DataFrame(test["matrix"], index=labels, columns=labels))
    st.dataframe(pd.DataFrame({name: test["classes"][name] for name in labels}).T)
    st.download_button("Télécharger le rapport et les empreintes", path.read_bytes(), path.name,
                       "application/json")
