# Suivre les journaux Azure dans Smart IDS

Pour installer le service autonome avec l’identité managée de la VM et un
profil local, suivre le [guide Azure](guide_azure.md). Cette page décrit
l’autre mode disponible avec une session Azure CLI déjà ouverte.

```text
VNet Flow Logs → conteneur Blob Azure → collecteur Azure CLI → dossier local → console React ou Streamlit
```

## Essai avec tes fichiers

Copie un ou plusieurs exports bruts **VNet Flow Logs** dans `data/azure_live/`.
Donne un nom distinct à chaque période, par exemple `20261120T14_nic.json`.
Lance `.venv/bin/streamlit run app.py`, ouvre **Suivi Azure en direct**,
puis renseigne les CIDR du laboratoire et la MAC de l’interface observée.
Le tableau montre le dernier événement retenu, les volumes sortants par fenêtre
de cinq minutes, les alertes et les exclusions. Les dépôts locaux sont ignorés
par Git.

Pour me fournir un échantillon, il suffit d’un ou deux `PT1H.json` représentatifs,
des CIDR à appliquer et de la MAC correspondante. Si tu anonymises les exports,
conserve la cohérence des IP et des CIDR, et garde les compteurs ainsi que la
structure des tuples. Les clés, jetons et chaînes de connexion ne sont pas nécessaires.

## Actualisation automatique

1. Dans Azure, vérifie que **Network Watcher → Flow logs** écrit des **Virtual
   Network Flow Logs** vers le conteneur `insights-logs-flowlogflowevent`.
   Repère le nom d’un blob `PT1H.json`. Copie le chemin commençant par
   `flowLogResourceID=/` jusqu’au segment qui précède `/y=`. Relève
   la MAC exacte du segment `macAddress=`, en respectant la casse.
   [Configurer les VNet Flow Logs](https://learn.microsoft.com/en-us/azure/network-watcher/vnet-flow-logs-manage)
2. Sur la machine qui héberge le tableau, authentifie Azure CLI avec `az login`
   pour un essai. Pour un service hébergé sur Azure, configure une identité
   managée et utilise `az login --identity`. Accorde **Storage Blob Data Reader**
   au périmètre du conteneur de journaux et assure la connectivité au point de
   terminaison Blob. Le collecteur utilise explicitement l’authentification Entra.
   [Authentification Azure CLI pour Blob Storage](https://learn.microsoft.com/en-us/azure/storage/blobs/authorize-data-operations-cli)
3. Depuis le projet, lance la commande avec les valeurs de ton environnement.
   L’option `--watch` renouvelle la lecture toutes les 60 secondes, sans chevauchement. Ctrl+C arrête le suivi. Omettre cette option pour une seule copie. Le collecteur lit
   l’heure UTC courante et relit l’heure précédente au début de chaque heure.
   Il publie chaque JSON complet par remplacement atomique et conserve
   l’instantané précédent si la copie échoue. Utilise un dossier par flux si
   plusieurs flux de journalisation couvrent la même MAC.
   [Commande Azure CLI de téléchargement](https://learn.microsoft.com/en-us/cli/azure/storage/blob#az-storage-blob-download)

```bash
.venv/bin/python -m smart_ids.azure_collect \
  --account NOM_DU_COMPTE_DE_STOCKAGE \
  --prefix 'flowLogResourceID=/CHEMIN_EXACT_DU_BLOB_AVANT_ANNEE' \
  --mac MAC_EXACTE_DU_BLOB --watch
```

Le tableau relit au plus six fichiers locaux, avec une limite de 20 Mio chacun.
Prévois une rotation des instantanés côté hôte selon la conservation souhaitée.
En exploitation, surveille la dernière copie réussie, les exclusions et le
retard entre l’horodatage Azure et l’affichage. Expose le tableau derrière un
accès authentifié si les journaux sont consultés par plusieurs personnes.

## Latence attendue

Le tableau se rafraîchit toutes les 15 secondes quand la vue est ouverte.
Le retard total inclut l’écriture Azure, l’intervalle de copie et le
rafraîchissement de l’écran. Microsoft documente une écriture par minute dans
Blob Storage et des mises à jour de compteurs pour les flux en cours toutes les
cinq minutes. Il s’agit donc de quasi temps réel sur journaux, avec une latence
à mesurer sur ton environnement.
[Format et fréquence des journaux](https://learn.microsoft.com/en-us/azure/network-watcher/vnet-flow-logs-overview)

## Vérifier la chaîne dans la console SOC

Ouvrir **Journaux Azure** selon le [guide de lancement](../frontend/README.md), sélectionner **Suivi du dossier Azure**, saisir le CIDR et la MAC puis cliquer sur **Démarrer le suivi**. Pour valider le raccordement au compte, comparer l’heure de dernière modification du blob, l’heure de publication locale et le dernier flux affiché sur deux mises à jour successives. Une fenêtre à zéro alerte reste compatible avec une collecte active. Vérifier le nombre d’observations et leurs horodatages.

## Passage au SIEM ou au SOAR

La console exporte les alertes issues des règles du moteur en ECS (NDJSON) ou en JSON Smart IDS. L’identifiant reste stable lors de la relecture de la même fenêtre avec le même périmètre. Pour valider un SIEM, importer un petit lot dans un index de test et retrouver chaque alerte par son identifiant. Pour un SOAR, utiliser un workflow de test qui crée un dossier avec cet identifiant comme clé de déduplication. Rejouer le lot et vérifier le nombre de dossiers. Le SIEM ou le SOAR doit disposer de son propre adaptateur d’ingestion et de ses habilitations. Les boutons de connexion sur l’écran Intégrations simulent les envois du scénario synthétique.

Pour Microsoft Sentinel, une voie possible est une table Log Analytics avec une règle de collecte et un adaptateur serveur vers l’API d’ingestion Azure Monitor. Il faut définir et vérifier le mappage du JSON vers cette table. [API d’ingestion de journaux Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/logs-ingestion-api-overview)
