# Fenêtre fixe pour la composante « zone » (fragilité 3.1)

Branche `modification-safa`, travail du 6 novembre 2026. Il traite le point 3.1 de [FRAGILITES.md](../qualite/FRAGILITES.md) : la part de jours d'une zone (`part_zone`) était divisée par le nombre de jours **du lot analysé**. Le score d'un même événement changeait donc avec la taille du lot.

## 1. Le problème

`part_zone` = jours où la région (ADM1) a eu un combat net ÷ jours du lot. Une zone est « active » au-dessus de 0,3 (`SEUIL_ZONE_ACTIVE`).

| Lot analysé | Jours de combat pour être « active » |
|---|---|
| 1 jour (collecte de 15 minutes) | 1 sur 1 : **toute** zone avec un combat est active |
| 3 jours | 1 sur 3 (0,33) |
| 9 jours (calibrage) | 3 sur 9 |
| 30 jours | 9 sur 30 |

Le calcul était recopié dans six scripts (`analyse_gdelt.py`, `synthese.py`, `evaluer_calibrage.py`, `mesure_relocalisation.py`, `mesure_filtre_crime.py`, `export_decisions_lieu.py`).

## 2. Ce qui a été fait

Une seule fonction, `parts_zone(zone_jours, jours_corpus, historique=None)` dans [python/regles.py](../../python/regles.py), appelée par les six scripts.

- **Dénominateur fixe** : `JOURS_FENETRE_ZONE = 9` jours, quelle que soit la taille du lot.
- **Fenêtre glissante** : seuls les 9 derniers jours comptent (le dernier jour est celui du lot, ou de l'historique s'il est plus récent).
- **Paramètre `historique`** : jours déjà connus par zone, issus de lots précédents, fusionnés au lot. C'est le point d'entrée pour la collecte de 15 minutes. Le stockage a été écrit le 06/11 (section 6).
- Interrupteur `ZONE_FENETRE_FIXE` : à `False`, ancien calcul (pour les mesures).
- Tests : [tests/test_part_zone.py](../../tests/test_part_zone.py) (5 tests). Suite complète : 39 tests, tous passent, 2 échecs attendus (point 2.2).
- Mesure : [python/mesure_fenetre_zone.py](../../python/mesure_fenetre_zone.py).

## 3. Mesures

Données : 216 fichiers du 27/10 au 05/11/2026 (10 jours), 9 986 événements. Les lots courts sont simulés en ne gardant que les k derniers jours.

```bash
python3 python/mesure_fenetre_zone.py data/analyse/recent calibrage/echantillon_100_annote.csv
```

| Calcul | Jours du lot | Événements | Régions avec combats | dont « actives » | Affichés (score ≥ 50) |
|---|---|---|---|---|---|
| ancien | 1 | 458 | 13 | **13** | 170 (37 %) |
| ancien | 3 | 2 988 | 93 | **93** | 1 226 (41 %) |
| ancien | 5 | 4 904 | 138 | 35 | 2 043 (42 %) |
| ancien | 10 | 9 986 | 210 | 43 | 4 248 (43 %) |
| fixe | 1 | 458 | 13 | 0 | 156 (34 %) |
| fixe | 3 | 2 988 | 93 | 2 | 1 158 (39 %) |
| fixe | 5 | 4 904 | 138 | 12 | 1 972 (40 %) |
| fixe | 10 | 9 986 | 210 | 37 | 4 249 (43 %) |

Le défaut est confirmé : avec l'ancien calcul, **100 % des régions sont « actives »** sur 1 jour et sur 3 jours, 25 % sur 10 jours.

Score d'un même événement du dernier jour, lot de 1 jour contre corpus complet :

| Calcul | Écart moyen | Événements qui changent de côté du seuil 50 |
|---|---|---|
| ancien | 1,28 point | 4 sur 458 |
| fixe | 1,41 point | 14 sur 458 |

Calibrage manuel (classement révisé, 19 pertinents, corpus complet, seuil 50) :

| Calcul | Gardés | Précision | Rappel |
|---|---|---|---|
| ancien | 26 | 54 % | 74 % |
| fixe | 25 | 52 % | 68 % |

## 4. Lecture honnête

- **L'artefact « tout est actif » disparaît.** Sur un lot d'un jour, plus aucune zone n'est déclarée active à tort (13 sur 13 → 0 sur 13).
- **Mais le score n'est pas devenu stable pour autant.** L'écart d'un même événement entre un lot de 1 jour et le corpus complet ne baisse pas (1,28 → 1,41 point), et plus d'événements passent de l'autre côté du seuil (4 → 14). La raison : l'effet de l'ancien calcul sur le score était déjà modeste (la zone pèse 10 points sur 100). Le changement le plus important est ailleurs : un lot court, sans historique, **sous-estime** désormais la persistance au lieu de la surestimer.
- **La vraie correction demande un historique persisté.** Sans lui, un lot de 15 minutes donne au mieux 1/9 = 0,11 (inférieur à 0,3) : la composante zone vaut presque zéro, et le malus d'ancienneté s'applique à tort aux événements anciens. Le paramètre `historique` est prêt, mais **il n'y a pas encore de fichier d'historique ni de code qui le charge et l'enregistre**. C'est la suite logique.
- **Coût sur le calibrage : un événement.** Le rappel passe de 74 % à 68 % (14 → 13 pertinents sur 19) et la précision de 54 % à 52 %. Les deux effets viennent d'un seul événement de l'échantillon, dont la zone n'avait des combats que le premier jour du corpus (maintenant hors de la fenêtre de 9 jours). Sur 19 pertinents, ce n'est pas une mesure fiable, mais c'est un signe à ne pas ignorer.
- **Le corpus de calibrage fait 10 jours, pas 9.** Les documents parlent de « 9 jours » ; la fenêtre fixe retire donc le premier jour.

## 5. Ce qui reste ouvert

- **Fichier d'historique** : stocker pour chaque zone les jours de combat net (30 jours glissants dans la cible), le charger au début de chaque lot, l'écrire à la fin. Une fois en place, passer `JOURS_FENETRE_ZONE` à 30.
- **Seuil de 0,3** : jamais calibré sur 30 jours. Il faut le recalibrer avec la fenêtre choisie (un échantillon à date différente serait nécessaire).
- **Taille des zones** : la zone est toujours la région ADM1 (ou le pays si elle est inconnue) ; une grande région noie un foyer local. Non traité.
- **Date utilisée** : toujours `DATEADDED` (date de détection), pas la date des faits. Non traité.
- **Seuil d'affichage de 50** : il a été réglé avec l'ancien calcul. Voir le point 3 de [FRAGILITES.md](../qualite/FRAGILITES.md).

Pour retrouver l'ancien comportement : `ZONE_FENETRE_FIXE = False` dans `python/regles.py`.


## 6. Historique persisté (6 novembre 2026)

[python/historique_zones.py](../../python/historique_zones.py) garde dans `data/historique_zones.json` les jours de combat net de chaque zone, sur **30 jours glissants** ; écriture atomique ; un fichier absent ou abîmé fait repartir de zéro sans planter. [python/carte_donnees.py](../../python/carte_donnees.py) le charge à chaque passage de `maj.sh`, le fusionne au lot (`parts_zone(..., historique=...)`) et l'enregistre.

Test : quatre lots successifs d'un jour chacun donnent 4/9 au quatrième (zone active), au lieu de 1/9 sans historique.

Reste ouvert : la fenêtre du score est toujours de 9 jours (`JOURS_FENETRE_ZONE`) ; passer à 30 demande de recalibrer le seuil de 0,3 sur 30 jours de données, ce qui n'est pas fait. Taille des zones (ADM1) et date utilisée (détection) inchangées.
