# Relocalisation : conditions A1 et A2, conservation des deux lieux (A4)

> **Mise à jour du 06/11/2026** : voir la section 7 (centres Wikidata, lexique, lieu alternatif, A2 élargi coupé, seconde chance mesurée sur une autre semaine). Les chiffres des sections 3 à 6 datent du 05/11 et décrivent l'état d'alors.

Branche `modification-safa`, travail du 5 novembre 2026. Il traite le point 1.2 de [FRAGILITES.md](../qualite/FRAGILITES.md) : la relocalisation déplaçait tout événement situé aux États-Unis dès qu'un acteur était étranger, même quand le fait avait vraiment eu lieu aux États-Unis, et un déplacement pouvait faire passer un article hors sujet au-dessus du seuil d'affichage.

Les points B (centres de pays arbitraires) et C (limite de 500 lieux dans `construire_ref_pays.py`) du plan proposé ne sont **pas** traités ici.

## 1. Ce qui a été fait

| Option | Principe | Statut |
|---|---|---|
| **A1** | On ne déplace que si l'adresse de l'article contient un mot lié au pays de l'acteur | Fait |
| **A2** | On ne déplace que s'il y a un acteur armé ou un code de conflit | Fait, en deux versions (strict et élargi, voir 3) |
| **A4** | On garde les deux lieux au lieu de choisir | Fait |

Fichiers :

| Fichier | Rôle |
|---|---|
| [ref/mots_pays.csv](../../ref/mots_pays.csv) | Lexique de mots par pays pour A1 (démonymes, capitales, théâtres) |
| [python/regles.py](../../python/regles.py) | Les trois options, interrupteurs `RELOC_EXIGE_CONFLIT`, `RELOC_EXIGE_PAYS_DANS_URL`, `RELOC_CONFLIT_ELARGI_PAYS` |
| [python/mesure_relocalisation.py](../../python/mesure_relocalisation.py) | Compare cinq variantes sur les données et sur le calibrage manuel |
| [python/export_decisions_lieu.py](../../python/export_decisions_lieu.py) | Export des décisions et des indices, à annoter |
| [tests/test_relocalisation.py](../../tests/test_relocalisation.py) | 10 tests sur des événements fabriqués |
| [python/synthese.py](../../python/synthese.py) | Nouvelle colonne `deplacement_refuse` dans `foyers.csv` |
| [docs/reference/info_var.md](../reference/info_var.md), [docs/reference/synthese_conflits.md](../reference/synthese_conflits.md), [README.md](../../README.md) | Documentation mise à jour |

## 2. Comment ça marche

`localiser()` propose toujours un lieu alternatif quand un événement est aux États-Unis avec un acteur étranger (inchangé). Ce qui change, c'est la décision d'appliquer ce lieu, prise par `decision_relocalisation()` :

```
lieu aux États-Unis + acteur étranger ?  ── non ──► rien (pas de lieu alternatif)
        │ oui
A2 : acteur armé, ou code de conflit, ou deux pays différents ?  ── non ──► refus_pas_de_conflit
        │ oui
A1 : l'adresse contient un mot lié au pays de l'acteur ?          ── non ──► refus_url_sans_pays
        │ oui
      deplace
```

### A1 : l'adresse parle du pays

Mots recherchés dans le domaine et le chemin de l'adresse, pour chaque acteur étranger :
- le nom du pays (`ref/pays.csv`), le nom de l'acteur (« IRANIAN », « KREMLIN »), le lieu où GDELT situe l'acteur (« Tehran ») ;
- un mot de plus de 6 lettres en `-a` ou `-e` perd sa dernière lettre : « russia » trouve « russian », « ukraine » trouve « ukrainian » ;
- les mots de moins de 4 lettres et une liste de mots génériques (`president`, `police`, `army`, `united`, `republic`…) sont ignorés.

Une adresse sans titre lisible (`/opinion/88795`) échoue forcément : le déplacement est refusé.

### A2 : un conflit

Il faut un acteur armé (`MIL`, `REB`, `INS`…), ou un code de conflit (attentats, artillerie, frappes aériennes, violence de masse), ou, dans la version élargie, deux pays différents sans type d'acteur (RUSSIA contre UKRAINE).

### A4 : les deux lieux conservés

Quand un lieu alternatif existe, l'événement porte :

| Champ | Contenu |
|---|---|
| `lieu_gdelt_lat`, `_lon`, `_pays`, `_nom` | Lieu d'origine de GDELT |
| `lieu_acteur_lat`, `_lon`, `_pays`, `_nom` | Lieu proposé d'après l'acteur |
| `lieu_motif` | `deplace`, `refus_pas_de_conflit` ou `refus_url_sans_pays` |
| `lieu_corrige` | `1` seulement quand le motif est `deplace` |

Seul `deplace` remplace les champs `ActionGeo_*`, donc le score. Un événement refusé garde le lieu de GDELT (États-Unis, note de lieu 0), mais l'interface peut montrer le lieu alternatif avec `regles.lieu_a_afficher(e, prefere="acteur")`. La colonne `deplacement_refuse` de `foyers.csv` compte ces cas.

## 3. Mesures

Données : 216 fichiers GDELT du **27/10 au 05/11/2026** (9 956 événements après filtres) et l'échantillon de 100 annoté. Les 100 événements annotés ont tous été retrouvés dans ces fichiers. La composante « zone » est recalculée pour chaque variante.

Commande : `python3 python/mesure_relocalisation.py data/analyse/recent calibrage/echantillon_100_annote.csv`.

### 3.1 Sur les 9 956 événements

| Variante | Déplacés | Refusés (pas de conflit) | Refusés (adresse sans pays) | Affichés (score ≥ 50) |
|---|---|---|---|---|
| Ancienne règle | 439 | 0 | 0 | 4 278 |
| A2 strict seul | 116 | 323 | 0 | 4 178 |
| A1 seul | 180 | 0 | 259 | 4 218 |
| A1 + A2 strict | 46 | 323 | 70 | 4 171 |
| **A1 + A2 élargi (retenu)** | **108** | 171 | 160 | **4 208** |

Aucun événement n'est gagné : les conditions ne peuvent que retirer des déplacements, donc faire baisser des scores.

### 3.2 Sur le calibrage manuel (classement révisé, 19 pertinents, seuil 50)

| Variante | Gardés | Pertinents | Précision | Rappel |
|---|---|---|---|---|
| Ancienne règle | 26 | 15 | 58 % | 79 % |
| Toutes les variantes avec A1 ou A2 | 25 | 14 | 56 % | 74 % |

Les cinq variantes donnent le même résultat sur l'échantillon. Seules deux annotations changent :

| N° | Pertinent ? | Score ancien → nouveau | Décision |
|---|---|---|---|
| 25 | Oui | 61,4 → 43,4 | Refusé : tribune sur l'Ukraine de `kyivpost.com/opinion/88795`, acteurs « THE US » et « NATO », sans conflit ni mot du pays dans l'adresse |
| 21 | Non | 41,6 → 36,6 | Refusé : reste sous le seuil, sans effet |

Je l'avais prévu avant de mesurer : le n°25 est le cas où le déplacement avait aidé (43 → 63 dans `analyse_gdelt.md`). **Le prix de A1 et A2 sur l'échantillon est un pertinent perdu sur 19** (rappel 79 % → 74 %, précision 58 % → 56 %). Avec 19 pertinents, un événement vaut environ 5 points de rappel : cet écart est dans le bruit, il ne départage pas les variantes.

Le n°91 (article d'économie sur la Chine déplacé à Pékin, 40 → 57 dans la fenêtre de l'ancienne analyse) n'apparaît pas dans les événements qui changent sur cette fenêtre. Je n'ai pas vérifié son score dans l'ancienne règle ici.

### 3.3 Lecture des événements qui disparaissent

L'échantillon de 100 ne départage rien, j'ai donc lu à la main les **56 articles** (adresses) qui passent de « affiché » à « non affiché » entre l'ancienne règle et le réglage retenu. Lecture faite à partir des adresses seulement, par une seule personne.

- **Environ 45 sont hors sujet**, par exemple : une série télévisée, les donateurs d'un musée, des orques au large de la Californie, un dividende d'entreprise, des revêtements industriels, une course au Sénat en Caroline du Sud, un incendie de bar en Suisse, des élections de mi-mandat.
- **4 à 5 sont liés à un conflit réel** et sont perdus à tort :
  - `iran-takes-evidence-of-us-israeli-attacks-on-maritime-facilities` (PressTV) et `us-warns-allies-to-prepare-for-possible-iran-strikes-retaliation` : un seul acteur étranger sans type, donc pas de « conflit » au sens de A2 ;
  - `pakistan-bound-cargo-vessel-targeted-near-hormuz-strait` : l'adresse ne contient ni « iran » ni « israel » ;
  - `tucker-carlson-trump-iran-nuclear-strike-claim` (Iran et Israël, mais sans type d'acteur ni mot-clé dans l'adresse reconnu par A2).
- Le reste est ambigu (politique américaine liée à l'Iran, ex. `iran-us-midterm-elections`).

Le tri est donc favorable : environ 4 articles sur 5 retirés sont du bruit (45 sur 56). L'étiquette faible donne 9 « conflit », 14 « fait divers », 45 « inconnu » sur les 70 événements concernés, ce qui va dans le même sens sans le prouver.

### 3.4 Pourquoi A2 « élargi » est retenu au lieu de A2 « strict »

Le réglage strict (acteur armé ou code de conflit seulement) retirait 47 événements affichés de plus que A1 seul. Parmi eux, des frappes russes sur l'Ukraine codées 190 avec deux pays sans type (`zelenskyy-says-13-killed-in-russian-strike-on-dnipro`, `russia-lavrov-zelenskyy-ukraine`) : un vrai conflit perdu.

La version élargie accepte aussi « deux pays différents, sans type ». Cela garde ces cas, et A1 écarte tout de même les faits sans rapport (orques, dividendes), puisque leur adresse ne parle pas du pays.

**C'est un écart avec A2 tel que je l'avais défini** (« acteur armé ou code de conflit »). La version stricte reste disponible : `RELOC_CONFLIT_ELARGI_PAYS = False`. Sur l'échantillon, les deux donnent le même résultat. Je ne peux pas les départager avec 100 annotations : le choix repose sur la lecture du 3.3.

### 3.5 Mise à jour : lexique de mots par pays (`ref/mots_pays.csv`)

Demande : une liste de mots plus générale pour A1, afin de ne pas sur-filtrer. A1 s'appuyait sur le nom du pays et le nom de l'acteur ; le lexique ajoute, pour 46 pays liés à des conflits, des démonymes, des capitales, des chefs d'État et des lieux d'opérations (Ormuz, Rafah, Donbass, Darfour, Kivu…). Un mot de moins de 4 lettres doit être entier (`idf` mais pas `idfa`), une expression avec tiret (`west-bank`) est cherchée telle quelle.

Les homonymes sont volontairement exclus : `georgia` (État américain), `niger` (début de `nigeria`), `jordan` (basketteur), `india` (début de `indiana`), `gang` et `cartel` (criminalité locale, déjà traitée par le filtre « criminalité »). Un test vérifie ces exclusions.

Effet mesuré sur les mêmes 9 956 événements :

| Variante | Déplacés avant le lexique | Après | Affichés avant → après |
|---|---|---|---|
| A1 seul | 180 | 187 | 4 218 → 4 219 |
| **A1 + A2 élargi (retenu)** | 108 | 113 | 4 208 → 4 209 |

**L'effet est faible : +5 à +7 événements déplacés.** Le lexique récupère le cargo visé près d'Ormuz (Iran–Israël, adresse sans « iran » ni « israel »), mais pas les autres pertinents perdus. Le sur-filtrage vient surtout de **A2** : sur les 171 refus « pas de conflit », il y a 66 événements sans acteur, 42 acteurs d'État seuls, 36 « autres » et 27 de type police ou civils. A1 refuse 155 événements (103 d'entre eux « deux pays »). Le calibrage manuel ne change pas (mêmes deux annotations touchées, n°25 et n°21).

Limites : le lexique est écrit à la main et ne couvre que 46 pays. Un pays absent retombe sur l'ancienne règle (nom du pays + nom de l'acteur). Je l'ai rédigé après avoir lu les 56 adresses du 3.3 : « Ormuz » y figurait, d'où un risque d'ajustement à ces exemples, même si les mots ajoutés sont généraux.

### 3.6 Seconde chance pour les refus de A2 (testée sur les 171 refus)

Idée : un événement refusé parce qu'il n'a ni acteur armé ni code de conflit est quand même déplacé si son adresse contient **à la fois** un mot du pays (A1) **et** un mot de conflit entier (`strike`, `missile`, `attack`, `drone`, `ceasefire`, `troops`… liste `MOTS_CONFLIT_URL`, sans fragments : `award` ne contient pas `war`). Motif enregistré : `deplace_seconde_chance`. Interrupteur : `RELOC_SECONDE_CHANCE`.

Demandée en test d'abord, sans généralisation immédiate, avec une condition : récupérer des conflits réels sans multiplier les relocalisations erronées.

**Résultat sur les 171 refus (9 956 événements)**

| Mesure | Valeur |
|---|---|
| Refus « pas de conflit » avant | 171 |
| Récupérés (déplacés) | **22 événements, 13 articles** |
| Affichés (score ≥ 50) grâce à elle | 3 (aucun avant) |
| Affichés au total | 4 209 → 4 212 |
| Calibrage manuel (seuil 50, 19 pertinents) | inchangé : 56 % de précision, 74 % de rappel |

**Lecture des 13 articles** (adresses seulement, une seule personne) :

| Nature | Nombre | Exemples |
|---|---|---|
| Événement de conflit réel | 7 | frappes américaines sur l'île de Qeshm, drone américain abattu par les Gardiens de la révolution, attaques américano-israéliennes sur des installations maritimes iraniennes, alerte américaine sur d'éventuelles frappes de représailles iraniennes |
| Diplomatie ou commentaire sur la guerre | 5 | négociateur iranien, « 7 conditions de l'Iran », rôle diplomatique de Melania Trump dans un cessez-le-feu |
| Lieu proposé douteux | 3 | des évacués d'Oleshky (Ukraine) envoyés en **Norvège**, un cessez-le-feu Russie–Ukraine envoyé à **Kherson**, une « guerre de Bukele en Haïti » envoyée au **Salvador** |

Ces catégories se recoupent : les trois lieux douteux sont aussi comptés dans les deux premières lignes.

Les trois événements qui passent le seuil (alerte américaine, PressTV, Tucker Carlson sur une frappe nucléaire iranienne) sont tous liés au conflit Iran–États-Unis. Aucune relocalisation douteuse ne touche un événement affiché : les trois lieux douteux restent sous 50.

**Verdict : critère rempli, modestement.** Elle récupère de vrais conflits sans fabriquer de fausses alertes affichées. Je l'ai donc **activée par défaut** (`RELOC_SECONDE_CHANCE = True`), mais l'évidence est mince :
- 13 articles seulement, **concentrés sur un seul conflit** (Iran–États-Unis, l'actualité de la semaine) ;
- 5 articles sur 13 sont de la diplomatie, dont la pertinence dépend de la définition de « pertinent » (non tranchée, voir `analyse_gdelt.md`) ;
- les lieux douteux montrent un défaut qui n'est **pas** nouveau : quand le lieu alternatif est celui que GDELT donne à l'acteur dans l'article, il peut être sans rapport avec le conflit (Norvège, Salvador). Il touche aussi les déplacements acceptés par A1 + A2.

Pour revenir en arrière : `RELOC_SECONDE_CHANCE = False`.

### 3.7 A4 en vue d'un score de confiance géographique

L'objectif n'est plus seulement de décider oui ou non, mais de pouvoir **mesurer** la confiance dans un lieu. Chaque événement qui a un lieu alternatif enregistre donc, en plus des deux lieux et du motif, **les indices qui ont servi à décider** :

| Champ | Valeurs | Signification |
|---|---|---|
| `lieu_methode` | `acteur_geo`, `centre_pays` | Le lieu proposé vient du lieu de l'acteur dans l'article, ou du centre de son pays |
| `lieu_cat_acteurs` | `arme`, `pays`, `etat`, `autre`, `fait_divers`, `vide` | Catégorie des acteurs |
| `lieu_code_conflit` | `0`, `1` | Le code CAMEO est un vrai code de conflit |
| `lieu_pays_url` | `0`, `1` | L'adresse parle du pays |
| `lieu_mot_conflit_url` | `0`, `1` | L'adresse contient un mot de conflit |
| `lieu_motif` | `deplace`, `deplace_seconde_chance`, `refus_pas_de_conflit`, `refus_url_sans_pays` | Décision |

[python/export_decisions_lieu.py](../../python/export_decisions_lieu.py) écrit une ligne par décision avec tous ces champs et une colonne vide `lieu_correct` (`y` / `n` / `?`) à remplir à la main. Sur la fenêtre étudiée : **439 décisions** (113 déplacements, 22 secondes chances, 149 refus « pas de conflit », 155 refus « adresse sans pays » ; 239 lieux au centre d'un pays, 200 au lieu de l'acteur).

La suite prévue, **non faite** : annoter un échantillon de ces lignes (par exemple 150 tirées au hasard avec `python3 python/export_decisions_lieu.py DOSSIER SORTIE.csv 150`), estimer pour chaque indice la part de lieux corrects, puis en tirer un score (régression logistique simple ou table de fiabilités) au lieu de poids écrits à la main. Il faut au moins quelques centaines de lignes annotées pour que le résultat ait un sens ; avec 22 secondes chances et 13 articles, on en est loin.

## 4. Tests

`python3 -m unittest discover -s tests` : **25 tests, tous passent** (8 de la table des pays, 17 de la relocalisation : conditions, lexique, seconde chance, indices). Les nouveaux vérifient :

- déplacement quand l'acteur est armé et l'adresse parle du pays ;
- conservation des deux lieux (`lieu_gdelt_*`, `lieu_acteur_*`) ;
- refus si l'adresse ne parle pas du pays, sans déplacement mais avec lieu alternatif conservé ;
- refus pour un article d'économie sans conflit ;
- cas « RUSSIA contre UKRAINE » déplacé en mode élargi, refusé en mode strict ;
- les deux conditions peuvent être coupées (ancien comportement) ;
- aucun lieu alternatif pour un événement hors des États-Unis, ni pour un acteur américain seul ;
- `lieu_a_afficher` ;
- les mots recherchés pour l'Ukraine (`ukrain`, `kyiv`…).

Sur la synthèse en foyers (`python/synthese.py`, même fenêtre) : 583 foyers dont 40 conflits récurrents, 92 événements déplacés et 67 refusés parmi les événements affichés.

## 5. Limites

- **Échantillon de calibrage trop petit pour conclure.** Deux annotations sur 100 changent. La justification de A1 et A2 repose sur la lecture de 56 adresses, par une seule personne et sans ouvrir les articles.
- **A1 dépend de l'adresse.** Une adresse sans titre lisible (`/story/9381824/`, `/opinion/88795`) échoue même pour un vrai conflit. Une partie des 160 refus « adresse sans pays » sont de ce type, et le n°25 est dans ce cas.
- **Mots de recherche heuristiques.** La liste des mots génériques est écrite à la main, la règle « perdre la dernière lettre » est grossière (`chin` n'est pas retenu, mais « china » ne trouve pas « chinese » sans le nom de l'acteur). Les noms d'acteurs sont ceux du codage automatique de GDELT.
- **Un acteur étranger sans type n'est pas un conflit.** Les cas Iran seul (PressTV) sont perdus : on ne sait pas si l'événement est armé.
- **Les événements refusés restent aux États-Unis.** Leur note de lieu est 0, donc ils passent rarement le seuil : un vrai fait américain n'est plus déplacé, mais il n'est pas non plus affiché s'il est mal noté.
- **A4 n'est pas encore utilisée par une interface et aucune décision n'a encore été annotée.** Les champs et la fonction `lieu_a_afficher` existent, l'application Streamlit n'est pas écrite. `carte.html` (prototype) n'utilise rien de tout cela.
- **Fenêtre différente des documents.** Les chiffres de `analyse_gdelt.md` (25/10 → 03/11) ne se comparent pas directement à ceux d'ici (27/10 → 05/11). Dans les deux cas, l'ancienne règle donne environ 58 % de précision et 79 % de rappel sur le classement révisé.
- **Pas de seconde échantillon.** Le plan du calibrage (100 nouveaux événements classés à la main) reste à faire pour confirmer que A1 et A2 ne coûtent pas trop de rappel.

## 6. Rejouer

```bash
bash scripts/telecharger_echantillon.sh recent 9
python3 python/mesure_relocalisation.py data/analyse/recent calibrage/echantillon_100_annote.csv
python3 python/synthese.py data/analyse/recent data/synthese/foyers.csv
python3 -m unittest discover -s tests
```

Pour retrouver l'ancien comportement : `RELOC_EXIGE_CONFLIT = False` et `RELOC_EXIGE_PAYS_DANS_URL = False` dans `python/regles.py`.


## 7. Mise à jour du 6 novembre 2026

### 7.1 Centres de pays de référence (point B) et fin de la limite de 500 lieux (point C)

- [python/centres_pays.py](../../python/centres_pays.py) interroge l'**API SPARQL de Wikidata** (sans clé) : coordonnée (P625) de chaque pays par son code ISO alpha-3 (P298). Résultat versionné dans `ref/centres_pays.csv` (257 pays) ; la carte n'appelle pas l'API.
- [python/construire_ref_pays.py](../../python/construire_ref_pays.py) prend ce centre pour chaque pays, sauf décision manuelle ; le centre tiré de GDELT ne sert plus qu'en repli. Nouvelle colonne `source_centre` dans `ref/pays.csv` : 177 `wikidata`, 18 `correction`, 0 `gdelt`. Correspondance `TMP` (CAMEO) → `TLS` (ISO) pour le Timor oriental.
- La médiane des lieux n'est plus limitée aux 500 premiers par pays : elle ne dépend plus de l'ordre des fichiers.
- Table reconstruite : **mêmes 195 pays, mêmes codes FIPS** ; seuls les centres changent. Écarts avec les anciens centres : moins de 250 km pour la plupart, 2 017 km pour Kiribati, 353 km pour la RDC (ancien `0, 25`, maintenant `-2,88 / 23,66`).

### 7.2 Lexique et condition A1 (fragilité 10.2)

Relevé sur le corpus : un défaut plus grave que les homonymes. Le lieu de l'acteur étranger était ajouté aux mots du pays **même quand il était aux États-Unis** : « florida », « georgia », « seattle » dans l'adresse validaient A1 pour un acteur ghanéen ou haïtien. Et le **nom du site** comptait (« haitiantimes », « ghanamma »).

- Le lieu de l'acteur ne compte que hors des États-Unis (`A1_LIEU_ACTEUR_HORS_US`).
- Seul le chemin de l'adresse est lu, pas le nom du site (`A1_CHEMIN_SEUL`).
- Expressions et mots trompeurs écartés (`A1_EXCLUSIONS`) : `new-mexico`, `papua-new-guinea`, `equatorial-guinea`, `indiana`, `chinatown`, `polished`, `jersey`…

Effet (27/10 au 05/11) : **11 déplacements de moins**, tous des faits américains ou sans rapport (Flávio Bolsonaro à Miami, course-poursuite à Houston, restaurants de Seattle), aucun conflit étranger perdu.

### 7.3 Lieu alternatif cohérent (fragilité 10.4)

Le lieu de l'acteur cité dans l'article n'est retenu que s'il est dans le pays de **l'un des deux acteurs** (`RELOC_LIEU_ACTEUR_COHERENT`) ; sinon, centre du pays de l'acteur. 6 évènements changent de lieu : coupure de courant à Khartoum (Royaume-Uni → Soudan), évacués d'Oleshky (Norvège → Ukraine), preuves iraniennes d'attaques (Oman → Iran). **Un cas discutable** : une menace d'assassinat iranienne, placée à Téhéran, part au centre d'Israël.

### 7.4 A2 élargi coupé (fragilité 10.5)

Mesuré sur deux semaines, avec la seconde chance active :

| Semaine | Articles déplacés en plus par A2 élargi | Dont vrais faits armés |
|---|---|---|
| 27/10 au 05/11 | 26 | 1 (cargo visé près d'Ormuz) |
| 13 au 19/10 | 37 | environ 8, dont la plupart récupérés aussi sans A2 élargi (seconde chance) |

Le reste : crapauds en Australie, cinéma hongrois, ville hantée de l'Ontario, élections au Michigan… **`RELOC_CONFLIT_ELARGI_PAYS = False`**. Les frappes russes qui avaient motivé A2 élargi (section 3.4) sont maintenant récupérées par la seconde chance, ajoutée après. Vrais faits perdus sur les deux semaines : `ukraine-hits-russian-oil-facilities` (« hits » n'est pas dans `MOTS_CONFLIT_URL`) et le cargo d'Ormuz. Sur l'échantillon de réglage, ce changement ne modifie ni la précision ni le rappel ([SCORE.md](SCORE.md)).

### 7.5 Seconde chance sur une autre semaine (fragilité 10.3)

13 au 19/10 : 21 évènements, **15 articles**. Environ la moitié sont des faits réels (débris de missile à Riyad, attaques de colons en Cisjordanie contre des journalistes et des diplomates, incendie d'un bâtiment de l'Aramco) ; l'autre moitié est sans rapport (festival de Busan, campagne sénatoriale en Alaska, mémoires d'un ayatollah, naufrage en Basse-Californie). Gardée : elle récupère des faits que A2 strict perdrait, au prix d'environ un déplacement inutile sur deux.

### 7.6 Résultat

Fenêtre du 27/10 au 05/11 : **82 évènements déplacés** sur 9 896 nettoyés (135 le 05/11, 439 avant toute correction).

### 7.7 Limites qui restent

- Le centre Wikidata est un point par pays, toujours arbitraire pour les grands pays (Russie : en Sibérie centrale).
- Lexique et mots trompeurs écrits à la main ; `MOTS_CONFLIT_URL` aussi (« hits » absent).
- Aucune décision de relocalisation n'est encore annotée : le score de confiance géographique (section 3.7) n'existe toujours pas.
