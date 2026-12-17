# Comment évaluer la partie IA du Smart IDS

Ce document accompagne la lecture de **Paper_Laaouimir.pdf**, notamment les pages 7 à 14. Adam et Mahmoud peuvent présenter cette étude comme une adaptation expérimentale. Les partitions, les paramètres et la méthode de fusion ci-dessous sont nos choix. Les chiffres proviennent des exécutions du dépôt. Le PDF de référence et les données brutes restent en dehors du dépôt.

## Ce qu’on cherche à vérifier

1. Un empilement d’arbres peut-il reconnaître des flux classés « attaque » dans un corpus de laboratoire ?
2. Le réseau convolutif reconnaît-il aussi les familles rares une fois confronté à la partition de test NSL-KDD ?
3. Peut-on compresser une connexion en apprenant sur du trafic normal puis utiliser la représentation pour classer cette connexion ?
4. Que gagne-t-on, et que perd-on, en remplaçant la règle « un seul modèle suffit » par une décision apprise ?

## Mesures obtenues

| Jeu et méthode | Test | Exactitude | F1 macro | Fausses alertes | Attaques manquées |
|---|---:|---:|---:|---:|---:|
| CICIDS2017 · empilement XGBoost | 11 333 | 99,79 % | 99,65 % | 14 | 10 |
| CICIDS2017 · CNN | 11 333 | 94,95 % | 91,77 % | 351 | 221 |
| CICIDS2017 · autoencodeurs + forêt | 11 333 | 99,63 % | 99,38 % | 23 | 19 |
| CICIDS2017 · OU logique | 11 333 | 96,82 % | 95,01 % | 356 | 4 |
| CICIDS2017 · fusion apprise | 11 333 | 99,77 % | 99,62 % | 14 | 12 |
| NSL-KDD · CNN, cinq classes | 21 833 | 75,12 % | 55,63 % | — | — |
| KDD Cup 99 · autoencodeurs + forêt | 29 117 | 99,73 % | 99,72 % | 20 | 58 |

L’exactitude correspond à la part de prédictions correctes. La précision d’une classe indique quelle proportion de ses prédictions est juste. Le rappel mesure la fraction des vrais cas retrouvés. Le F1 combine ces deux mesures. Sa moyenne macro donne le même poids à chaque classe. La ligne NSL-KDD garde les cinq classes distinctes. Les deux dernières colonnes sont réservées aux tâches binaires.

**Lecture pour la soutenance.** Sur le même test CIC, la fusion évite 342 fausses alertes par rapport au OU et laisse passer huit attaques supplémentaires. L’empilement seul manque deux attaques de moins que la fusion, à nombre de fausses alertes égal. Ce résultat ne démontre aucun avantage systématique de la fusion. Dans NSL-KDD, le CNN reconnaît seulement 416 cas R2L sur 2 836. La performance globale cache cette faiblesse.

Les trois rapports contiennent les matrices de confusion, les effectifs, les scores par classe et les empreintes SHA-256 des entrées. Les lignes des matrices représentent les observations réelles, les colonnes représentent les prédictions.

- [CICIDS2017, sélection des 27 variables, comparaison et poids de fusion](benchmarks/cic.json)
- [NSL-KDD et performances par famille](benchmarks/nsl.json)
- [KDD Cup 99 et performances binaires](benchmarks/kdd.json)

## Du papier au code

### Bloc 1 · CICIDS2017

[Source et citation demandée par le CIC](https://www.unb.ca/cic/datasets/ids-2017.html) · Sharafaldin, Lashkari et Ghorbani, *Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization*, ICISSP 2018. Nous avons utilisé une [copie publique des CSV](https://www.kaggle.com/datasets/chethuhn/network-intrusion-dataset). Les empreintes identifient la version réellement lue, sans garantir qu’elle soit identique à toutes les éditions du CIC.

Lecture en morceaux des huit CSV, 2 830 743 lignes, 78 colonnes numériques et une étiquette. Les données manquantes et infinies sont écartées. On conserve les 85 000 plus petites priorités pseudo-aléatoires, puis les 56 661 premiers vecteurs distincts de cet échantillon. Il contient 46 283 exemples bénins et 10 378 attaques. La répartition est disponible dans `sampled_labels`. Certaines attaques sont absentes ou très rares. Le modèle distingue seulement normal et attaque.

La partition stratifiée fournit 33 996 lignes pour les blocs, 11 332 pour apprendre la fusion et 11 333 pour le test. Dans chacun des trois plis internes, on apprend la standardisation et le classement Extra Trees sur les lignes d’apprentissage du pli. On retient 27 colonnes et on applique SMOTE uniquement sur ces données. SMOTE crée des exemples minoritaires interpolés. Le modèle final utilise 55 538 lignes après rééquilibrage. Ces observations générées ne sont jamais comptées dans le test.

Un arbre, une forêt aléatoire, Extra Trees et XGBoost fournissent quatre scores par flux. Le méta-classifieur XGBoost apprend sur les scores de lignes tenues à l’écart de l’entraînement de chaque pli. Les quatre modèles sont ensuite réentraînés sur les 33 996 lignes du bloc après préparation. Le numéro devant chaque nom de colonne distingue notamment les deux colonnes « Fwd Header Length » du fichier.

### Bloc 2 · NSL-KDD

Les fichiers [KDDTrain+](https://raw.githubusercontent.com/defcom17/NSL_KDD/master/KDDTrain%2B.txt) et [KDDTest+](https://raw.githubusercontent.com/defcom17/NSL_KDD/master/KDDTest%2B.txt) comptent respectivement 125 973 et 22 544 lignes. Après dédoublonnage par les 41 variables et exclusion des vecteurs du test déjà vus en apprentissage, il reste 125 957 et 21 833 lignes. La difficulté et l’étiquette sont exclues des entrées. Les trois variables catégorielles sont encodées en indicateurs. Le transformateur est ajusté sur l’apprentissage. Les valeurs numériques standardisées sont bornées entre −8 et 8.

Le CNN Keras comporte deux convolutions 1D avec 32 puis 48 filtres, réduction de dimension, abandon aléatoire, couche dense à 64 unités et sortie à cinq classes. Les classes sont Normal, déni de service, reconnaissance, accès distant vers local (R2L) et élévation de privilèges (U2R). La table d’affectation est explicite dans `GROUPS`. La convolution parcourt des colonnes dans un ordre fixe. Une ligne de ce jeu ne constitue pas une série temporelle de paquets.

### Bloc 3 · KDD Cup 99

L’[archive 10 % utilisée](https://ndownloader.figshare.com/files/5976042) contient 494 021 lignes. Après dédoublonnage par entrées, la partition stratifiée donne 116 467 lignes d’apprentissage et 29 117 de test. Même encodage tabulaire que pour NSL-KDD. Deux autoencodeurs successifs apprennent à reconstruire les représentations du **normal d’entraînement uniquement**. Ils réduisent chaque exemple à 32 puis 12 valeurs. Une forêt supervisée de 80 arbres apprend ensuite sur les représentations des deux classes d’entraînement.

### Contribution · comparer la fusion à des décisions plus simples

Une ligne NSL-KDD n’a pas de correspondance naturelle avec une ligne CIC. Pour comparer les trois blocs sur les mêmes flux, les architectures du CNN et des autoencodeurs sont aussi entraînées sur les 27 colonnes CIC avec une cible binaire. Seuls les arbres du premier bloc utilisent SMOTE. Les trois scores de chaque flux forment une ligne de la régression logistique. Celle-ci est ajustée sur la partition réservée à la fusion. Les décisions binaires utilisent 0,5, fixé avant l’évaluation. Le mode synthétique antérieur reste accessible séparément.

```mermaid
flowchart LR
  D[Flux CIC distincts] --> T[Entraînement des blocs]
  T --> X[Empilement]
  T --> C[CNN]
  T --> A[Autoencodeurs et forêt]
  X --> S[Trois scores du même flux]
  C --> S
  A --> S
  S --> O[OU logique]
  S --> L[Régression logistique sur le lot de fusion]
  O --> E[Test commun]
  L --> E
```

## Reproduire hors de la VM

Créer un environnement Python 3.12 distinct. Utiliser les fichiers déjà téléchargés dès qu’ils sont disponibles. Dans le dossier choisi, conserver `cic.zip` sans extraction, `KDDTrain.txt`, `KDDTest.txt` et `kdd99.gz`. Les liens ci-dessus pointent vers les sources utilisées. Comparer les SHA-256 aux rapports avant de comparer les scores.

```bash
python3.12 -m venv .venv-research
.venv-research/bin/python -m pip install -r requirements-research.txt
.venv-research/bin/python -m smart_ids.public_research --data data/public --dataset all
```

Sous Windows, remplacer le chemin Python du nouvel environnement par `.venv-research\Scripts\python.exe`. Pour un seul essai, choisir `--dataset cic`, `--dataset nsl` ou `--dataset kdd`. La graine est 42 et les réseaux apprennent pendant cinq époques. Les résultats locaux vont dans `reports/benchmarks/`. Streamlit lit les rapports archivés dans `docs/benchmarks/`. Le lancement d’une étude ne remplace donc pas les résultats de référence.

## Limites à annoncer

- Les partitions CIC et KDD sont aléatoires par vecteur. Les CSV CIC utilisés ne fournissent ni IP ni horodatage pour vérifier une séparation par hôte ou journée. Des flux apparentés peuvent apparaître dans les deux lots. Le test de généralisation temporelle décrit dans le [dossier de préparation](cic_ids2017_preflight.md) reste une piste distincte.
- La suppression des doublons conserve la première étiquette observée. Une seule graine a été exécutée. Les résultats peuvent varier légèrement selon le matériel et les bibliothèques.
- Ces jeux sont des bancs d’essai de laboratoire. Les pourcentages du papier, ceux de cette reproduction et ceux d’un environnement Azure ont des significations différentes. Il faudrait des événements Azure annotés et une période de test séparée pour y mesurer le rappel.
- Les journaux Azure ne donnent pas les 78 variables CIC. Le système Azure exploite ses compteurs disponibles et un profil local facultatif. Aucune colonne absente n’est remplie de zéros pour forcer une prédiction.
