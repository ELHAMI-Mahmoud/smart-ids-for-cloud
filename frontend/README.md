# Smart IDS · Console SOC Azure

Les pages principales de la console partagent les journaux VNet du laboratoire. À la première ouverture, la vue d’ensemble lit le dossier local `data/azure_live/` avec le périmètre du PT1H fourni (hôte `10.20.1.4/32`, MAC `7C:1E:52:8D:EB:C4`). Le formulaire **Journaux Azure** permet de changer ce périmètre ou d’importer un fichier. Les alertes, les fenêtres, les hôtes et les exports portent alors sur le lot choisi.

La vue d’ensemble affiche les observations retenues, les alertes par règles, le volume sortant et les exclusions. La liste des flux présente les 200 observations retenues les plus récentes. Les totaux portent sur le lot complet. Le mode suivi relit le dossier toutes les 15 secondes. L’import manuel et la mise en pause conservent un instantané d’analyse dans le stockage de session de l’onglet, y compris les lignes de flux affichées. Fermer l’onglet termine cette session.

Le scénario pédagogique synthétique et son triage simulé sont accessibles séparément sous `/demo/`. Les anciens identifiants de démonstration se consultent sous `/demo/alertes/`.

## Lancement

Depuis la racine, avec Python 3.13 dans `.venv` et Node.js 22.12+ :

```bash
.venv/bin/python -m pip install -r requirements.lock.txt
(cd frontend && npm ci && npm run build)
.venv/bin/python -m smart_ids.azure_console
```

Ouvrir [Journaux Azure](http://127.0.0.1:8765/azure). Garder le terminal ouvert pendant l’import. En développement sous Linux, `npm run dev` depuis `frontend/` démarre l’API locale si nécessaire et affiche l’URL Vite. Le lanceur utilise `curl` et le Python du dépôt. Si un ancien aperçu affiche « API locale indisponible », ouvrir directement le lien Journaux Azure ci-dessus sur la machine du serveur.

Si la commande indique « Smart IDS fonctionne déjà », ouvrir directement l’adresse affichée. Pour une VM distante, exécuter `ssh -N -L 18765:127.0.0.1:8765 utilisateur@hote` **sur le poste du navigateur**, en remplaçant `utilisateur@hote` par la destination SSH de la VM qui héberge la console. Garder le tunnel ouvert et utiliser [Journaux Azure via SSH](http://127.0.0.1:18765/azure).

- **Import manuel** — choisir le fichier VNet Flow Logs v4/v5 (20 Mio maximum), saisir le CIDR et la MAC, puis cliquer sur « Analyser le fichier ». Le traitement s’effectue en mémoire. Les diagnostics comptabilisent les données exclues.
- **Suivi du dossier Azure** — renseigner le même périmètre et démarrer le suivi. La page relit les six fichiers les plus récents de `data/azure_live/` toutes les 15 secondes. Pour alimenter ce dossier depuis le stockage Azure, suivre le [guide de collecte](../docs/azure_live.md).
- **Sortie des alertes Azure** — ECS produit un événement JSON par ligne avec `@timestamp` (début de fenêtre), `event.id/kind/module/dataset`, `rule.name`, `source.ip`, `destination.ip` si précise et la mesure, le seuil et l’unité sous `smart_ids`. L’export JSON conserve les alertes et leurs identifiants dans l’enveloppe `smart_ids.alerts.v1`. Un système local peut lire le lot courant via `GET /api/azure/live?cidrs=…&mac=…`. L’envoi à une destination SIEM ou SOAR reste à raccorder.

Le serveur écoute sur la boucle locale, sans authentification. Les décisions de triage de /demo/ sont enregistrées dans le navigateur. Pour réinitialiser ce scénario sur l’origine de la console :

```js
localStorage.removeItem('smart-ids:soc:v1:laboratoire')
location.reload()
```

## Parcours du scénario pédagogique (/demo/)

Choisir une gravité dans la vue d’ensemble, ouvrir une alerte et consulter ses preuves. Une décision motivée est enregistrée dans le détail et le journal d’audit. Les décisions « Vrai positif » et « Faux positif » ferment l’alerte. La liste permet aussi de créer un dossier pour plusieurs alertes cochées. Le dossier et les résultats des playbooks sont accessibles dans le détail de chaque alerte concernée.

La période porte sur la date des événements. Une alerte corrélée apparaît dès qu’elle possède une occurrence dans la période. Le détail retrace son historique complet. Les liens directs, filtres, tri et pagination sont portés par l’URL. Les scores et enrichissements sont synthétiques. Ces conventions de corrélation et de qualification s’appliquent au scénario pédagogique.

## Adaptateur et formats du scénario synthétique

`src/api/types.ts` définit `Client`, les commandes, les contrats REST et de notification. `src/api/client.ts` est le point de branchement de l’adaptateur. Un futur service peut implémenter `read(tenant)` par GET et `execute(tenant,role,command,requestId)` par POST. Le serveur devra dériver les habilitations de la session authentifiée et traiter l’identifiant de requête de manière idempotente. Le mock persiste les modifications par tenant et vérifie les permissions dans chaque mutation.

Les téléchargements de la liste couvrent les lignes cochées ou, en l’absence de sélection, tous les résultats filtrés de la période. Les connecteurs simulent des transports. Les formats exportés sont des sous-ensembles de démonstration :

| Format | Champs émis |
| --- | --- |
| EVE · NDJSON | Événements Suricata synthétiques uniquement, timestamp, event_type, src_ip, dest_ip, proto, alert.signature et rev. |
| ECS · NDJSON | @timestamp, event.id, event.dataset, source.ip, destination.ip, rule.name et organization.id. |
| OCSF · NDJSON | class_uid, category_uid, time, finding_info.uid et title, metadata.uid et cloud.account.uid. |
| CEF · texte | En-tête Smart IDS, identifiant et nom de règle, gravité 1–10, src, dst, externalId et rt. |

## Vérification navigateur

Depuis la racine, avec la console locale en marche, Chromium dans `/usr/bin/chromium` et Playwright installé pour `python` :

```bash
(cd frontend && npm test && npm run build)
.venv/bin/python -m unittest discover -s tests -v
python frontend/tests/browser.py
```

Le test navigateur vérifie le triage, l’audit, la persistance, les exports, l’import VNet synthétique, deux lectures successives du dossier et les routes à 390 px. Il régénère les captures sur un fichier de test synthétique avec la préférence système sombre et le thème clair de la console.

Les captures sont enregistrées localement dans `frontend/docs/overview-desktop.png` et `frontend/docs/overview-mobile.png`.
