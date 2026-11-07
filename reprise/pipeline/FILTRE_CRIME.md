# Correction du filtre « criminalité locale » (fragilité 2.1)

Branche `modification-safa`, travail du 5 novembre 2026. Il traite le point 2.1 de [FRAGILITES.md](../qualite/FRAGILITES.md) : le filtre qui écarte la criminalité locale cherchait des **fragments** de mots dans l'adresse de l'article. Il retirait de vrais conflits (gangs armés en Haïti, enlèvements au Nigeria) et des articles sans rapport (`industrial`, `courtesy`).

Le point 2.2 (les mots de conflit qui annulent le filtre sont eux aussi des fragments : `coup` dans `couple`, `isis` dans `crisis`) a été corrigé le lendemain : voir la section 6.

## 1. Les quatre pistes testées

| Piste | Principe | Résultat |
|---|---|---|
| **1. Mots entiers** | Chaque mot du filtre est cherché avec ses terminaisons (`arrest`, `arrests`, `arrested`…) et sans lettre avant ni après. Plus de fragments | Adoptée |
| **2. Mots ambigus selon la zone** | `gang`, `cartel`, `narco`, `drug`, `traffick`, `smuggl`, `kidnap` ne retirent rien dans les pays où ils désignent des violences armées (liste à la main) | Adoptée sous une forme plus stricte (2b) |
| **3. Trace du filtre** | Chaque événement écarté garde son motif et le mot responsable ; un export permet de relire les retraits | Adoptée |
| **4. Liste d'adresses de test** | Conflits à garder, faits divers à retirer, anciens faux positifs | Adoptée (tests) |

### Piste 1 : mots entiers

L'adresse est lue en minuscules, les non-lettres deviennent des tirets, puis une expression à frontières de lettres cherche les mots de `CRIME_SURS` (`murder`, `arrested`, `court`, `trial`, `jail`, `deputies`…). `industrial` ne contient plus `trial`, `courtesy` ne contient plus `court`, `injury` ne contient plus `jury`, `sussex` et `sensex` ne contiennent plus `sex-`.

Deux ajustements pour ne pas affaiblir le filtre : les terminaisons usuelles sont listées (`suspected`, `murderous`, `accidental`, `imprisonment`, `retrial`…), et `domestic` ne retire plus tout (il retirait `domestic policy`) : seulement `domestic-violence`, `-abuse`, `-dispute`, `-assault`, `-shooting`, `-killing`, `-homicide`.

### Piste 2 : mots ambigus et zones de violence armée

Les mots `CRIME_AMBIGUS` désignent aussi des violences armées (gangs d'Haïti, cartels mexicains, enlèvements de groupes armés au Nigeria). Ils ne retirent rien si l'événement concerne un pays de `ZONES_VIOLENCE_ARMEE_CRIMINELLE` : Haïti, Mexique, Colombie, Équateur, Salvador, Honduras, Guatemala, Brésil, Venezuela, Nigeria, Niger, Mali, Burkina Faso, Cameroun, Somalie, RDC, Centrafrique, Libye (liste de codes FIPS écrite à la main). Le pays est celui du lieu de l'action, du lieu des acteurs, ou du pays des acteurs.

Première version (piste 2) : la zone suffit. Elle gardait aussi « le gouverneur demande la peine de mort pour les ravisseurs » (n°8 du calibrage, non pertinent, score 54,4). **Version retenue (2b)** : dans la zone, il faut en plus un acteur armé ou un code de conflit. Interrupteurs : `CRIME_MOTS_ENTIERS`, `CRIME_ZONES_ARMEES`, `CRIME_AMBIGUS_EXIGE_CONFLIT` dans [python/regles.py](../../python/regles.py).

### Piste 3 : trace

`motif_ecartement(e)` renvoie le motif et le mot : `code_non_conflit`, `blog`, `crime`, `crime_ambigu` (ou `garde`). [python/export_filtre.py](../../python/export_filtre.py) écrit les événements écartés avec une colonne `filtre_correct` à remplir (`y` : bien écarté, `n` : conflit retiré à tort) :

```bash
python3 python/export_filtre.py data/analyse/recent data/filtre/ecartes.csv [N] [--motif crime_ambigu]
```

Sur la fenêtre étudiée : 2 157 adresses distinctes écartées, dont 809 par un mot sûr et 29 par un mot ambigu. Les mots les plus fréquents : `murder` (112), `crash` (93), `arrested` (55), `charged` (50), `court` (46).

### Piste 4 : tests

[tests/test_filtre_crime.py](../../tests/test_filtre_crime.py) contient 9 tests : 13 faits divers à retirer, 4 conflits à garder (Haïti, Nigeria, Matamoros, Plateau), 6 faux positifs de l'ancien filtre qui sont maintenant gardés (le test vérifie aussi que l'ancien filtre se trompait), le cas du gouverneur, le pays de l'acteur, la trace du motif, et **deux échecs attendus** pour le point 2.2 (`couple-charged-with-theft`, `man-arrested-after-crisis-talks`). Suite complète : **34 tests, tous passent, 2 échecs attendus**.

## 2. Mesures

Données : 216 fichiers GDELT du 27/10 au 05/11/2026, 9 956 événements avant le filtre crime, échantillon de 100 annoté. Commande : `python3 python/mesure_filtre_crime.py data/analyse/recent calibrage/echantillon_100_annote.csv --liste`.

| Variante | Écartés (crime) | Dont mots ambigus | Conservés | Affichés (score ≥ 50) |
|---|---|---|---|---|
| Ancien (fragments) | 2 189 | 0 | 9 956 | 4 212 |
| Piste 1 | 2 188 | 123 | 9 957 | 4 222 |
| Piste 1+2 | 2 131 | 66 | 10 014 | 4 254 |
| **Piste 1+2b (retenue)** | **2 159** | 94 | **9 986** | **4 248** |

Calibrage manuel (classement révisé, 19 pertinents, seuil 50) :

| Variante | Retirés de l'échantillon | Dont pertinents | Gardés | Précision | Rappel |
|---|---|---|---|---|---|
| Ancien | 24 | 0 | 25 | 56 % | 74 % |
| Piste 1 | 23 | 0 | 26 | 54 % | 74 % |
| Piste 1+2 | 22 | 0 | 27 | 52 % | 74 % |
| **Piste 1+2b (retenue)** | 23 | 0 | 26 | **54 %** | 74 % |

### Lecture de ce que le nouveau filtre garde en plus

Le filtre garde maintenant **52 événements (19 articles distincts)** qu'il retirait. J'ai lu les 19 adresses (une seule personne, sans ouvrir les articles).

| Nature | Articles | Exemples |
|---|---|---|
| Conflit ou violence armée réels | 5 | raid contre un cartel à Matamoros (6 morts), frappe américaine sur l'ELN au Venezuela, hommes armés qui enlèvent deux personnes dans l'État du Plateau, enfants enlevés dans le centre du Nigeria, clercs enlevés dans le Zamfara |
| Sans rapport avec la criminalité, retirés à tort par l'ancien filtre | 10 | `injury` (5 articles sur des blessures de sportifs ou de personnalités), `courtesy`, `industrial`, `Sussex`, `Sensex`, `discharged` |
| Faits divers ou bruit gardés à la place | 4 | trafic d'une Nigériane, viol collectif, saisie de tigres lors d'un raid antidrogue, une affaire El Chapo |

Autrement dit : **5 conflits réels récupérés**, mais **14 articles sans intérêt** qui reviennent dans le pipeline. L'ancien filtre les écartait par accident (« injury » contenait « jury »). C'est maintenant au **score** de les écarter.

Dans l'échantillon, le seul événement concerné est le n°78 (soirée électorale organisée par « Sussex Strategy Group », non pertinent) : il revient avec un score de 56,2, donc affiché. D'où la précision de 56 % → 54 % au seuil 50. Le rappel ne change pas : **l'ancien filtre n'a retiré aucun pertinent de l'échantillon**, qui ne permet donc pas de voir les conflits qu'il perdait.

Dans l'autre sens, **22 événements sont retirés maintenant** alors qu'ils étaient gardés : formes que l'ancien filtre ne couvrait pas (`deputies`, `rapist`, le mot `sex` seul). Ce sont des faits divers (interventions de shérifs adjoints en Floride et ailleurs, accusation de viol visant un candidat américain…), sauf un, `ministry-of-sex` (une bagarre au parlement arménien), sans rapport avec la criminalité.

## 3. Verdict

- **Le défaut décrit est corrigé** : `haiti-gang-attack-kills-12` et `nigeria-bandits-kidnap-students` ne sont plus retirés, `industrial` et `courtesy` non plus.
- **Le gain est modeste en volume** : −30 événements écartés, +36 événements affichés sur 9 956, dont cinq conflits clairement réels dans les 19 articles relus.
- **Il a un coût visible** : l'ancien filtre cachait des faiblesses du score (une soirée électorale à 56 points). Elles sont désormais exposées. La précision de l'échantillon baisse de 2 points avec le seul événement n°78.

## 4. Limites

- **La liste de pays est un jugement.** Elle réunit des pays très différents (le Nigeria connaît à la fois des enlèvements par des groupes armés et de la criminalité de droit commun). La version 2b limite la casse en exigeant un acteur armé ou un code de conflit, mais cette condition dépend du codage automatique de GDELT.
- **Pas de rappel mesurable.** Aucun pertinent n'est retiré dans l'échantillon, donc on ne peut pas dire combien de conflits l'ancien filtre faisait réellement perdre. Les cinq articles récupérés sont des cas lus à la main sur 9 jours.
- **Le point 2.2 reste ouvert** : `couple-charged-with-theft` et `man-arrested-after-crisis-talks` passent encore le filtre.
- **Le filtre ne lit que l'adresse.** Une adresse sans titre lisible n'est ni retirée ni gardée sur la base d'un mot.
- **Chiffres de la relocalisation** : [RELOCALISATION.md](RELOCALISATION.md) a été établi avec l'ancien filtre. Le nouveau garde 30 événements de plus : ses chiffres bougent légèrement, je ne les ai pas rejoués un par un.
- **Écart avec les documents de `main`** : l'analyse du 04/11 compte 35 événements retirés dans l'échantillon, la mesure faite ici 24. La différence vient de la façon de compter (ici, seulement les événements qui passent le filtre strict et ne sont pas des blogs) et de la fenêtre.

## 5. Rejouer

```bash
bash scripts/telecharger_echantillon.sh recent 9
python3 python/mesure_filtre_crime.py data/analyse/recent calibrage/echantillon_100_annote.csv --liste
python3 python/export_filtre.py data/analyse/recent data/filtre/ecartes.csv 150
python3 -m unittest discover -s tests
```

Pour retrouver l'ancien comportement : `CRIME_MOTS_ENTIERS = False` dans `python/regles.py`.


## 6. Point 2.2 corrigé (6 novembre 2026)

Les mots de conflit qui **annulent** le retrait (`MOTS_CONFLIT_ARME`) sont maintenant cherchés comme mots entiers (`MOTS_CONFLIT_ENTIERS`, interrupteur `CONFLIT_MOTS_ENTIERS`) : `coup` ne trouve plus `couple`, `isis` plus `crisis`, `war` plus `award` ni `warrant`, `bomb` plus `bombay`, `shell` seul (société écran) ne compte plus.

Effet (27/10 au 05/11) : **2 159 → 2 249 évènements écartés** (+90, 32 articles), 0 en moins. J'ai lu les 32 adresses : des faits divers qui passaient grâce à un fragment (« couple », « award », « warren », « bombay »), et quelques articles politiques ou scientifiques sans rapport ; aucun conflit armé. Les deux tests en « échec attendu » passent maintenant, et un test de 11 adresses a été ajouté.
