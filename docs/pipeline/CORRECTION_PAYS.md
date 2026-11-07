# Correction de la table des pays (fragilité 1.1)

Branche `modification-safa`, travail du 5 novembre 2026. Il traite le point 1.1 de [FRAGILITES.md](../qualite/FRAGILITES.md) : la table `ref/pays.csv` associait mal des codes CAMEO à des pays, ce qui déplaçait des évènements au mauvais endroit lors de la relocalisation.

## 1. Ce qui a été fait

| # | Action prévue | Réalisé | Fichiers |
|---|---|---|---|
| 1 | Liste blanche des vrais pays d'après la table officielle | Oui, avec une adaptation (voir 2.1) | [python/construire_ref_pays.py](../../python/construire_ref_pays.py), [ref/CAMEO.country.txt](../../ref/CAMEO.country.txt) |
| 2 | Corrections manuelles qui priment sur la statistique | Oui, 18 lignes | [ref/pays_corrections.csv](../../ref/pays_corrections.csv) |
| 3 | Statistique gardée comme contrôle, alertes pour les cas douteux | Oui, avec une règle différente de celle annoncée (voir 2.2) | [ref/pays_a_verifier.csv](../../ref/pays_a_verifier.csv), [ref/FIPS.country.txt](../../ref/FIPS.country.txt) |
| 4 | Tests contre le retour des erreurs, et diagnostic de la relocalisation | Oui | [tests/test_ref_pays.py](../../tests/test_ref_pays.py), [python/diagnostic_relocalisation.py](../../python/diagnostic_relocalisation.py) |
| + | Palestine nommée « Palestine » et placée en Cisjordanie | Oui | `PSE`, `WSB`, `GZS` dans les corrections |

Autres modifications : deux adresses ajoutées dans [python/gdelt_schema.py](../../python/gdelt_schema.py) (`country`, `fips`), les nouveaux fichiers listés dans [README.md](../../README.md).

## 2. Comment la table est construite maintenant

```
CAMEO.country.txt ──► vrais pays seulement (liste blanche)
pays_corrections.csv ─► décisions manuelles (priorité 1)
fichiers GDELT ──► code FIPS le plus fréquent, validé par le nom (FIPS.country.txt)
                     ├─ contrôles réussis ─► pays.csv
                     └─ un contrôle échoue ─► pays_a_verifier.csv, absent de pays.csv
```

### 2.1 La table officielle ne suffisait pas telle quelle

J'avais annoncé « une table officielle écarte les non-pays ». En l'ouvrant, deux faits :

- **`CAMEO.country.txt` contient des non-pays**. Les 25 premières lignes sont des régions (`WST` « The West », `AFR` « Africa », `MEA`, `SEA`…) et une ville (`BAG` « Baghdad »). Les pays viennent ensuite, par ordre alphabétique à partir de `AFG`. La liste blanche garde donc tout ce qui suit `AFG`, plus la Cisjordanie (`WSB`) et Gaza (`GZS`), classées avec les non-pays dans ce fichier.
- **Le fichier officiel ne donne pas le code FIPS** (juste code et nom). Le lien CAMEO → FIPS reste donc déduit des données. La statistique n'a pas disparu : elle est maintenant validée par une source indépendante, la comparaison du nom officiel CAMEO avec le nom FIPS de `FIPS.country.txt`.

Cette règle repose sur l'ordre du fichier officiel (non-pays d'abord). Un test (`test_aucune_region_dans_la_table`) vérifie le résultat et casserait si le fichier changeait de structure.

### 2.2 Écart avec ce que j'avais annoncé dans la discussion

J'avais écrit que la table officielle s'appliquerait par défaut même en cas de désaccord avec la statistique. Ce n'est pas possible, puisque cette table ne contient pas de FIPS. La règle retenue est plus prudente :

- un code dont le nom CAMEO ne correspond pas au nom FIPS, ou qui n'a que peu de données, ou dont le FIPS est partagé avec un autre code, **n'entre pas dans `pays.csv`** ;
- il est listé dans `pays_a_verifier.csv` avec son motif ;
- **conséquence** : tant qu'il n'est pas tranché, les évènements liés à ce code ne sont pas relocalisés (ils restent à leur lieu d'origine).

Les contrôles `peu_donnees` (moins de 30 occurrences) et `part_faible` (FIPS dominant sous 50 %) ne s'appliquent que si le nom ne correspond pas : un nom qui correspond est une preuve suffisante (ex. la Jordanie, seulement 45 % mais avec le bon nom).

Le test de nom n'accepte que l'égalité ou une forte ressemblance (≥ 0,9), jamais l'inclusion : « Guinea » ne correspond pas à « Equatorial Guinea », ni « Niger » à « Nigeria ».

## 3. Ce que la correction a trouvé

### 3.1 Non-pays retirés de la table (12 codes)

`WST`, `AFR`, `SEA`, `MEA`, `ASA`, `CAS`, `SAS`, `CRB`, `SAF`, `WAF`, `SCN`, `NMR`. (`SSD` a été retiré par la liste blanche puis rajouté par correction, voir 3.3.)
Avant, par exemple, `WST` (« The West ») envoyait des évènements en Russie, et `AFR` en Afrique du Sud.

### 3.2 Erreurs de code FIPS corrigées

| Code | Avant | Après | Cause |
|---|---|---|---|
| `PSE` | `IS` (Israël) | `WE`, nommé « Palestine » | GDELT géocode les Palestiniens en Israël |
| `KNA` | `BF` (Bahamas) | `SC` | Même FIPS que `BHS` |
| `MDV` (Maldives) | `US` | `MV` | Évènements de 4 pays mélangés sous `US` |
| `VAT` (Vatican) | `US` | `VT` | Idem |

Une correction de centre : `MUS` (Maurice) pointait vers `16, 146` (îles Mariannes) et pas vers l'océan Indien. Je ne l'ai trouvée que parce que j'examinais la liste : **les autres centres n'ont pas été vérifiés un par un** (voir limites).

### 3.3 Erreurs ou lacunes dans les fichiers officiels de GDELT

Les alertes ont fait ressortir des défauts des tables elles-mêmes. Chacun est traité par une ligne de `pays_corrections.csv`, avec son commentaire :

| Code | Problème |
|---|---|
| `SSD` | Le Soudan du Sud est **absent** de `CAMEO.country.txt` (fichier antérieur à 2011), alors que les données contiennent 161 occurrences en 9 jours. Il était dans l'ancienne table par statistique : il est ajouté par correction. |
| `GIN` | `FIPS.country.txt` nomme `GV` « Equatorial Guinea » : c'est la Guinée dans le standard FIPS |
| `SVK` | Le FIPS `LO` y est nommé « Czechoslovakia » |
| `COL` | Faute dans le fichier CAMEO : « Columbia » |
| `COG`, `VNM`, `BRN`, `MAC`, `CIV` | Libellés différents pour le même pays |
| `HKG`, `MRT` | La statistique donnait un FIPS faux (4 et 1 occurrences) |

### 3.4 Correction d'une erreur de ma part

Dans une première version de FRAGILITES.md, je citais `MUS` (« Musulmans ») et `ISL` (« Islamique ») parmi les codes qui ne sont pas des pays. C'était faux : dans le champ pays de l'acteur, `MUS` est Maurice et `ISL` l'Islande (table officielle). Ces deux lignes étaient correctes ; [FRAGILITES.md](../qualite/FRAGILITES.md) est corrigé.

## 4. Effet mesuré

Données : 216 fichiers GDELT du **27/10 au 05/11/2026** (re-téléchargés, car `data/` n'existait pas en local). La fenêtre n'est donc pas celle des documents (25/10 → 03/11) et les chiffres ne se comparent pas directement.

Commande : `python3 python/diagnostic_relocalisation.py data/analyse/recent ref/pays.csv`.

| Mesure | Avant (table du commit `0e1170b`) | Après |
|---|---|---|
| Évènements après filtres | 9 956 | 9 956 |
| Relocalisés | 436 (4,4 %) | 439 (4,4 %) |
| Vers Israël | 36 | 35 |
| Lignes de la table | 199 | 195 |

**Seulement 10 évènements changent de destination** sur 9 956 :

| Évènements | Avant | Après | Raison |
|---|---|---|---|
| 6 | non relocalisés (placés aux États-Unis) | Maldives | `MDV` pointait vers `US` |
| 3 | Afrique du Sud (`AFR`) | restent où ils sont | `AFR` n'est plus un pays |
| 1 | Israël | Palestine (`WE`) | `PSE` corrigé |

L'erreur était donc réelle mais **de faible ampleur** sur cette fenêtre. Le bénéfice principal est de rendre la table fiable pour les prochaines fenêtres et pour la carte des conflits (la Palestine en particulier).

Après correction, `pays_a_verifier.csv` est vide : tout code observé est soit validé par son nom, soit corrigé à la main. Une reconstruction sur d'autres données peut faire apparaître de nouvelles alertes.

La synthèse sur cette fenêtre : 588 foyers, dont 40 conflits récurrents (`python/synthese.py`). Pas de comparaison avant/après : elle n'a pas été refaite avec l'ancienne table.

## 5. Tests

`python3 -m unittest discover -s tests` : **8 tests, tous passent**. Ils vérifient :

- aucun non-pays dans `pays.csv` ;
- la Palestine en `WE` et nommée « Palestine », Gaza en `GZ`, Israël en `IS` ;
- le Soudan du Sud présent ;
- un FIPS n'est partagé que par des codes corrigés à la main (cas `WSB` et `PSE`) ;
- tous les FIPS existent dans le fichier officiel ;
- les corrections sont bien appliquées, les coordonnées valides ;
- la comparaison de noms (« Guinea » ≠ « Equatorial Guinea »).

Ils n'ont pas besoin des données GDELT, donc ne contrôlent pas la construction elle-même. Pour la rejouer :

```bash
bash scripts/telecharger_echantillon.sh recent 9
python3 python/construire_ref_pays.py data/analyse/recent ref/pays.csv     # écrit aussi ref/pays_a_verifier.csv
python3 -m unittest discover -s tests
python3 python/diagnostic_relocalisation.py data/analyse/recent ref/pays.csv
```

## 6. Ce qui n'est pas fait ou reste fragile

- **Calibrage non rejoué.** `evaluer_calibrage.py` demande `data/calibrage/brut` (fichiers du 02–03/11), absent. L'effet sur la précision et le rappel de l'échantillon de 100 n'est pas mesuré. Il devrait être minime (10 évènements sur 9 956 changent), mais ce n'est pas vérifié.
- **Centres de pays non vérifiés un par un.** Ils viennent des lieux de niveau « pays » de GDELT, parfois approximatifs (la RDC est à `0, 25`) ou faux (le cas de Maurice). Une vérification par comparaison avec un jeu de centroïdes de référence serait utile (Natural Earth, prévu pour la couche 2).
- **Les régions ne sont pas relocalisées.** Un acteur « The West », « Europe » (3 207 occurrences) ou « Africa » (2 961) laisse l'évènement où il est. C'est voulu, mais ces évènements restent mal placés s'ils sont aux États-Unis.
- **Affichage non traité.** La carte (`carte.html`, puis `site/` depuis le 06/11/2026) montre le nom brut de GDELT. Les évènements que GDELT place lui-même à Gaza ou en Cisjordanie gardent son libellé. Il faudra une couche de noms d'affichage dans la carte.
- **Choix de la Palestine à confirmer.** `PSE` et `WSB` pointent vers la Cisjordanie, au point `31,95 / 35,25` (région de Ramallah). Gaza (`GZS`) est à `31,4 / 34,35`. Un acteur « palestinien » sans précision est donc toujours placé en Cisjordanie, jamais à Gaza.
- **Nom « Palestine »** : GDELT et CAMEO utilisent « Occupied Palestinian Territory ». J'ai gardé « Palestine », comme demandé.
- **Seuil de ressemblance des noms** (0,9) choisi à la main, validé uniquement sur les 194 codes de cette fenêtre.
- **Autres fragilités de FRAGILITES.md** (filtre criminalité, score dépendant de la fenêtre, calibrage sur-ajusté…) : non traitées dans cette branche.


## 7. Mise à jour du 6 novembre 2026 : centres de référence

Les centres de `ref/pays.csv` viennent maintenant de Wikidata (API SPARQL, `python/centres_pays.py`, `ref/centres_pays.csv`), sauf pour les 18 corrections manuelles ; la limite des 500 premiers lieux par pays est supprimée. Codes et noms inchangés. Détail : [RELOCALISATION.md](RELOCALISATION.md), section 7.1.
