# Recalibrage du score (fragilités 3.2, 3.4 et 4.1)

Branche `modification-safa`, travail du 6 novembre 2026, demandé par l'utilisatrice : « régler sur le deuxième échantillon, mesurer sur le troisième ».

## 1. Point de départ

Les deux échantillons de validation ([VALIDATION.md](../qualite/VALIDATION.md)), annotés par Claude avec les critères stricts de [calibrage/CRITERES.md](../../calibrage/CRITERES.md), donnaient au seuil 50 une précision pondérée de **20 % et 22 %**. Le score gardait surtout des commentaires, de la diplomatie et de la politique américaine.

## 2. Protocole (fixé avant de regarder les résultats)

- **Réglage** : échantillon du 27/10 au 05/11 (`calibrage/echantillon_validation.csv`, 134 évènements annotés, 13 pertinents).
- **Test** : échantillon du 13 au 19/10 (`calibrage/echantillon_validation2.csv`, 131 annotés, 14 pertinents), **mesuré une seule fois**, résultat publié tel quel.
- **Critère** : F1 pondérée (précision et rappel pondérés par le poids de strate), au meilleur seuil de chaque variante (30 à 80 par pas de 5). À 0,02 près, la variante la plus simple l'emporte.
- **Variantes** : chacune répond à une fragilité écrite avant : importance constante (3.2), catégorie « deux pays » trop forte (3.4), poids jamais optimisés (3.2).
- Script : [python/recalibrer.py](../../python/recalibrer.py) (`reglage`, puis `final VARIANTE SEUIL`).

## 3. Résultats sur l'échantillon de réglage

| Variante | Seuil retenu | F1 | Précision | Rappel |
|---|---|---|---|---|
| Règles d'avant | 60 | 0,36 | 30 % | 43 % |
| Sans importance constante (3.2) | 55 | 0,36 | 30 % | 43 % |
| **Catégorie « pays » 0,7 → 0,4 (3.4)** | **60** | **0,42** | **41 %** | **43 %** |
| Acteurs 40 / couverture 10 | 55 | 0,34 | 26 % | 49 % |
| Action 30 / couverture 10 | 55 | 0,34 | 26 % | 49 % |
| Zone 20 / couverture 10 | 65 | 0,37 | 45 % | 31 % |
| Pays 0,4 + acteurs 40 / couverture 10 | 55 | 0,34 | 28 % | 43 % |

Retirer l'importance constante (5 points pour tous) revient à décaler le seuil de 5 points : même F1. Elle est gardée, faute d'amélioration.

## 4. Mesure unique sur l'échantillon de test

| Règles | Seuil | Précision pondérée [IC 95 %] | Rappel pondéré [IC 95 %] |
|---|---|---|---|
| D'avant | 50 | 22 % | 66 % |
| **Retenues** (« pays » 0,4) | **60** | **45 % [24-67]** | **59 % [32-90]** |

**Appliqué dans [python/regles.py](../../python/regles.py)** : `SCORE_ACTEURS["pays"] = 0.4`, `SEUIL_AFFICHAGE = 60`, `SEUIL_CANDIDAT = 50` (la bande « à vérifier » garde 10 points de large).

## 5. Le premier échantillon ne confirme pas

Le premier échantillon de 100 a reçu une colonne `opinion_criteres` (Claude, mêmes critères stricts ; colonnes `Opinion` et `opinion_revisee` intactes) : 9 pertinents, 2 « ? ». Avec les règles finales :

| Étiquettes | Seuil 50 : précision / rappel | Seuil 60 : précision / rappel |
|---|---|---|
| `opinion_revisee` (19 pertinents) | 55 % / 63 % | 67 % / 42 % |
| `opinion_criteres` (9 pertinents) | 36 % / 89 % | 33 % / 44 % |

Avec les critères stricts, monter le seuil à 60 ne gagne rien en précision et divise le rappel par deux sur cet échantillon. **Deux mesures sur trois** soutiennent le seuil 60 ; toutes reposent sur 9 à 14 pertinents, et le premier échantillon a déjà servi à régler les règles du 04/11 (il n'est pas indépendant).

## 6. Effet sur la carte

Fenêtre du 27/10 au 05/11/2026 :

| | Avant (seuil 50, « pays » 0,7) | Après |
|---|---|---|
| Évènements affichés | 4 248 | 1 731 |
| Foyers | 586 | 335 |
| Conflits récurrents | 33 | 26 |

## 7. Limites

- **Étiquettes d'un modèle**, sur titres seuls, critères stricts (« les analyses sont `n` ») : avec des critères plus larges, le seuil 50 serait sans doute meilleur.
- **13 et 14 pertinents** : un écart de F1 de 0,06 entre variantes est dans le bruit. Le choix suit le protocole, il n'est pas prouvé.
- **Règles modifiées après le test** : A2 élargi a été coupé ensuite (voir [RELOCALISATION.md](RELOCALISATION.md), section 7). Sur l'échantillon de réglage, cela ne change ni la précision ni le rappel ; l'échantillon de test n'a pas été remesuré, pour ne pas le regarder deux fois.
- **Poids des strates** : ils décrivent le tirage (fait avec les règles d'avant) ; ils restent valables pour estimer précision et rappel avec de nouvelles règles, mais les strates ne correspondent plus aux nouveaux scores.
- **Pas d'optimisation des poids** au-delà de 7 variantes : avec si peu de pertinents, une optimisation fine apprendrait le bruit.
