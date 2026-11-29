# Import manuel Azure Network Watcher

1. Récupérer manuellement un export JSON de **Virtual Network Flow Logs** depuis
   le conteneur `insights-logs-flowlogflowevent` du compte de stockage du laboratoire.
   Les fichiers horaires sont nommés `PT1H.json`.
   [Guide Microsoft Learn](https://learn.microsoft.com/en-us/azure/network-watcher/vnet-flow-logs-powershell)
2. Lancer `.venv/bin/streamlit run app.py` et ouvrir **Import Azure manuel**.
3. Saisir les CIDR des hôtes analysés et la MAC d’une seule interface de charge
   de travail. Importer des fichiers provenant du même flux de journalisation,
   sur une interface sans transit ni translation d’adresses.
4. Contrôler les diagnostics avant d’interpréter les indicateurs et les alertes.
   Les fichiers sont sélectionnés et traités localement, sans authentification cloud.

Le lecteur accepte les enregistrements `FlowLogFlowEvent` de versions 4 et 5
(jusqu’à 20 Mio par fichier). Les états `C` et `E` fournissent des compteurs
incrémentaux depuis la mise à jour précédente et sont retenus si leurs champs
sont complets et le sens cohérent avec le périmètre. Les débuts, refus,
doublons du lot, flux internes, hors périmètre ou enrichis avec des champs
Private Link/NAT restent au diagnostic.
[Schéma Microsoft des VNet Flow Logs](https://learn.microsoft.com/en-us/azure/network-watcher/vnet-flow-logs-overview)

Les compteurs sont affectés à la fenêtre UTC contenant l’horodatage du tuple.
Cette convention peut déplacer des volumes entre fenêtres. Les indicateurs
et règles utilisent les octets source → destination. Les compteurs de retour
sont conservés à l’import et ne participent pas aux indicateurs. Le nombre de
lignes retenues compte les mises à jour, éventuellement plusieurs pour une
même connexion. Une fenêtre vide dans un intervalle de 30 secondes signifie
qu’aucune ligne retenue n’y a été observée.

Les règles affichent les seuils historiques de 20 ports distincts par
destination et 50 millions d’octets sortants par hôte en cinq minutes.
L’option d’inférence affiche des scores de modèles entraînés et calibrés sur
données synthétiques. Les différences de collecte et de distribution limitent
leur interprétation. Le tableau Azure ne calcule aucune métrique de performance.
