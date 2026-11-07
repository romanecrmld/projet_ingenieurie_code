# Reprise du projet « Carte des conflits »

> **Vue d'ensemble de tout ce qui a été fait depuis : [DOCUMENTATION.md](../README.md).**
>
> **Mise à jour du 6 novembre 2026.** Sur la branche `modification-safa`, toutes les fragilités de [FRAGILITES.md](../qualite/FRAGILITES.md) ont été traitées (statut de chacune dans son tableau de synthèse) : statuts conformes au cahier des charges, score recalibré (seuil 60), carte HTML déployable qui applique toutes les règles, ACLED/UCDP par API (en attente de jetons), 104 tests et intégration continue. Le résumé daté est dans [JOURNAL_DECISIONS.md](JOURNAL_DECISIONS.md).
>
> **Mise à jour du 5 novembre 2026 (soir).** Ce document décrit l'état de la branche `main`. La branche `modification-safa` va plus loin :
> table des pays corrigée (195 lignes, liste blanche, corrections, alertes : [CORRECTION_PAYS.md](../pipeline/CORRECTION_PAYS.md)), relocalisation à conditions avec les deux lieux conservés ([RELOCALISATION.md](../pipeline/RELOCALISATION.md)), 25 tests dans `tests/`. Les fragilités restantes et nouvelles sont dans [FRAGILITES.md](../qualite/FRAGILITES.md). Les chiffres de ce document (199 pays, 439 déplacements…) sont ceux d'avant ces corrections.

Document de passation, écrit le 5 novembre 2026 d'après la lecture complète du dépôt et de son historique git. Il permet de reprendre le travail sans relire toute la documentation : ce qui existe, ce qui a été décidé, ce qui reste à faire.

## 1. Le projet en bref

- **Cours** : ingénierie DevOps. Livrable : un projet data opérationnel, à rendre **avant mi-décembre 2026**.
- **Contrainte du cours** : au moins un fichier bash, et des scripts modulaires qui s'appellent entre eux.
- **Principe** : une chaîne automatisée qui récupère des données de conflits, les prépare, contrôle leur qualité, puis les affiche sur une carte. Modèle visé : [guerillamap.com](https://guerillamap.com).
- **Ambition à trois couches** :
  1. conflits armés (**couche en cours**) ;
  2. ressources stratégiques par pays (cobalt, uranium, terres rares…) ;
  3. dépendances économiques.
  Un lien entre ressources et conflits est une corrélation, jamais une causalité. Il faut le dire dans l'interface.
- **Objectif final de la couche 1** : afficher des **conflits nommés** (« Guerre civile au Soudan »), avec type, belligérants, zone, date de début, activité sur 7 et 30 jours, résumé et articles-preuves. Pas un point par article. Données vérifiées, conflits encore actifs, pas de faits divers.

## 2. Historique (4 commits sur `main`)

| Date | Commit | Contenu |
|---|---|---|
| 01/11/2026 | `dc44a40` Initial commit | README vide |
| 01/11/2026 | `1be0f70` Carte des conflits GDELT | **Prototype** : `lancer.sh`, `maj.sh`, `carte.html`, `creer_carte.sh`. Collecte GDELT des 24 dernières heures (codes 18, 19, 20), carte Leaflet satellite, rafraîchissement chaque minute |
| 03/11/2026 | `c1dd611` ajout doc v1 | Cahier des charges (`SKILL.md`), référence des 61 colonnes GDELT (`info_var.md`), analyse de 308 fichiers GDELT, pistes de filtrage, modules Python (`gdelt_schema.py`, `regles.py`), script d'analyse, **calibrage manuel** de 100 événements |
| 04–05/11/2026 | `0e1170b` Objectif conflits nommés… | Filtres blogs et criminalité, **relocalisation** des événements placés à tort aux États-Unis, table `ref/pays.csv`, **regroupement en foyers** (`synthese.py`), objectif « conflits nommés » ajouté au cahier des charges |

L'arbre de travail est propre (rien à commiter) au début de cette reprise.

## 3. Ce qui est fait

### 3.1 Prototype de carte (racine) : fonctionnel

- [lancer.sh](../../lancer.sh) lance la collecte en arrière-plan, démarre un serveur local (port 8000) et ouvre la carte. `Ctrl+C` arrête tout.
- [maj.sh](../../maj.sh) télécharge les fichiers GDELT toutes les 15 minutes, filtre avec `awk` (codes 18/19/20, événements principaux, moins de 2 jours) et écrit `conflits.csv`. Durées réglables : `HEURES=6 JOURS=1 bash lancer.sh`.
- `carte.html` : carte Leaflet avec points colorés par code, popup avec lien vers l'article (remplacée par `site/` sur la branche `modification-safa`, voir [CARTE.md](../deploiement/CARTE.md)).
- `creer_carte.sh` régénère `carte.html` et `maj.sh` (supprimé sur la branche `modification-safa` le 06/11/2026, voir [CARTE.md](../deploiement/CARTE.md)).

Limite : un point par article, 24 h seulement, beaucoup de faits divers.

### 3.2 Analyse des données GDELT (03/11)

- 216 fichiers « récents » (1 par heure sur 9 jours, 25/10 → 03/11) et 92 fichiers « mensuels » (le 1er de chaque mois, 24 mois). Téléchargés par [scripts/telecharger_echantillon.sh](../../scripts/telecharger_echantillon.sh).
- [python/gdelt_schema.py](../../python/gdelt_schema.py) : noms des 61 colonnes, 32 colonnes retenues, aucun numéro de colonne en dur ailleurs.
- [python/analyse_gdelt.py](../../python/analyse_gdelt.py) : rapport Markdown (répartitions, entonnoir des règles, récurrence par pays, sources).
- Constats principaux :
  - seuls 6,3 % des événements sont des violences localisées ;
  - **35,5 % des « conflits » sont situés aux États-Unis**, dont 43 % de faits divers pour 8 % de conflits ;
  - `IsRootEvent`, `NumSources` et Goldstein ne servent pas à trier (96,8 % des candidats n'ont qu'une source) ;
  - le type d'acteur est le meilleur indice (acteur armé : 49 % de conflits pour 6 % de faits divers) ;
  - les conflits majeurs reviennent 7 à 10 jours sur 10 ;
  - **GDELT voit mal certains conflits** : en 9 jours, RDC 1 événement, Birmanie 5, Burkina Faso 1, Centrafrique et Mozambique 0.

### 3.3 Règles et score : [python/regles.py](../../python/regles.py)

Tous les poids, seuils et listes de mots sont regroupés en tête de fichier.

1. **Filtre de départ** : familles CAMEO 18/19/20 avec coordonnées.
2. **Filtre strict** : codes de conflit (attentats 183x, frappes 194/195, violence de masse 20x…), codes ambigus (19, 190, 193) à score réduit. Le reste de la famille 18 est retiré, sauf si un acteur armé est impliqué.
3. **Catégories d'acteurs** : arme, pays (deux pays différents), état, autre, fait divers, vide.
4. **Score sur 100** : acteurs 30, action 20, couverture 20, importance 10 (neutre), lieu 10, zone active 10. Malus d'ancienneté de 15 points. Lieu noté 0 pour les États-Unis.
5. **Seuils** : affichage à **50** (`corrobore`), 40 (`non_verifie`), en dessous `rejete`.
6. **Zone active** : calculée sur les seuls combats nets (acteur armé, ou deux pays avec un vrai code de conflit), en ville ou région, hors États-Unis.
7. **Filtres du 04/11** :
   - blogs et tribunes (plateformes de blog, chemins `/commentary/`, `/editorial/`…), les live-blogs de médias sont conservés ;
   - criminalité locale repérée dans l'adresse de l'article, sauf si un mot de conflit armé est présent.
8. **Relocalisation** : un événement placé aux États-Unis alors qu'un acteur est étranger est déplacé vers le lieu de cet acteur cité dans l'article, sinon vers le centre de son pays ([ref/pays.csv](../../ref/pays.csv), 199 pays, construit par [python/construire_ref_pays.py](../../python/construire_ref_pays.py)).

### 3.4 Calibrage manuel

- [python/echantillon_calibrage.py](../../python/echantillon_calibrage.py) : 100 événements tirés au hasard (graine 42) parmi 2 023 candidats.
- Classement à la main : [calibrage/echantillon_100_annote.csv](../../calibrage/echantillon_100_annote.csv). **16 pertinents sur 100**, 19 après 5 corrections (colonne `opinion_revisee`).
- [python/evaluer_calibrage.py](../../python/evaluer_calibrage.py) calcule précision et rappel par seuil.

| Seuil 50, avec tous les filtres | Précision | Rappel |
|---|---|---|
| Filtres seuls (sans seuil) | 32 % | 95 % |
| 40 | 49 % | 89 % |
| **50 (retenu)** | **56 %** | **79 %** |
| 60 | 71 % | 53 % |

Seuil abaissé de 60 à 50 : à 60, on perdait plus de la moitié des vrais conflits. Les filtres du 04/11 ont retiré 27 événements de l'échantillon sans perdre aucun événement pertinent.

### 3.5 Carte synthétique : [python/synthese.py](../../python/synthese.py)

- Nettoie et note les événements, garde ceux au-dessus de 50, regroupe par région (pays + ADM1) en **foyers**.
- Un foyer est un **conflit récurrent** s'il revient au moins 3 jours, dans au moins 5 articles, avec une zone active. Sinon c'est un signal isolé.
- Résumé : titres tirés des adresses d'articles, ou résumé par un LLM local (Ollama) avec `--llm`. Le code est prêt, mais **Ollama n'est pas installé**.
- Résultat sur 9 jours : 4 369 événements, 2 560 articles, **558 foyers dont 37 conflits récurrents**. Les grands conflits y sont : Gaza et Cisjordanie, Iran, Russie–Ukraine, Yémen et Arabie saoudite, Soudan, Éthiopie, Somalie, Nigeria, Pakistan, Afghanistan.
- Faux positifs restants : Toronto (faits locaux avec un acteur armé), Pékin et Séoul (diplomatie).

### 3.6 Documentation

| Fichier | Rôle |
|---|---|
| [README.md](../../README.md) | Présentation, lancement, organisation, feuille de route |
| [docs/reference/SKILL.md](../reference/SKILL.md) | Cahier des charges : architecture cible, étapes, règles, planning, pièges |
| [docs/reference/info_var.md](../reference/info_var.md) | Colonnes GDELT, tables CAMEO, règles de nettoyage, score |
| [docs/reference/analyse_gdelt.md](../reference/analyse_gdelt.md) | Analyse, calibrage, filtres du 04/11, limites |
| [docs/reference/synthese_conflits.md](../reference/synthese_conflits.md) | Foyers, résumés LLM, options gratuites |
| [docs/reference/solutions-filtrage-donnees.md](../reference/solutions-filtrage-donnees.md) | Premières pistes (historique) |

## 4. Ce qui reste à faire

### 4.1 Pipeline cible (rien n'est écrit)

Aucun de ces fichiers n'existe encore. Le dépôt ne contient ni `installer.sh`, ni `requirements.txt`, ni dossier `app/`.

```
installer.sh                    crée .venv, installe requirements.txt (versions fixées)
tout_lancer.sh                  enchaîne les étapes, relance 01 à 03 toutes les 15 min
  ├─ scripts/01_recuperer.sh    GDELT (+ ACLED, UCDP, OCHA)        ──► data/brut/
  ├─ scripts/02_preparer.sh     python/preparer.py                 ──► data/prepare/
  ├─ scripts/03_controler.sh    python/controle_qualite.py         ──► data/valide/ + data/qualite/rapport_*.md
  └─ scripts/04_afficher.sh     streamlit run app/app.py
```

Chaque script doit fonctionner seul, s'arrêter avec un message clair en français si son entrée manque (`set -euo pipefail`), et rester compatible macOS et Linux.

### 4.2 Des événements aux conflits nommés (étapes 4 à 10 du cahier des charges)

| # | Tâche | État |
|---|---|---|
| 1 | Nettoyer les événements | Fait |
| 2 | Noter les événements (seuil 50) | Fait |
| 3 | Regrouper en foyers | Fait |
| 4 | **Constituer `ref/conflits.csv`** : id, nom, type, pays FIPS, belligérants et groupes, mots-clés, début. Sources : UCDP, Wikipédia (CC BY-SA), ACLED, CrisisWatch | À faire |
| 5 | **Rattacher chaque événement à un conflit** (`python/conflits.py`) : groupe connu, puis couple de pays, puis pays du lieu + mot-clé du titre, sinon « non rattaché » | À faire |
| 6 | Calculer la fiche de chaque conflit : régions, activité 7 et 30 jours, tendance, articles marquants (`data/synthese/conflits.csv`) | À faire |
| 7 | Résumer chaque conflit avec Ollama | Code prêt, Ollama à installer |
| 8 | Afficher une zone colorée par conflit, une fiche au clic, une légende par conflit | À faire |
| 9 | Repérer les foyers récurrents non rattachés pour les proposer à la liste | À faire |
| 10 | Mesurer la qualité : part d'événements rattachés, vérification à la main d'un échantillon par conflit | À faire |

Approche retenue pour les noms : **liste de référence + règles** (piste A). Compléments : couples d'acteurs pour détecter les conflits absents (B) et LLM qui choisit dans la liste pour les cas ambigus (C). Écartés : noms inventés librement par le LLM (D) et clustering de titres (E).

Point de départ de la liste : les foyers déjà détectés, plus les conflits mal couverts par GDELT (RDC, Birmanie, Sahel, Haïti).

### 4.3 Préparation et contrôle qualité

- **`python/preparer.py`** : appliquer le schéma de variables (`event_id`, `date_event`, `date_detection`, `cameo_code`, coordonnées, `geo_precision`, `source_url`, `source_count`…), typer, dédoublonner, appliquer les filtres de `regles.py`. La logique existe déjà dans `regles.nettoyer`, il faut surtout l'emballer.
- **`python/controle_qualite.py`** : contrôles bloquants (colonnes, coordonnées valides et différentes de 0,0, dates cohérentes, code CAMEO retenu, URL présente), statuts `rejete` / `non_verifie` / `corrobore` / `confirme`, rapport avec le nombre de lignes par étape et par règle de rejet.
- Le statut `confirme` suppose ACLED ou UCDP (même pays, moins de 50 km, 2 jours près).
- Remplacer les composantes « importance » (neutre) et « couverture » par la **table Mentions** : confiance d'extraction et nombre de sources distinctes sur 48 h.
- Passer la fenêtre de persistance de **9 jours à 30 jours**.

### 4.4 Sources de données complémentaires

- **ACLED** (inscription académique gratuite) : clé dans `ACLED_KEY` et `ACLED_EMAIL`, jamais dans le code ni commitée. Citer la source, ne pas redistribuer les données brutes.
- **UCDP** et **OCHA** : vérifier accès et licence avant de coder.
- Priorité haute, car GDELT sous-représente la RDC, le Sahel, la Birmanie, la Centrafrique et le Mozambique.
- Faire un test d'accès sur un petit échantillon avant toute collecte en boucle, limiter le débit, mettre en cache.

### 4.5 Interface Streamlit : `app/app.py`

- **Version intermédiaire** : carte `folium` + `streamlit-folium` (ou `pydeck`), icônes colorées par code CAMEO avec légende, filtres (période 24 h / 7 j / 30 j / dates, codes CAMEO, statut, pays), popup avec lieu, dates, code, nombre de sources, statut et lien, indicateurs en haut, `st.cache_data(ttl=…)`, mention des sources et des limites. Affichage par défaut : `corrobore` et `confirme` seulement.
- **Version cible** : une zone par conflit colorée selon l'intensité, fiche au clic, légende et filtres par conflit. Les articles n'apparaissent que dans la fiche.
- L'application doit rester utilisable si une source est injoignable (dernières données valides + avertissement).

### 4.6 Qualité des règles (petits chantiers)

- Classer un **deuxième échantillon de 100** événements pour confirmer le seuil (19 pertinents, marge d'erreur de ±10 à 20 points).
- **Trancher les cas ambigus** du calibrage avec une règle unique : analyses et spéculations sur une guerre (n°86 contre n°14, 36, 37), diplomatie autour d'un conflit (n°61, 55, 77), violence armée non étatique (n°62, 74), essais de missiles (n°73).
- Surveiller le code **192** (occupation), bruité : sens figuré, manifestations lycéennes à Paris, etc.
- Traiter `GOV` + `COP` sans autre type comme de la police (l'exemple du Yémen sur le prix du pétrole obtient 68).
- Faux positifs de foyers : Toronto, Pékin, Séoul.
- Un foyer correspond à une région et non à un sujet : Téhéran fusionne guerre Iran–Israël et élections israéliennes. Le LLM aide à distinguer.
- Récupérer la balise `<title>` des articles dont l'adresse n'a pas de titre lisible (avec cache, en petit nombre).

### 4.7 Fin de projet

- Installer Ollama (`ollama pull llama3.2`, ou mistral / qwen2.5 pour le français) et comparer les résumés.
- Écrire `installer.sh`, `requirements.txt`, `tout_lancer.sh`, puis supprimer le prototype (`lancer.sh`, `maj.sh`, `carte.html`, `creer_carte.sh`) une fois le pipeline validé.
- Mettre à jour le README à chaque changement visible.
- Tests de validation de la section « Validation avant de livrer une étape » de [SKILL.md](../reference/SKILL.md) : installation propre, scripts lancés seuls, rapport qualité cohérent, contrôle à la main de 10 événements, zones connues visibles sur 30 jours, tolérance aux pannes, `git status` sans données ni clés.
- Couches 2 et 3 : uniquement une fois la couche 1 opérationnelle (USGS, BGS, World Mining Data, liste UE des matières critiques, Natural Earth, UN Comtrade). Attention aux codes pays : GDELT utilise FIPS, les autres sources ISO (`CG` = RDC en FIPS, Congo-Brazzaville en ISO).

## 5. Planning proposé (d'après SKILL.md)

| Période | Objectif | État |
|---|---|---|
| Début novembre | Analyse, règles, score calibré, foyers, `installer.sh`, `01_recuperer.sh` | Analyse, règles, score et foyers **faits**. Reste `installer.sh` et `01_recuperer.sh` |
| Mi-novembre | `ref/conflits.csv`, `conflits.py`, Ollama, `preparer.py`, `controle_qualite.py` | À faire |
| Fin novembre | `app/app.py`, `tout_lancer.sh` | À faire |
| Début décembre | Conflits absents de la liste, ACLED/UCDP, tests, README, nettoyage du prototype | À faire |
| Mi-décembre | Rendu | |

Ordre conseillé pour la suite : `ref/conflits.csv` et `conflits.py` (c'est ce qui change l'aspect de la carte), puis `preparer.py` et `controle_qualite.py`, puis l'application Streamlit, puis ACLED/UCDP.

## 6. Reprendre concrètement

**Prérequis** : macOS ou Linux avec `bash`, `python3`, `curl`, `unzip`. Le code Python n'utilise que la bibliothèque standard. L'environnement de développement actuel est Windows : les scripts bash demandent Git Bash ou WSL.

**Le dossier `data/` n'existe pas** dans le dépôt (ignoré par git). Pour tout regénérer :

```bash
bash scripts/telecharger_echantillon.sh recent 9
bash scripts/telecharger_echantillon.sh mensuel 24
python3 python/analyse_gdelt.py recent  data/analyse/recent  data/analyse/rapport_recent.md
python3 python/analyse_gdelt.py mensuel data/analyse/mensuel data/analyse/rapport_mensuel.md
python3 python/evaluer_calibrage.py calibrage/echantillon_100_annote.csv data/calibrage/brut data/analyse/recent
python3 python/synthese.py data/analyse/recent data/synthese/foyers.csv   # + --llm si Ollama installé
```

Note : l'évaluation du calibrage a besoin de `data/calibrage/brut` (fichiers du 02–03/11/2026), à retélécharger depuis GDELT si absent. Les fichiers GDELT restent disponibles à `https://data.gdeltproject.org/gdeltv2/AAAAMMJJHHMMSS.export.CSV.zip`.

**Lancer le prototype** : `bash lancer.sh`, puis <http://localhost:8000/carte.html>.

## 7. Décisions et règles du projet à ne pas oublier

- Bash pour l'orchestration et la collecte, Python pour préparation, contrôle et interface. **Un script, une tâche.** Simplicité d'abord.
- Code, commentaires, messages et documentation **en français**, simples et courts. Docstrings pour les fonctions Python.
- Pas de nouvelle dépendance sans la proposer et l'expliquer. Versions fixées dans `requirements.txt`.
- Ne jamais commiter `data/`, `.venv/`, clés d'API, `.env`, `__pycache__/`.
- Compatible macOS et Linux (`date -r` / `date -d`, `sed -i`). Tester chaque script avec `bash -n`.
- **Ne travailler que sur la couche 1** tant qu'elle n'est pas opérationnelle.
- Garder le prototype fonctionnel tant que le pipeline ne le remplace pas.
- Le rattachement d'un événement à un conflit doit être explicable et testable, sans nom inventé.
- Le résumé d'un LLM est une aide : l'afficher avec les liens vers les articles.
- Ne pas filtrer sur l'écart entre date des faits et détection pour écarter les « conflits anciens » sans précaution : cela peut retirer des conflits actifs comme l'Ukraine (règle à redéfinir, voir SKILL.md, étape 3).

## 8. Points de vigilance et incohérences repérées

- Le README décrit la feuille de route comme future, ce qui est exact : aucun fichier du pipeline cible n'existe.
- `README.md` et `SKILL.md` citent des chiffres de l'analyse du 03–04/11 (4 369 événements, 37 conflits récurrents) que l'on ne peut pas revérifier sans retélécharger `data/`.
- La précision de 56 % au seuil 50 repose sur 19 pertinents : une tendance, pas une mesure fiable.
- Les chiffres de l'étiquette faible comparent des règles entre elles, ils ne mesurent pas la précision réelle.
- `docs/reference/solutions-filtrage-donnees.md` reste utile comme historique, mais son filtre `awk` a été remplacé par `regles.py`.
