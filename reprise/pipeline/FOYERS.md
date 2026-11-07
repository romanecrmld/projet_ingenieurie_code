# Foyers de conflit (fragilité 6)

Branche `modification-safa`, travail du 6 novembre 2026. Il traite la section 6 de [FRAGILITES.md](../qualite/FRAGILITES.md) ([python/synthese.py](../../python/synthese.py)).

## 1. Ce qui a été corrigé

| Fragilité | Correction |
|---|---|
| Nom du foyer = lieu le plus cité, souvent une capitale où l'on commente | Nom pris parmi les **combats nets** du foyer (`compte_pour_zone`), s'il y en a |
| Foyers « pays entier » qui doublonnent les régions (`IS`, `IR`, `RS`) | Colonnes `niveau` (`region` / `pays`) et `doublon_pays` (pays entier alors qu'une région du même pays est un conflit récurrent) |
| Dates de détection seulement | Colonnes `premier_fait` / `dernier_fait` (date des faits, `Day`) |
| Résumé LLM : au premier échec, tout s'arrête | Abandon seulement après 2 échecs **consécutifs** (`LLM_ECHECS_MAX`) |
| Pas de limite de temps globale | `LLM_DUREE_MAX` (600 s par défaut, variable d'environnement) |
| « Pas de conflit armé identifié » enregistré sans effet | Colonne `llm_pas_de_conflit`, pour masquer le foyer |
| `synthese.py` importait `lire` d'un autre script | Bibliothèques [python/lecture.py](../../python/lecture.py) et [python/titres.py](../../python/titres.py) |
| Aucun indicateur de solidité | Colonnes `articles_combat`, `part_combat`, `articles_corrobores` (statut de [STATUTS.md](STATUTS.md)) |
| `titre_url` non testée | 3 tests ([tests/test_regles.py](../../tests/test_regles.py)) |

Tests : [tests/test_synthese.py](../../tests/test_synthese.py) (5 tests, modèle simulé).

## 2. Une règle essayée et **non retenue**

Sur la fenêtre du 27/10 au 05/11, la part d'articles de combat net dans le foyer (`part_combat`) séparait bien les faux positifs : Toronto 0,28, Londres 0,13, Bondi Beach 0,18, Paris 0,29, tous les autres foyers à 0,30 ou plus. Règle candidate : « conflit récurrent seulement si `part_combat` ≥ 0,3 ».

Vérifiée sur la semaine du 13 au 19/10 : elle aurait **retiré Kharkiv (0,19)**, un front actif, et Ramallah (0,23), et **gardé Niagara Falls (0,32)**. Elle ne se généralise pas : **non appliquée**. Les indicateurs sont dans le fichier pour qu'on puisse filtrer à la main ou sur la carte.

## 3. Résultat

Avec toutes les règles de la branche (fenêtre du 27/10 au 05/11) : **335 foyers, 26 conflits récurrents** (586 et 33 avant le recalibrage du score, voir [SCORE.md](SCORE.md)). Toronto, Londres, Paris et Bondi Beach figurent **toujours** parmi les conflits récurrents.

## 4. Ce qui reste

- **Un foyer reste une région, pas un conflit** : Téhéran mêle la guerre Iran–Israël et les élections israéliennes. La vraie correction est l'étape 4 du cahier des charges : une liste de conflits nommés (`ref/conflits.csv`, à partir d'UCDP) et le rattachement des évènements par acteurs et pays. Non commencée.
- **Seuils 3 jours / 5 articles / zone active 0,3** : toujours sans mesure de sensibilité.
- **Ollama non installé** : le chemin `--llm` n'a toujours jamais été exécuté avec un vrai modèle (seulement simulé dans les tests).
