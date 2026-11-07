# Carte des conflits

Projet data du cours d'ingénierie DevOps (rendu avant mi-décembre 2026). Il s'agit d'une chaîne automatisée qui **récupère** des données de conflits, les **prépare**, **contrôle leur qualité** et les **affiche** sur une carte. L'idée est de se rapprocher le plus possible du concept du site "https://guerillamap.com" dans le cadre du projet.

**Ambition** : croiser les conflits armés, les ressources stratégiques (cobalt, uranium, terres rares…) et les dépendances économiques des pays, pour répondre à trois questions :
- Où se produisent les conflits violents ?
- Quelles ressources sont présentes dans ces territoires ?
- Existe-t-il un lien géographique ou statistique entre ressources et intensité des conflits ?

Une corrélation ne prouve pas une causalité : la présence de cobalt dans une zone en conflit ne signifie pas que le cobalt est à l'origine du conflit.

**Étape en cours : couche 1 (conflits seuls).** L'application affiche des événements de conflit **vérifiés**, toujours actifs et sans faits divers. Ils apparaissent en icônes colorées selon leur code CAMEO, avec des filtres temporels et un lien vers l'article source.

> **Documentation complète : [docs/README.md](docs/README.md)** : ce qui a été fait dans son ensemble, avec un lien vers le détail de chaque chantier.

> **État actuel (branche `deploiement-html`, 06/11/2026).** L'interface est une **page HTML** (`site/`, carte Leaflet) servie par un petit serveur Python (`python/serveur.py`, bibliothèque standard seulement), alimentée toutes les 15 minutes par les conflits de [GDELT](https://www.gdeltproject.org/) **après toutes les règles de nettoyage** (`python/mise_a_jour.py` puis `python/carte_donnees.py`) : filtres, relocalisation, score de pertinence, statut de validation. Pas de Streamlit. Les corrections et leurs mesures sont dans [docs/](docs/), à commencer par [docs/qualite/FRAGILITES.md](docs/qualite/FRAGILITES.md) et [docs/projet/JOURNAL_DECISIONS.md](docs/projet/JOURNAL_DECISIONS.md).

## Prérequis

- Linux, macOS, ou Windows avec Git Bash (ou WSL), avec `bash`
- **Soit** Docker (démon lancé), **soit** Python 3.10 ou plus récent avec le module `venv`
- Une connexion internet : données GDELT, fond de carte, bibliothèque Leaflet
- Aucune dépendance Python à installer (`requirements.txt` ne contient aucune bibliothèque externe)
- Optionnel : identifiants ACLED et/ou UCDP dans l'environnement, pour le statut « confirmé » ([docs/pipeline/STATUTS.md](docs/pipeline/STATUTS.md))

## Lancer l'application

```bash
git clone <dépôt> && cd <dépôt>
./deploy.sh
```

Puis ouvrir <http://localhost:8080/>. `Ctrl+C` arrête tout.

Le site a **deux pages** : la **carte** (`/`) et le **tableau de bord** (`/dashboard.html`). Le thème clair ou sombre suit le système, ou se choisit avec le bouton ☾/☀ de l'en-tête (le choix est mémorisé).

| Commande | Effet |
|---|---|
| `./deploy.sh` | Docker si le démon répond, sinon environnement virtuel local |
| `./deploy.sh docker` | construit l'image, lance le conteneur |
| `./deploy.sh local` | crée `.venv`, installe `requirements.txt`, lance le serveur |
| `./deploy.sh stop` | arrête le conteneur |
| `./deploy.sh local --smoke` | démarre, vérifie que l'application répond, s'arrête (code 0 si tout va bien) |
| `PORT=8081 ./deploy.sh` | autre port |
| `bash lancer.sh` | raccourci historique de `./deploy.sh local` |

**Ce que fait `./deploy.sh local`** : cherche Python 3.10+, crée `.venv`, installe `requirements.txt` (seulement s'il a changé), télécharge les premières données (3 h, pour démarrer vite), lance la mise à jour complète (24 h) en arrière-plan toutes les 15 minutes, puis le serveur HTML, et attend qu'il réponde sur `/sante`.

**Mise à jour des données** : `python/mise_a_jour.py` (lancé par `maj.sh`) télécharge par requêtes HTTPS les fichiers GDELT des 24 dernières heures (verrou, 3 essais au plus par fichier), applique les règles de `python/regles.py` et écrit `data/app/conflits.json`. Un passage seul : `UNE_FOIS=1 bash maj.sh`.

**Appel d'API** : à chaque mise à jour, `python/api_gdelt.py` pose une question à l'**API REST publique de GDELT** (articles des dernières 24 h portant le thème « conflit armé ») et écrit `data/app/presse.json`, affiché dans le panneau « Dans la presse » de la page. Une seule requête par passage (GDELT en tolère une toutes les 5 secondes) ; si le service refuse ou n'est pas joignable, la mise à jour continue et la page affiche que le service est indisponible. Désactivable avec `API_GDELT=0`.

**La carte** : chaque événement est un point sur un fond gris, coloré selon son statut (corroboré en bleu, confirmé en orange, non vérifié en gris). Des cases à cocher filtrent par statut et par pertinence. Un clic affiche le titre, le lieu, la date, les acteurs, le score, le nombre de sources et un lien vers l'article.

**Le tableau de bord** : une rangée de filtres (pertinence, validation, période) qui règlent tout le reste ; un chiffre phare et quatre tuiles ; les pays les plus cités ; les évènements par heure ; la répartition par statut ; les sites qui publient le plus ; la réponse de l'API (« Dans la presse ») ; les évènements les mieux notés. Chaque graphique a une infobulle et une **version en tableau** (bouton « Voir en tableau »). Les graphiques sont écrits à la main en HTML et SVG, sans bibliothèque. Les deux pages relisent les données chaque minute.

Pour un serveur public (nginx, systemd) : [docs/deploiement/DEPLOIEMENT.md](docs/deploiement/DEPLOIEMENT.md).

## Organisation des fichiers

```
projet/
├── README.md                     ce fichier : présentation, lancement, organisation
├── docs/                         TOUTE la documentation (vue d'ensemble : docs/README.md)
│   ├── README.md                 ce qui a été fait dans son ensemble, avec les liens vers le détail
│   ├── pipeline/                 le traitement des données : pays, relocalisation, filtres, zones, score, statuts, foyers
│   ├── qualite/                  fragilités, validation, critères d'étiquetage, tests, données
│   ├── deploiement/              interface, mise en ligne, avancement de la consigne du cours
│   ├── projet/                   journal des décisions, état d'origine, plan GKG
│   └── reference/                cahier des charges, variables GDELT, analyse initiale, foyers, premières pistes
│
├── deploy.sh                     déploiement en une commande (Docker ou environnement virtuel)
├── Dockerfile, docker-compose.yml, .dockerignore, docker/entrypoint.sh   conteneur
├── lancer.sh                     raccourci vers ./deploy.sh local
├── maj.sh                        lance python/mise_a_jour.py (boucle de 15 min ou UNE_FOIS=1)
├── site/                         l'interface HTML : index.html, carte.js, style.css
├── deploiement/                  nginx.conf, carte-maj.service, carte-maj.timer (le guide : docs/deploiement/DEPLOIEMENT.md)
├── requirements.txt, .python-version, .github/workflows/tests.yml
│
├── python/                       code Python (bibliothèque standard uniquement)
│   ├── gdelt_schema.py           module : noms des 61 colonnes, colonnes retenues
│   ├── regles.py                 module : filtres, relocalisation, catégories d'acteurs, score, pertinence
│   ├── lecture.py                module : lecture des fichiers GDELT (lignes mal formées ignorées)
│   ├── titres.py                 module : titre lisible tiré de l'adresse d'un article
│   ├── validation.py             module : statuts non_verifie / corrobore / confirme, conflits absents de GDELT
│   ├── historique_zones.py       module : historique persisté des jours de combat par zone (30 jours)
│   ├── references.py             clients des API ACLED et UCDP (identifiants dans l'environnement)
│   ├── centres_pays.py           centres de pays de référence (API Wikidata) -> ref/centres_pays.csv
│   ├── serveur.py                serveur HTTP de l'interface (bibliothèque standard, en-têtes de sécurité, /sante)
│   ├── mise_a_jour.py            téléchargement GDELT (verrou, essais limités) puis calcul des données
│   ├── api_gdelt.py              appel de l'API REST de GDELT (panneau « Dans la presse »)
│   ├── carte_donnees.py          données de la carte : data/app/conflits.json et absents.json
│   ├── recalibrer.py             recalibrage du score (réglage puis test unique)
│   ├── manifeste.py              manifeste SHA-256 d'un corpus, et vérification
│   ├── analyse_gdelt.py          analyse d'un dossier de fichiers GDELT → rapport Markdown
│   ├── echantillon_calibrage.py  tirage de 100 événements à classer à la main
│   ├── evaluer_calibrage.py      précision et rappel du score d'après le classement manuel
│   ├── construire_ref_pays.py    construit ref/pays.csv (liste blanche officielle + corrections + alertes)
│   ├── diagnostic_relocalisation.py   où partent les évènements relocalisés
│   ├── mesure_filtre_crime.py    compare les variantes du filtre « criminalité locale »
│   ├── mesure_fenetre_zone.py    compare le score selon la taille du lot (fenêtre fixe des zones)
│   ├── echantillon_validation.py tire le 2e échantillon (autre moment, stratifié, à annoter à l'aveugle)
│   ├── evaluer_validation.py     précision et rappel pondérés avec intervalles, accord entre annotateurs
│   ├── statistiques.py           intervalle de Wilson, rééchantillonnage par article, kappa
│   ├── export_filtre.py          exporte les événements écartés par le nettoyage, avec le motif, à relire
│   ├── export_decisions_lieu.py  exporte les décisions de relocalisation et leurs indices, à annoter
│   ├── mesure_relocalisation.py  compare les conditions de relocalisation (A1, A2) sur les données et le calibrage
│   └── synthese.py               regroupe les événements en foyers de conflit et les résume
├── ref/
│   ├── pays.csv                  pays : code CAMEO, code FIPS, nom, centre (relocalisation)
│   ├── pays_corrections.csv      corrections manuelles de pays.csv (Palestine, Soudan du Sud…)
│   ├── pays_a_verifier.csv       codes pays douteux à relire (vide si tout est cohérent)
│   ├── centres_pays.csv          centres de pays Wikidata (versionné ; la carte n'appelle pas l'API)
│   ├── mots_pays.csv             mots qui indiquent un pays dans une adresse (relocalisation)
│   ├── manifestes/               liste figée (taille, SHA-256) des fichiers des corpus utilisés
│   └── CAMEO.country.txt, FIPS.country.txt   tables officielles GDELT (copies)
├── tests/
│   ├── test_ref_pays.py          tests de la table des pays : python3 -m unittest discover -s tests
│   ├── test_regles.py            tests du score, des acteurs, des filtres, des blogs et des titres
│   ├── test_scripts.py           syntaxe des scripts bash, compilation Python, parcours complet sur données fabriquées
│   ├── test_statistiques.py      tests des intervalles et du kappa
│   ├── test_validation.py        tests des statuts et des clients ACLED/UCDP (API simulées)
│   ├── test_carte.py             tests des données de la carte et de la sécurité du site
│   ├── test_synthese.py          tests des résumés LLM (modèle simulé)
│   ├── test_part_zone.py         tests de la fenêtre fixe de persistance des zones
│   ├── test_filtre_crime.py      tests du filtre « criminalité locale » (mots entiers, zones de violence armée)
│   └── test_relocalisation.py    tests des conditions de relocalisation (A1, A2) et des deux lieux (A4)
├── scripts/
│   └── telecharger_echantillon.sh   téléchargement de fichiers GDELT pour l'analyse
├── calibrage/
│   ├── echantillon_100_annote.csv   100 événements classés à la main
│   ├── echantillon_validation.csv   150 événements du 2e échantillon (27/10-05/11), annotateur2 rempli
│   ├── echantillon_validation2.csv  150 événements du 3e échantillon (13-19/10), annotateur2 rempli
│   └── echantillon_validation*_cles.csv  strates, poids, scores (ne pas ouvrir avant la fin)
│
├── donnees/                      généré : fichiers GDELT bruts des dernières 24 h (carte)
└── data/                         généré : données d'analyse
    ├── analyse/recent/           216 fichiers GDELT bruts (9 jours)
    ├── analyse/mensuel/          92 fichiers GDELT bruts (24 mois)
    ├── analyse/rapport_*.md      rapports détaillés de l'analyse
    ├── calibrage/brut/           fichiers bruts d'où vient l'échantillon
    └── synthese/foyers.csv       foyers de conflit (carte synthétique)
```

### Documentation de référence (`docs/reference/`)

La vue d'ensemble de ce qui a été fait est dans [docs/README.md](docs/README.md) ; les documents ci-dessous sont la référence technique d'origine.

| Fichier | Contenu | À lire quand… |
|---|---|---|
| [SKILL.md](docs/reference/SKILL.md) | Objectifs, architecture cible du pipeline, étapes, règles du projet, planning | On se demande ce qu'il reste à construire |
| [info_var.md](docs/reference/info_var.md) | Les 61 colonnes GDELT, les tables de codes CAMEO, les colonnes retenues, le score de pertinence | On touche au nettoyage ou au score |
| [analyse_gdelt.md](docs/reference/analyse_gdelt.md) | Étapes et résultats de l'analyse, calibrage manuel, règles révisées | On veut savoir pourquoi les règles sont ce qu'elles sont |
| [synthese_conflits.md](docs/reference/synthese_conflits.md) | Regroupement en foyers de conflit, résumés par un LLM gratuit (Ollama) | On travaille sur la carte synthétique |
| [solutions-filtrage-donnees.md](docs/reference/solutions-filtrage-donnees.md) | Premières pistes pour écarter les faits divers et suivre les conflits durables | Pour l'historique des idées |

Ordre de lecture conseillé : README → [docs/README.md](docs/README.md) → SKILL → info_var → analyse_gdelt.

### Prototype de la carte (racine)

| Fichier | Rôle |
|---|---|
| `deploy.sh` | Point d'entrée du déploiement (Docker ou `.venv`), voir plus haut |
| `lancer.sh` | Raccourci vers `./deploy.sh local` |
| `maj.sh` | Lance `python/mise_a_jour.py` toutes les 15 min (ou une fois avec `UNE_FOIS=1`) |
| `site/index.html`, `site/carte.js`, `site/style.css` | Carte Leaflet : relit `conflits.json` chaque minute ; aucune donnée insérée comme HTML |
| `deploiement/` | Exemples nginx et systemd pour un serveur public |

`carte.html` et `creer_carte.sh` ont été supprimés le 06/11/2026 (voir [docs/deploiement/CARTE.md](docs/deploiement/CARTE.md)).

### Code d'analyse et de nettoyage (`python/`, `scripts/`)

| Fichier | Rôle |
|---|---|
| `python/gdelt_schema.py` | **Module** : référence unique des colonnes. Aucun script n'utilise de numéro de colonne en dur |
| `python/regles.py` | **Module** : règles de nettoyage (codes, blogs, criminalité locale), relocalisation et score. Les poids, seuils et listes de mots sont réunis dans ce fichier |
| `python/analyse_gdelt.py` | Analyse descriptive d'un dossier de fichiers GDELT, avec un rapport Markdown |
| `python/echantillon_calibrage.py` | Tirage de 100 événements à classer à la main (graine 42) |
| `python/evaluer_calibrage.py` | Précision et rappel du score pour chaque seuil, d'après le classement manuel |
| `python/construire_ref_pays.py` | Construit `ref/pays.csv` (correspondance des codes pays et centres) à partir des données |
| `python/synthese.py` | Regroupe les événements retenus en foyers de conflit et les résume (titres, ou LLM local avec `--llm`) |
| `ref/pays.csv` | Table de référence des pays, commitée : utilisée par la relocalisation |
| `scripts/telecharger_echantillon.sh` | Téléchargement de fichiers GDELT : `recent` (1 par heure) ou `mensuel` (1er du mois) |

Les scripts d'analyse importent `gdelt_schema.py` et `regles.py` : il suffit de modifier une règle dans `regles.py` pour qu'elle s'applique partout.

### Calibrage (`calibrage/`)

| Fichier | Contenu |
|---|---|
| `calibrage/echantillon_100_annote.csv` | 100 événements tirés au hasard, avec le classement manuel (`Opinion` : y/n), le classement corrigé (`opinion_revisee`) et le classement selon les critères stricts (`opinion_criteres`, Claude) |
| `calibrage/echantillon_validation.csv`, `echantillon_validation2.csv`, `_cles.csv` (les critères d'étiquetage sont dans [docs/qualite/CRITERES.md](docs/qualite/CRITERES.md)) | 2e et 3e échantillons de 150 événements (autre moment puis autre semaine, stratifiés par score), annotés par Claude seul, ses clés et les critères d'étiquetage ([docs/qualite/VALIDATION.md](docs/qualite/VALIDATION.md)) |

### Données générées (ignorées par git)

| Emplacement | Contenu | Recréé par |
|---|---|---|
| `donnees/`, `data/app/conflits.json`, `data/app/absents.json` | Données de la carte | `maj.sh` |
| `data/historique_zones.json` | Jours de combat par zone (30 jours) | `python/carte_donnees.py` |
| `data/references.json` | Évènements ACLED/UCDP (licence : ne pas redistribuer) | `python/references.py` |
| `data/analyse/validation2/` | Fichiers GDELT du 13 au 19/10 (échantillon de test) | `scripts/telecharger_echantillon.sh periode 20261013 20261019 validation2` |
| `data/analyse/recent/`, `data/analyse/mensuel/` | Fichiers GDELT bruts pour l'analyse | `scripts/telecharger_echantillon.sh` |
| `data/analyse/rapport_*.md` | Rapports détaillés | `python/analyse_gdelt.py` |
| `data/calibrage/brut/` | Fichiers bruts de l'échantillon de calibrage | Téléchargement du 03/11/2026 |
| `data/synthese/foyers.csv` | Foyers de conflit | `python/synthese.py` |

Ces données peuvent être supprimées sans rien perdre : les scripts les recréent.

### Reproduire l'analyse

```bash
bash scripts/telecharger_echantillon.sh recent 9
bash scripts/telecharger_echantillon.sh mensuel 24
python3 python/analyse_gdelt.py recent  data/analyse/recent  data/analyse/rapport_recent.md
python3 python/analyse_gdelt.py mensuel data/analyse/mensuel data/analyse/rapport_mensuel.md
python3 python/evaluer_calibrage.py calibrage/echantillon_100_annote.csv data/calibrage/brut data/analyse/recent
python3 python/construire_ref_pays.py data/analyse/recent ref/pays.csv     # seulement pour reconstruire la table des pays
python3 python/synthese.py data/analyse/recent data/synthese/foyers.csv   # ajouter --llm si Ollama est installé
python3 python/manifeste.py verifier data/analyse/recent ref/manifestes/recent_20261027_20261105.csv
python3 python/recalibrer.py reglage                                       # recalibrage (docs/pipeline/SCORE.md)
python3 -m unittest discover -s tests                                      # 104 tests
```

## Dépannage

- **Le port 8080 est déjà utilisé** : `PORT=8081 ./deploy.sh` (le script le détecte et le dit).
- **La carte est vide** : attendre le premier passage de `maj.sh` (environ une minute), puis vérifier que `data/app/conflits.json` existe. Si `maj.sh` dit qu'il tourne déjà, un autre passage est en cours (verrou `donnees/.verrou`, repris automatiquement après 2 h).
- **« échec du téléchargement »** : vérifier la connexion internet.

## Feuille de route

Le prototype sera remplacé par des scripts modulaires, chacun chargé d'une seule étape. Détail complet dans [docs/reference/SKILL.md](docs/reference/SKILL.md).

```
installer.sh                    crée .venv, installe requirements.txt
tout_lancer.sh                  enchaîne les étapes ci-dessous
  ├─ scripts/01_recuperer.sh    récupère GDELT (+ ACLED, UCDP, OCHA)  ──► data/brut/
  ├─ scripts/02_preparer.sh     python/preparer.py : nettoyage, filtres ──► data/prepare/
  ├─ scripts/03_controler.sh    python/controle_qualite.py : contrôles,
  │                             statut de validation, rapport          ──► data/valide/
  └─ scripts/04_afficher.sh     streamlit run app/app.py
```

Variables extraites pour chaque événement :

| Variable | Rôle |
|---|---|
| `event_id` | Identifiant de l'événement |
| `date_event` | Date supposée des faits |
| `date_detection` | Date de détection par GDELT |
| `cameo_code` | Catégorie de violence |
| `latitude`, `longitude` | Localisation |
| `geo_precision` | Précision géographique |
| `source_url` | Article d'origine |
| `source_count` | Nombre de sources indépendantes |
| `validation_status` | Niveau de validation : `rejete`, `non_verifie`, `corrobore`, `confirme` |
| `validated_at` | Date de la dernière vérification |

| Période | Objectif |
|---|---|
| Début novembre | Installation, récupération GDELT, schéma des variables |
| Mi-novembre | Préparation (filtres faits divers, conflits actifs) et contrôle qualité |
| Fin novembre | Interface Streamlit et script d'orchestration |
| Début décembre | Croisement avec ACLED ou UCDP, tests, documentation |
| Mi-décembre | Rendu |

Ensuite : couche 2 (ressources stratégiques en échelle de chaleur par pays, fiche pays au clic), puis couche 3 (dépendances économiques).

## Limites

- GDELT classe les événements automatiquement à partir des articles, donc les données contiennent du bruit. Par exemple, un article d'histoire sur le « Boston Massacre » peut apparaître comme un combat à Boston. Le contrôle qualité prévu (couche 1) sert à corriger ce problème.
- Le prototype n'affiche que les 24 dernières heures, et pas encore les conflits durables.
