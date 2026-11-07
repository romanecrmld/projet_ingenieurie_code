# Données, reproductibilité et méthode (fragilités 4.4, 5, 8 et 10)

Branche `modification-safa`, travail du 6 novembre 2026.

## 1. Ce qui a été fait

| Fragilité | Correction | Fichier |
|---|---|---|
| 5 : une ligne mal formée était ignorée dans un script et arrêtait les autres | Une seule règle partout : comptée et ignorée ; un fichier zip abîmé aussi | [python/lecture.py](../../python/lecture.py) (`lire`, `evenements`), `construire_ref_pays.py`, `echantillon_calibrage.py`, `evaluer_calibrage.py`, `carte_donnees.py` |
| 4.4 : sans 3e argument, `evaluer_calibrage.py` mettait la zone à 0 sans prévenir | La persistance est mesurée par défaut sur le dossier des fichiers bruts, avec un message | [python/evaluer_calibrage.py](../../python/evaluer_calibrage.py) |
| 10 : `data/` non versionné, aucune trace des fichiers utilisés | **Manifestes** versionnés (nom, taille, SHA-256) et vérification d'un corpus retéléchargé | [python/manifeste.py](../../python/manifeste.py), [ref/manifestes/](../../ref/manifestes/) |
| 10 : version de Python non fixée | `requirements.txt` (aucune dépendance externe), `.python-version` (3.11) | |
| 10 : pas d'intégration continue | GitHub Actions : tests sur Python 3.10, 3.11 et 3.12, `bash -n`, un passage de `carte_donnees.py` à blanc | [.github/workflows/tests.yml](../../.github/workflows/tests.yml) |
| 5 : téléchargement d'une période précise impossible | Mode `periode DEBUT FIN [NOM]` | [scripts/telecharger_echantillon.sh](../../scripts/telecharger_echantillon.sh) |
| 8 : documentation obsolète (`solutions-filtrage-donnees.md`) | Bandeau « document historique » renvoyant aux règles en vigueur | [docs/reference/solutions-filtrage-donnees.md](../reference/solutions-filtrage-donnees.md) |
| 8 : pas de journal des décisions | Journal daté, une ligne par décision, avec la mesure qui l'a justifiée | [JOURNAL_DECISIONS.md](../projet/JOURNAL_DECISIONS.md) |
| 8 (données) : conflits mal couverts par GDELT | Croisement ACLED/UCDP par API et couche « absents de GDELT » sur la carte (sans jeton pour l'instant) | [STATUTS.md](../pipeline/STATUTS.md) |

Manifestes écrits : `ref/manifestes/recent_20261027_20261105.csv` (216 fichiers) et `ref/manifestes/validation2_20261013_20261019.csv` (168 fichiers). La vérification du premier sur les fichiers locaux donne 0 manquant, 0 différent.

```bash
python3 python/manifeste.py verifier data/analyse/recent ref/manifestes/recent_20261027_20261105.csv
```

## 2. Ce qui reste

- **Les données elles-mêmes ne sont pas versionnées** : le manifeste dit si un corpus retéléchargé est identique, il ne le reconstitue pas si GDELT ne sert plus un fichier. Un dépôt des zips (Zenodo, stockage de l'école) le permettrait.
- **Pas de manifeste pour le calibrage du 25/10 au 03/11** de la branche principale : ces fichiers ne sont plus disponibles localement (`data/calibrage/brut` absent).
- **Documentation toujours redondante** (`docs/`, ~1 900 lignes) : les chiffres de la branche principale (4 369 évènements, 37 conflits, 56 %/79 %) n'ont pas été réécrits dans `docs/reference/analyse_gdelt.md`, `SKILL.md` et `synthese_conflits.md`, qui décrivent la branche principale. Les chiffres à jour sont dans les comptes rendus de `docs/`.
- **Échantillonnage d'un fichier sur quatre** dans les corpus d'analyse : inchangé (c'est un choix de volume, documenté).
- **Biais de la presse anglophone** : non corrigé par le code ; le croisement ACLED/UCDP est la seule piste, et il attend des jetons.
- **L'intégration continue n'a pas encore tourné** : elle s'exécutera au premier envoi de la branche sur GitHub.
