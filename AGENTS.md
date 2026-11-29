# Smart IDS

Prototype étudiant local sous Python 3.13, pandas, scikit-learn et Streamlit.
Répondre et documenter en français. Garder les changements simples et explicables.

- Toutes les données de démonstration doivent porter la mention synthétique.
- L’import manuel Azure est autorisé, sans appel cloud automatique. Ne pas ajouter
  de secrets, d’automatisation AWS/Azure ou de collecte réseau sans demande.
- Les règles sont une référence explicable ; ne pas présenter un seuil comme un modèle appris.
- Conserver une génération déterministe et des tests des détections et cas sans alerte.
- Vérifier avec `.venv/bin/python -m unittest discover -s tests -v`.
- Lancer la chaîne avec `.venv/bin/python -m smart_ids.pipeline`.
- Entraîner/évaluer Isolation Forest avec `.venv/bin/python -m smart_ids.anomaly`.
- Entraîner les détecteurs d’anomalies uniquement sur le normal d’entraînement.
  Les blocs supervisés du papier utilisent les classes synthétiques d’entraînement.
  Choisir les seuils sur validation.
  Ne jamais ajuster seuils ou hyperparamètres d’après le test. Les fenêtres,
  instances et variantes doivent rester disjointes entre périodes.
- Utiliser la liste explicite des variables numériques ; exclure labels,
  identifiants, IP et périodes. Le score d’anomalie n’est pas une probabilité.
- Lancer l’interface avec `.venv/bin/streamlit run app.py`.
- `baseline/` est un snapshot à conserver ; vérifier ses empreintes sans l’écraser.
- Audit validation : `.venv/bin/python -m smart_ids.audit`. L’ancien test est
  exploratoire. Ne pas charger, scorer ou évaluer `data/synthetic_final_reserved.csv`
  avant gel explicite du protocole. Ce nouvel ensemble est réservé, non consulté.
- Adaptateur Azure : `smart_ids/azure_flow_logs.py`, guide `docs/azure_manual_import.md`.
  Exiger les CIDR du laboratoire et une MAC, signaler les exclusions et ne jamais
  imputer les champs manquants. Pas de métriques réelles sans vérité terrain.

## Reprendre le projet

- Lire `README.md` pour l’architecture et les commandes, puis `git status --short`
  pour repérer le travail local en cours.
- Smart IDS est le détecteur réseau. Le mode Smart ID Cloud est une démonstration
  synthétique d’identité avec état de session, sans authentification réelle.
- Pour le suivi Azure, lire `docs/azure_live.md`. Streamlit lit le dossier local
  `data/azure_live/`. Le collecteur Azure CLI est une commande séparée à lancer
  explicitement. Le raccordement à un compte Azure réel reste à valider.
- Pour l’expérience du papier, lancer `.venv/bin/python -m smart_ids.research`.
  Les performances disponibles portent uniquement sur des données synthétiques.
- Le rapport académique et son protocole de reproduction se trouvent dans
  `docs/rapport_academique_smart_ids.pdf`.
