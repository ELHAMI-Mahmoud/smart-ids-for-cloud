# Smart IDS sur Azure · Guide d’Adam et Mahmoud

**Commencer en une minute.** Regarder la [vidéo de 42 secondes](demo-azure.mp4). Elle montre la relecture locale d’un vrai journal Azure. Pour refaire la démonstration sans démarrer de machine, aller à la section 3. Pour installer la relève automatique, suivre les sections 4 et 5.

## 1. À quoi sert ce projet ?

Un **IDS** (*Intrusion Detection System*) est un système de détection d’intrusion. Il signale une activité qui mérite d’être vérifiée. Dans ce laboratoire il ne bloque aucune connexion.

Imagine qu’un serveur envoie beaucoup de données en cinq minutes. Le moteur affiche la quantité observée et le seuil franchi. Un transfert prévu pour une sauvegarde peut expliquer cette situation. Pour conclure à un incident, il faut vérifier ce que faisait la machine à cette heure-là.

Trois éléments sont à distinguer pendant la soutenance.

| Élément | Question posée | Où le voir |
|---|---|---|
| Règles | Combien de ports ou d’octets avons-nous observés ? | Import manuel ou suivi Azure |
| Profil IA du laboratoire | Cette période ressemble-t-elle aux périodes normales de la même VM ? | Suivi Azure, après calibration |
| Étude IA du papier | Quels modèles classent le mieux des connexions déjà étiquetées ? | Étude sur jeux publics |

## 2. Où se trouve chaque composant ?

```mermaid
flowchart TB
  subgraph V["Réseau virtuel du laboratoire · Sweden Central"]
    S["vm-ids-source · Ubuntu<br/>machine observée et moteur IDS"] <-->|"Trafic privé du laboratoire"| T["vm-ids-target<br/>machine de test"]
    N["Carte réseau de la source"]
    S --- N
  end
  N -. "Métadonnées du trafic" .-> W["Network Watcher<br/>fl-ids-source"]
  W --> B["Stockage Blob<br/>PT1H.json"]
  subgraph M["Logiciels sur vm-ids-source après installation"]
    C["Collecteur avec identité managée"] --> F["Cache privé de journaux"]
    F --> R["Règles et profil IA facultatif"]
    R --> J["Dernier rapport privé"]
    F --> U["Streamlit · 127.0.0.1:8501<br/>analyse interactive"]
  end
  B -->|"Lecture du conteneur"| C
  U -->|"Tunnel SSH"| P["Navigateur du PC"]
```

- **Groupe de ressources** · `rg-smart-ids` permet de retrouver les objets du projet. Sa région France Central concerne les métadonnées du groupe. Les VM et le réseau du laboratoire sont en Sweden Central.
- **Réseau virtuel** · `vnet-smart-ids-se` relie les machines sur le sous-réseau privé `10.20.1.0/24`. Les adresses relevées sont `10.20.1.4` pour la source et `10.20.1.5` pour la cible. Les revérifier si une carte change.
- **Périmètre observé** · `fl-ids-source` surveille la carte de la source. Il permet d’observer ses échanges avec la cible. Un échange de la cible avec un tiers qui ne traverse pas cette carte reste hors champ. Une troisième VM n’est pas nécessaire pour cette architecture.
- **Journaux** · Network Watcher écrit des métadonnées de connexions dans le stockage. Le moteur voit les adresses, les ports, le sens et les compteurs disponibles. Il ne lit ni les messages ni le contenu des fichiers. Voir le [format Microsoft des VNet Flow Logs](https://learn.microsoft.com/en-us/azure/network-watcher/vnet-flow-logs-overview).
- **Collecteur** · Il demande au stockage les exports récents de cette carte. L’identité de la VM remplace une clé enregistrée dans le code. Le droit s’applique au conteneur entier. Le filtre du logiciel sélectionne ensuite le journal et la carte.
- **Interface** · Streamlit se limite à la boucle locale de la VM. Un tunnel SSH permet de l’ouvrir dans le navigateur du PC. Ne pas exposer le port 8501 sur Internet. La [console React](../frontend/README.md) reste une autre interface disponible sur installation distincte.

### Le parcours d’une mesure

```mermaid
sequenceDiagram
  participant A as VM source
  participant B as VM cible
  participant N as Network Watcher
  participant S as Stockage
  participant I as Collecteur et IDS
  participant D as Tableau
  A->>B: Échange du laboratoire
  N->>S: Mise à jour du journal horaire
  loop Environ chaque minute
    I->>S: Lister les fichiers récents de la carte
    S-->>I: Noms et versions
    opt Nouvelle version
      I->>S: Lire le JSON modifié
      S-->>I: Flux et compteurs
      I->>I: Valider et publier le fichier complet
    end
    I->>I: Analyser et enregistrer le dernier rapport
  end
  D->>I: Relire le cache local pendant le suivi
  I-->>D: Fenêtres, exclusions et alertes
```

La publication par Azure peut arriver avec retard. Une actualisation du navigateur toutes les 15 secondes ne signifie donc pas que de nouveaux événements seront disponibles toutes les 15 secondes.

## 3. Faire la démonstration hors ligne

Depuis la racine du dépôt avec les dépendances applicatives installées, lancer `python -m streamlit run app.py --server.address 127.0.0.1`, puis ouvrir [le tableau local](http://127.0.0.1:8501).

1. Choisir **Import Azure manuel**. Sélectionner le fichier privé `PT1H.json` exporté depuis le conteneur.
2. Pour l’ancien fichier du laboratoire, entrer uniquement `10.20.1.4/32`. Le suffixe /32 sélectionne une seule machine. Saisir la MAC de sa carte indiquée dans le dossier `macAddress=…` de l’export. La MAC identifie ici la carte à observer.
3. Lire **Diagnostic d’import**. Le programme écarte les doublons, les débuts de flux sans compteurs (B) et les flux refusés (D). Les mises à jour (C) et les fins (E) avec compteurs exploitables sont analysées. Les lignes invalides sont signalées. Inclure les deux IP dans le périmètre rendrait les échanges source-cible internes et donc exclus.
4. Lire **Indicateurs** puis **Alertes par règles**. Chaque période est une fenêtre fixe UTC de cinq minutes, par exemple de 15 h 30 incluse à 15 h 35 exclue. Les compteurs sont rattachés à l’heure de la mise à jour.
5. Ouvrir **Étude sur jeux publics** puis comparer les lignes « OU » et « Fusion apprise ». Expliquer la différence entre détection sur le laboratoire et mesure sur un jeu étiqueté.

| Observation dans l’archive du 22 novembre 2026 à 15 h 30 UTC | Interprétation |
|---|---|
| 103 entrées, 28 débuts, 47 refus, 28 mesures retenues, 0 invalide | Les refus ne sont pas intégrés au calcul du volume. |
| 20 ports distincts sur une même destination | Seuil inclusif de 20. Le nom « Scan de ports » décrit une hypothèse à examiner. |
| 84 117 585 octets sortants | Le total des destinations dépasse les 50 000 000 octets. Ce chiffre ne donne pas le volume vers la cible seule. |
| 1 fenêtre active | Il manque un historique normal vérifié pour entraîner le profil de cette carte. |

Pour obtenir la même sortie que la vidéo, remplacer `VOTRE_MAC` par la MAC de l’export. Depuis PowerShell sur le PC, avec Python activé dans l’environnement du projet, exécuter la ligne suivante.

```powershell
python -m smart_ids.azure_monitor --input "$HOME\Downloads\PT1H.json" --cidr 10.20.1.4/32 --mac VOTRE_MAC
```

La [trace du terminal](demo-azure.cast) contient uniquement le résumé produit. La vidéo espace les étapes pour faciliter la lecture. Ni le fichier brut ni les identifiants Azure du compte ne sont fournis.

## 4. Retrouver les ressources dans le portail

| Ce que je veux faire | Chemin à suivre |
|---|---|
| Voir les deux VM | Portail Azure → Groupes de ressources → rg-smart-ids → Vue d’ensemble |
| Connaître l’état et l’IP publique | vm-ids-source → Vue d’ensemble → Bases |
| Retrouver l’adresse privée et la MAC | nic-ids-source → Vue d’ensemble ou Propriétés |
| Vérifier le journal | Network Watcher → Journaux de flux → fl-ids-source → cible, état et compte de stockage |
| Voir les fichiers horaires | Compte de stockage indiqué par le journal → Stockage de données → Conteneurs → insights-logs-flowlogflowevent → flowLogResourceID=… → année, mois, jour, heure UTC → m=00 → macAddress=… → PT1H.json |
| Vérifier l’identité | vm-ids-source → Menu Service → Paramètres → Identité → Attribuée par le système |
| Vérifier la lecture | Conteneur de journaux → Contrôle d’accès (IAM) → Attributions de rôles → rechercher vm-ids-source |
| Exécuter une vérification sans SSH | vm-ids-source → Menu Service → Opérations → Exécuter une commande → RunShellScript |

Pour une simple relecture, les VM peuvent rester désallouées. Pour la collecte continue, la source doit fonctionner. Démarrer la cible uniquement pour vérifier des échanges entre les deux. Si le portail indique **AllocationFailed**, vérifier le détail de l’erreur. Une pénurie régionale de capacité peut empêcher le démarrage malgré un solde disponible. Vérifier le tarif et les quotas avant tout changement de taille.

## 5. Installer ou mettre à jour sur la VM source

Le dépôt fournit les scripts d’installation. La présence du code sur GitHub ne prouve pas que la VM exécute cette version. Les contrôles en fin de section confirment l’état du déploiement.

### Avant de lancer

Utiliser un compte autorisé à affecter une identité à la VM et à attribuer un rôle au conteneur de journaux. La VM Ubuntu doit disposer de Git, curl, Python 3 avec venv, systemd et de l’agent Azure opérationnel. La sortie HTTPS vers GitHub, PyPI et le stockage doit fonctionner. Un ancien Streamlit sur 8501 bloque volontairement le remplacement. Identifier son propriétaire avec `sudo ss -lntp 'sport = :8501'` avant de fermer l’ancienne instance.

### Une seule procédure depuis Azure Cloud Shell

Ouvrir **Cloud Shell → Bash**, sélectionner l’abonnement du laboratoire et conserver le nom du compte de stockage sans son suffixe DNS. Dans un dossier neuf, lancer les lignes ci-dessous. Vérifier le commit et les scripts avant de les exécuter. Lors d’une mise à jour dans un clone propre, utiliser `git pull --ff-only origin main` puis relancer le script.

```bash
az account show --query name -o tsv
git clone --depth 1 --branch main https://github.com/ELHAMI-Mahmoud/smart-ids-for-cloud.git
cd smart-ids-for-cloud
git log -1 --oneline
read -rp "Nom du compte de stockage du journal : " STORAGE
bash deploy/from-cloud-shell.sh rg-smart-ids vm-ids-source "$STORAGE" fl-ids-source
```

Le script vérifie le démarrage, repère la première interface, récupère son IP et sa MAC et active l’identité système si nécessaire. Il attribue **Storage Blob Data Reader** au seul conteneur. Il utilise ensuite [Azure Run Command](https://learn.microsoft.com/en-us/cli/azure/vm/run-command?view=azure-cli-latest) pour récupérer sur la VM le commit vérifié et lancer l’installation. Le rôle peut prendre du temps à se propager. [Détails des droits sur les blobs](https://learn.microsoft.com/en-us/azure/storage/blobs/assign-azure-role-data-access).

Le code est copié dans une nouvelle version sous `/opt/smart-ids/releases`. Le lien `/opt/smart-ids/current` pointe sur la version active. Le répertoire de l’ancienne évaluation reste distinct. Les services tournent avec le compte Linux `smartids`. L’installation ne change ni les règles réseau ni la taille de la machine.

### Vérifier séparément le tableau et les données

Dans le terminal SSH de la VM ou dans **RunShellScript**, lancer ces contrôles.

```bash
sudo systemctl is-active smart-ids-dashboard.service smart-ids-collect.timer
curl -fsS http://127.0.0.1:8501/_stcore/health
sudo journalctl -u smart-ids-collect.service -n 25 --no-pager
sudo stat /var/lib/smart-ids/latest.json
```

- Les deux états attendus sont `active`. La réponse HTTP attendue est `ok`. Ces contrôles confirment l’interface et la planification.
- Le journal doit ensuite indiquer combien de fichiers sont disponibles, combien sont actualisés et combien de mesures sont retenues. Le service de relève se termine après chaque passage. Le minuteur le relance.
- Vérifier l’heure `latest` du rapport ou **Dernier événement retenu** dans le tableau. Un ancien rapport peut rester présent après une erreur. Une absence de nouvelles données ne prouve pas que le réseau est sain.
- Le cache privé `/var/lib/smart-ids/inbox` conserve les instantanés horaires. Les versions inchangées ne sont pas téléchargées à nouveau. Le suivi affiche jusqu’à six fichiers. Le rapport privé `latest.json` est remplacé à chaque analyse réussie. La rétention du stockage Azure et celle des copies locales sont distinctes. Surveiller le disque et appliquer la politique de conservation du laboratoire aux copies locales.

### Ouvrir le tableau depuis Windows

Dans **PowerShell du PC**, remplacer `IP_PUBLIQUE_SOURCE` par l’IP actuelle de la source. Utiliser une règle SSH entrante TCP 22 limitée à l’IP publique du poste autorisé. Le changement Wi-Fi → partage mobile peut modifier cette IP. Conserver la clé privée sur le PC.

```powershell
ssh -N -o ExitOnForwardFailure=yes -i "$HOME\.ssh\smart-ids-azure" -L 8501:127.0.0.1:8501 azureuser@IP_PUBLIQUE_SOURCE
```

Garder la fenêtre ouverte. Ouvrir [http://127.0.0.1:8501](http://127.0.0.1:8501) sur le PC. Choisir **Suivi Azure en direct**, contrôler le /32 et la MAC, puis **Suivre ce périmètre**. Un terminal silencieux avec `-N` est normal. Fermer le tunnel avec Ctrl+C.

## 6. Quand l’IA du laboratoire est-elle prête ?

Le profil local apprend cinq valeurs par période active. Il compte les mesures, les ports et les destinations sortantes, le maximum de ports vers une destination et le volume sortant. Les IP et la MAC délimitent le périmètre. Le modèle ne les utilise pas comme variables numériques.

1. Identifier une période normale **terminée et vérifiée**. Écarter les tests de détection, les incidents connus et les fenêtres qui déclenchent déjà les règles. Attendre au moins 50 fenêtres actives variées, soit au minimum 4 h 10 de fenêtres. Plusieurs journées représentatives sont préférables.
2. Se connecter en SSH. Renseigner deux heures UTC alignées sur cinq minutes. Le début est inclus, la fin est exclue. La commande suivante reprend les paramètres du service. La lancer seulement après avoir confirmé le contexte de la période.
3. Les 80 % de fenêtres les plus anciennes servent à l’apprentissage. Les 20 % suivantes calibrent le seuil au 95e centile. Les scores concernent uniquement les fenêtres ultérieures. Avec dix fenêtres de calibration, ce seuil est grossier.

```bash
sudo bash
cd /opt/smart-ids/current
source /etc/smart-ids.conf
read -rp "Début UTC (AAAA-MM-JJTHH:MM:00Z) : " DEBUT
read -rp "Fin UTC (AAAA-MM-JJTHH:MM:00Z) : " FIN
sudo -u smartids /opt/smart-ids/venv/bin/python -m smart_ids.azure_baseline train \
  --input "$SMART_IDS_INBOX" --cidr "$SMART_IDS_CIDR" --mac "$SMART_IDS_MAC" \
  --profile "$SMART_IDS_PROFILE" --start "$DEBUT" --end "$FIN" --confirm-normal
exit
```

Une Isolation Forest cherche les périodes faciles à isoler du reste du trafic. Le score n’est pas une probabilité d’attaque. Les deux plus grands écarts standardisés à la médiane aident à comprendre ce qui a changé. Ils ne démontrent pas la cause de la décision. En l’absence de profil compatible, les règles restent disponibles.

## 7. Dépanner et terminer une séance

| Symptôme | Vérification utile |
|---|---|
| SSH expire | Vérifier l’état de la VM, son IP publique et la règle entrante limitée à l’IP du PC. L’adresse privée 10.20.1.4 nécessite une liaison au réseau privé. |
| Le port 8501 local est occupé | Remplacer le premier 8501 de la commande par 18501 et ouvrir le port 18501 dans le navigateur du PC. |
| Le tableau s’ouvre sans données | Examiner la date du fichier dans le conteneur, la MAC et le journal du service. Le collecteur relit l’heure actuelle et la précédente. Pour une archive plus ancienne, utiliser l’import manuel. |
| Refus de lecture ou erreur d’identité | Vérifier l’identité système de la VM, le rôle au niveau du bon conteneur, le réseau du stockage puis la propagation des droits. |
| Aucune alerte | Regarder les mesures retenues, les sens et les seuils. Il peut s’agir d’une période normale ou d’un périmètre mal sélectionné. |
| Aucun score IA | Vérifier la compatibilité du profil, la date de fin de calibration et la présence de mesures plus récentes. |

Pour suspendre les services, utiliser `sudo systemctl disable --now smart-ids-collect.timer smart-ids-dashboard.service` et laisser finir la relève en cours. Pour les réactiver, utiliser `sudo systemctl enable --now smart-ids-collect.timer smart-ids-dashboard.service`. Pour arrêter le calcul Azure après la séance, utiliser **Arrêter** dans le portail et vérifier **Arrêté (désalloué)**. Les disques et le stockage peuvent continuer à consommer des crédits. Contrôler l’expiration de l’essai avant la soutenance. Ne jamais partager le fichier privé, une clé ou un rapport contenant les adresses du laboratoire dans le dépôt public.

Pour les détails de l’apprentissage et les chiffres de soutenance, lire [le protocole de l’étude publique](etude_publique.md).
