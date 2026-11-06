# Échantillon trop petit, utilisé deux fois, un seul annotateur (fragilités 4.1 et 4.2)

Branche `modification-safa`, travail du 6 novembre 2026. Il traite les points 4.1 et 4.2 de [FRAGILITES.md](FRAGILITES.md).

**Ce document ne règle pas le problème : il prépare la mesure et rend l'incertitude visible.** Une mesure indépendante demande des étiquettes qu'il faut produire à la main. Le deuxième échantillon est tiré, mais **il n'est pas annoté**. Tant qu'il ne l'est pas, les chiffres « 56 % / 79 % » du premier échantillon restent optimistes.

## 1. Ce qui est fait

| Problème | Correction | Fichier |
|---|---|---|
| 4.1 : 19 pertinents, résultats sans incertitude affichée | Intervalles de confiance à 95 % (Wilson) dans l'évaluation du premier échantillon | [python/statistiques.py](../python/statistiques.py), [python/evaluer_calibrage.py](../python/evaluer_calibrage.py) |
| 4.1 : règles et seuil décidés sur les mêmes 100 événements | **Deuxième échantillon** de 150 événements, d'un autre moment (jours 02 et 03/11 exclus, événements du premier exclus), règles gelées (empreinte de `regles.py` notée) | [python/echantillon_validation.py](../python/echantillon_validation.py), [calibrage/echantillon_validation.csv](../calibrage/echantillon_validation.csv) |
| 4.1 : 19 % de pertinents seulement | **Tirage stratifié par score** (écarté par un filtre 25, score < 30 : 30, 30 à 50 : 40, ≥ 50 : 55), avec poids pour retrouver les vraies proportions | idem |
| 4.1 : un événement par article | Tirage **par événement** (la carte affiche des événements) ; l'incertitude est calculée en rééchantillonnant les **articles** pour ne pas la sous-estimer | [python/evaluer_validation.py](../python/evaluer_validation.py) |
| 4.2 : pas de critère écrit | [calibrage/CRITERES.md](../calibrage/CRITERES.md) (règle explicite pour les analyses et commentaires, cas limites, procédure) | |
| 4.2 : un seul annotateur | Deux colonnes `annotateur1` / `annotateur2`, accord brut et kappa de Cohen, liste des désaccords | `evaluer_validation.py` |
| 4.2 : étiquette ajustée au score | Fichier à annoter **sans score, strate ni poids** ; ceux-ci sont dans `echantillon_validation_cles.csv` | |
| Outils | 6 tests (Wilson, pondération, rééchantillonnage par article, kappa) : [tests/test_statistiques.py](../tests/test_statistiques.py). Suite : 45 tests, 2 échecs attendus (point 2.2) | |

## 2. L'incertitude du premier échantillon, maintenant visible

`python3 python/evaluer_calibrage.py calibrage/echantillon_100_annote.csv data/analyse/recent data/analyse/recent` (classement révisé, règles actuelles de la branche) :

| Seuil | Gardés | Pertinents | Précision [IC 95 %] | Rappel [IC 95 %] |
|---|---|---|---|---|
| 40 | 35 | 17 | 49 % [33-64] | 89 % [69-97] |
| **50** | 25 | 13 | **52 % [33-70]** | **68 % [46-85]** |
| 60 | 13 | 9 | 69 % [42-87] | 47 % [27-68] |

Le seuil de 50 donne une précision comprise entre un tiers et 70 %, un rappel entre 46 et 85 %. Les écarts entre variantes mesurés jusqu'ici (2 à 6 points) sont **bien en dessous de cette incertitude** : aucune de ces corrections ne peut être jugée meilleure ou pire sur ce seul échantillon. Les documents [RELOCALISATION.md](RELOCALISATION.md), [FILTRE_CRIME.md](FILTRE_CRIME.md) et [FENETRE_ZONE.md](FENETRE_ZONE.md) donnent des chiffres sans intervalle : à lire avec ce constat.

## 3. Le deuxième échantillon

```bash
python3 python/echantillon_validation.py data/analyse/recent calibrage/echantillon_validation.csv 150 \
        --exclure-annotations=calibrage/echantillon_100_annote.csv
```

- 11 369 événements candidats hors 02 et 03/11, **150 tirés** : 25 écartés par un filtre (sur 3 818), 30 de score < 30 (sur 861), 40 de 30 à 50 (sur 3 540), 55 de ≥ 50 (sur 3 150). Graine 2026 (le premier échantillon : 42).
- Fichiers : `calibrage/echantillon_validation.csv` (à annoter), `calibrage/echantillon_validation_cles.csv` (strate, poids, score, empreinte des règles : **à ne pas ouvrir avant la fin**).
- Les règles sont gelées à l'empreinte `428539e2a5` (état du commit de la fenêtre fixe des zones). `evaluer_validation.py` avertit si `regles.py` a changé depuis.
- Mesure une fois annoté : `python3 python/evaluer_validation.py calibrage/echantillon_validation.csv calibrage/echantillon_validation_cles.csv data/analyse/recent --colonne=annotateur1`.
- Le script d'évaluation a été essayé sur de **fausses** étiquettes aléatoires (hors dépôt) : il tourne, mais ces résultats n'ont aucune valeur.

## 4. Limites

- **Pas encore annoté** : aucune mesure indépendante n'existe pour l'instant. Au minimum 150 étiquettes à produire, deux fois si possible.
- **Pas totalement indépendant des règles.** Les jours 02 et 03/11 sont exclus, mais le tirage vient du même corpus de 10 jours (27/10 au 05/11) que celui où j'ai relu des adresses pour les corrections de la branche (filtre crime, relocalisation). Un échantillon vraiment neuf demande des données d'une autre semaine : `bash scripts/telecharger_echantillon.sh recent 9` à lancer plus tard, puis le même script.
- **Un autre moment, pas une autre période.** Un seul mois d'actualité, avec les mêmes conflits du moment.
- **Les critères sont une proposition.** Ils tranchent les analyses et commentaires par « non », ce qui changerait les étiquettes n°14, 36 et 37 du premier échantillon si on les lui appliquait. Je n'ai **pas** réétiqueté le premier échantillon.
- **Annotateur unique possible** : sans second lecteur, le kappa ne se mesure pas et les cas ambigus pèsent sur une seule personne.
- **Pondération** : le poids dépend des tailles de strates à la date du tirage. Si les règles changent, les strates changent, mais les poids restent ceux du tirage.
- **Rappel sur les évènements écartés** : la strate « écartés » (25 tirés sur 3 818) mesure ce que les filtres font perdre, avec peu d'événements : l'incertitude sera grande sur cette part.
