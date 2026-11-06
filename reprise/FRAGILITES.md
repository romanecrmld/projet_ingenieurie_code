# Fragilités des actions déjà réalisées

Complément de [REPRISE.md](REPRISE.md), écrit le 5 novembre 2026 après relecture du code et de la documentation.

Légende :
- **[Vérifié]** : constaté en exécutant le code ou en lisant les données du dépôt.
- **[Lecture]** : déduit du code ou des documents, non exécuté.
- Statut sur la branche `modification-safa` : **Corrigé**, **Partiel**, **Non traité**, **Nouveau** (introduit ou révélé par les corrections).
- Gravité : **Haute** (fausse des résultats ou bloque la suite), **Moyenne**, **Faible**.

## Synthèse

| # | Fragilité | Gravité | Zone | Statut |
|---|---|---|---|---|
| 1 | `ref/pays.csv` contient des correspondances fausses (Palestine → Israël, « Occident » → Russie…) | Haute | Relocalisation | **Corrigé** ([CORRECTION_PAYS.md](CORRECTION_PAYS.md)) |
| 1b | La relocalisation déplace trop (faits réellement aux États-Unis, fausses alertes), centres de pays arbitraires | Haute | Relocalisation | **Partiel** : déplacements corrigés ([RELOCALISATION.md](RELOCALISATION.md)), centres et limite de 500 lieux non traités |
| 2 | Filtre « criminalité locale » : recherche par fragments de mots, il retire de vrais conflits (gangs en Haïti, enlèvements au Nigeria) | Haute | Filtres | **Corrigé** (2.1, [FILTRE_CRIME.md](FILTRE_CRIME.md)) ; 2.2 (mots de conflit) non traité |
| 3 | Le seuil de 50 a été réglé et évalué sur le même échantillon de 100 (19 pertinents) | Haute | Calibrage | **Partiel** : incertitude affichée, 2e échantillon fait avec deux échantillons annotés seulement par Claude (titres seuls) ([VALIDATION.md](VALIDATION.md)) |
| 4 | La composante « zone » dépend de la taille de la fenêtre : inutilisable telle quelle sur 15 minutes de données | Haute | Score | **Partiel** : fenêtre fixe de 9 jours ([FENETRE_ZONE.md](FENETRE_ZONE.md)), l'historique persisté manque |
| 5 | Les statuts `corrobore` / `non_verifie` ne correspondent pas à la définition du cahier des charges | Moyenne | Score | Non traité |
| 6 | Un foyer = une région, pas un conflit ; faux positifs (Toronto, Pékin, Séoul) | Moyenne | Synthèse | Non traité |
| 7 | Tout repose sur l'adresse de l'article (titre tiré de l'URL) | Moyenne | Filtres, synthèse | **Nouveau** : A1 et la seconde chance en dépendent aussi (voir 10) |
| 8 | Les conflits mal couverts par GDELT sont absents, sans solution à ce jour | Haute | Données | Non traité |
| 9 | Prototype : pas de portabilité Linux (`open`), pas d'échappement HTML, pas de verrou | Moyenne | Prototype | Non traité |
| 10 | Aucun test automatisé, `data/` non versionné | Moyenne | Méthode | **Partiel** : 76 tests ([TESTS.md](TESTS.md)) couvrant les règles, le score, la table des pays, la relocalisation, le filtre crime, la fenêtre des zones, les statistiques, la syntaxe des scripts bash et un parcours complet sur données fabriquées ; scripts bash non exécutés, pas d'intégration continue ; `data/` toujours non versionné |
| 11 | Fragilités propres aux corrections de la branche | Moyenne | Relocalisation | **Nouveau** : voir section 10 |

---

## 1. Relocalisation et table des pays

### 1.1 `ref/pays.csv` contient des correspondances fausses [Vérifié, corrigé sur la branche `modification-safa`, voir [CORRECTION_PAYS.md](CORRECTION_PAYS.md)]

[construire_ref_pays.py](../python/construire_ref_pays.py) déduit le code pays FIPS de chaque code CAMEO en prenant le plus fréquent, sans vérifier que le code CAMEO est bien un **pays**. Or GDELT utilise aussi des codes de **régions et de groupes** (Occident, Asie du Sud-Est…). Extrait du fichier généré :

| Code CAMEO | Signification réelle | Associé à | Occurrences |
|---|---|---|---|
| `PSE` | Palestine | **Israël** (`IS`, centre 31,5 / 34,75) | 1 570 |
| `WST` | Occident (« Western ») | **Russie** (`RS`) | 48 |
| `SEA` | Asie du Sud-Est | Philippines | 122 |
| `MEA` | Moyen-Orient | Égypte | 10 |
| `AFR` | Afrique | **Afrique du Sud** | 1 559 |
| `ASA` | Asie | Inde | 6 |
| `CAS` | Asie centrale | Kirghizistan | 6 |
| `SAS` | Asie du Sud | États-Unis | 17 |
| `CRB` | Caraïbes | Bangladesh (`BG`) | — |

**Correction du 05/11/2026** : une première version de ce tableau citait `MUS` (Musulmans) et `ISL` (Islamique). C'était faux : dans le champ pays de l'acteur, `MUS` est Maurice et `ISL` l'Islande (table officielle CAMEO.country.txt) ; les religions sont dans d'autres colonnes. Ces deux lignes de `pays.csv` étaient donc correctes (le centre de Maurice était en revanche faux).

Autres anomalies : `COD` (RDC) et `COG` (Congo) ont des centres `0, 25` et `-1, 15` approximatifs ; `BHS` et `KNA` partagent le même code `BF` ; 10 lignes ont moins de 10 occurrences.

Conséquence : quand un événement est placé aux États-Unis avec un acteur « Palestinien », « Occidental » ou « Africain », `localiser()` le déplace au centre d'Israël, de la Russie ou de l'Afrique du Sud. Sur les 388 événements relocalisés en 9 jours, cette part n'a pas été mesurée.

Piste : exclure les codes qui ne sont pas des pays (table officielle `CAMEO.country.txt`), ou comparer avec une table ISO de référence.

### 1.2 Principe de la relocalisation [Lecture ; corrigé en partie sur la branche `modification-safa`, voir [RELOCALISATION.md](RELOCALISATION.md)]

- Tout événement situé aux États-Unis avec un acteur non américain est déplacé, y compris quand le fait **a vraiment eu lieu** aux États-Unis (attentat commis par un étranger, différend commercial avec le Canada). **Corrigé en grande partie** : conditions A1 (adresse) et A2 (conflit) et seconde chance, déplacements 439 → 135 sur 9 956 événements. Reste un risque résiduel (voir section 10).
- Le centre d'un pays est un point arbitraire (médiane des lieux cités, ou lieu « pays » de GDELT) : plusieurs événements se superposent exactement au même point. Pour la RDC, le centre est `0, 25`. **Non traité** (point B : centroïdes de référence). Seul le centre de Maurice, faux (îles Mariannes), a été corrigé à la main.
- L'événement est un « acteur 1 fait X à acteur 2 » : le lieu de l'acteur 2 n'est pas forcément celui de l'action. **Partiel** : A2 exige un conflit, mais le lieu alternatif pris dans l'article peut rester sans rapport (voir 10.4).
- Un article d'économie sur la Chine est déplacé à Pékin et passe de 40 à 57 : **une fausse alerte créée par la relocalisation** (n°91, documenté dans `analyse_gdelt.md`). **Traité par A2** ; sur la fenêtre du 27/10 au 05/11, ce cas précis n'apparaît pas parmi les événements qui changent, je n'ai pas vérifié son score.
- Les points de `construire_ref_pays.py` sont limités aux 500 premiers par pays (`len(points[...]) < 500`) : l'échantillon dépend de l'ordre des fichiers. **Non traité** (point C).
- La table est déduite de 9 jours de données : les petits pays sont mal ou pas représentés (199 lignes). **Partiel** : liste blanche de pays officiels et 18 corrections manuelles (195 lignes), mais le lien CAMEO → FIPS reste déduit des données.

## 2. Filtres de nettoyage

### 2.1 Filtre « criminalité locale » trop large [Vérifié ; corrigé sur la branche `modification-safa`, voir [FILTRE_CRIME.md](FILTRE_CRIME.md)]

> **Correction du 05/11/2026** : mots entiers avec leurs terminaisons, mots ambigus (`gang`, `cartel`, `kidnap`, `drug`…) ignorés dans les pays de violence armée si l'événement a aussi un acteur armé ou un code de conflit, trace du motif de retrait, 34 tests. Les quatre adresses du tableau ci-dessous ne sont plus retirées. Coût mesuré : voir section 10.8. Le texte ci-dessous décrit l'état **avant** correction.

[regles.py](../python/regles.py) (`MOTS_CRIME`) cherche des **fragments** dans l'adresse, sans limite de mot. Résultats de test :

| Adresse | Filtre crime | Pourquoi | Verdict |
|---|---|---|---|
| `haiti-gang-attack-kills-12` | retirée | `gang` | **Erreur** : conflit armé réel (Haïti figure dans la liste à ajouter) |
| `nigeria-bandits-kidnap-students` | retirée | `kidnap` | **Erreur** probable : banditisme armé au Nigeria |
| `industrial-park-reopens` | retirée | `trial` dans « industrial » | **Erreur** |
| `courtesy-visit…` | retirée | `court` dans « courtesy » | **Erreur** |

Le filtre retire aussi `cartel` et `drug` (guerre de la drogue au Mexique) sauf si un mot de conflit apparaît. Les 35 événements « tous non pertinents » retirés dans l'échantillon sont corrects, mais l'échantillon ne contenait pas ces cas.

### 2.2 Les mots de conflit qui annulent le filtre sont aussi des fragments [Vérifié ; **non corrigé**, deux tests en « échec attendu »]

`MOTS_CONFLIT_ARME` contient `coup`, `isis`, `war`, `idf`, `rsf`… Ils se trouvent dans des mots ordinaires :

| Mot de conflit | Faux déclencheur |
|---|---|
| `coup` | « co**upl**e » : `couple-charged-with-theft` n'est **pas** retiré |
| `isis` | « cr**isis** » : `man-arrested-after-crisis-talks` n'est pas retiré |
| `war` | « **award**-winner », « to**ward**s », « **war**rant » |

Le filtre rate donc des faits divers, et en retire des vrais conflits : les deux erreurs coexistent.

### 2.3 Filtre blogs [Lecture]

- Les listes de domaines et de chemins (`/commentary/`, `/editorial/`, `/tag/`…) sont écrites à la main. Sur 9 jours, aucun article n'était sur une plateforme de blog : cette partie n'a jamais été testée sur un vrai cas.
- Le chemin `/category/` a été retiré après un faux positif (la frappe birmane n°88). Les chemins `/column/`, `/blog/` peuvent produire le même type d'erreur sur d'autres médias.
- Le filtre ne reconnaît ni les tribunes sans mot-clé dans l'URL, ni les communiqués de presse, ni les sites partisans.

### 2.4 Filtre strict par codes CAMEO [Lecture]

- Il retire tout le reste de la famille 18 : le code 180 (violence non conventionnelle), 10,5 % des candidats, est supprimé sauf acteur armé. Les agressions de groupes non catégorisés disparaissent.
- Les codes 190 (52 % des candidats), 193 et 192 sont les plus bruités, et sont gardés avec un score réduit. Le code 192 (occupation) est reconnu comme plus bruité que prévu.
- Le filtre `ACTEURS_ARMES` contient `IMG` (groupes multinationaux) : un `IMG` comme Amnesty ou une ONG armée est traité comme un acteur armé. Non testé.

## 3. Score

### 3.1 Composante « zone » dépendante de la fenêtre [Vérifié ; partiellement corrigé sur la branche `modification-safa`, voir [FENETRE_ZONE.md](FENETRE_ZONE.md)]

> **Correction du 06/11/2026** : une seule fonction `parts_zone` (six scripts la recopiaient) avec un dénominateur fixe de 9 jours et une fenêtre glissante. Sur un lot d'un jour, plus aucune région n'est « active » à tort (13 sur 13 avant, 0 sur 13 maintenant). **Non résolu** : le score d'un même événement ne devient pas plus stable (écart moyen 1,28 → 1,41 point) ; il faut un historique persisté, dont seul le paramètre existe. Coût mesuré : voir section 10.9. Le texte ci-dessous décrit l'état **avant** correction.

`part_zone` = jours où la zone a eu un combat net ÷ jours de la fenêtre. Dans `synthese.py` et `evaluer_calibrage.py`, la fenêtre est celle du corpus passé en argument.

- Sur 15 minutes de données (le rythme de collecte prévu), il n'y a qu'**un jour** : toute zone avec un événement a `part_zone = 1`, tout est « zone active ».
- Sur 9 jours, il suffit de 3 jours pour dépasser le seuil 0,3. Sur 30 jours, il faudrait 9 jours. Le seuil d'activité (0,3) n'a jamais été calibré sur 30 jours.
- Le score d'un même événement change donc selon la taille du corpus : le seuil de 50 n'est valable que pour la fenêtre de 9 jours utilisée au calibrage.
- La zone est la région ADM1, ou le pays si la région est inconnue : une grande région noie un foyer local.
- Le jour utilisé est `DATEADDED` (date de détection), pas la date des faits.

### 3.2 Composantes neutres ou faibles [Lecture]

- **Importance** : constante à 0,5 (10 points × 0,5 = 5 points pour tous). Elle décale tous les scores de 5 points sans rien trier. Le seuil de 50 est en réalité 45 sans cette constante.
- **Couverture** : `NumArticles` en échelle logarithmique plafonnée à 10 articles. L'analyse montre que 96,8 % des candidats n'ont qu'une source : la composante est faible pour la grande majorité.
- Les poids (30/20/20/10/10/10) ont été choisis à la main puis seuls les lieux ont été recalibrés. Aucune optimisation, aucune validation croisée.
- Le malus d'ancienneté (15 points si écart > 7 jours) ne concerne que 1,6 % des événements. Il n'est pas validé sur l'échantillon.

### 3.3 Statuts qui ne veulent pas dire ce qu'ils disent [Lecture]

`statut()` renvoie `corrobore` dès que le **score** est ≥ 50. Dans le cahier des charges, `corrobore` signifie « au moins 3 sources indépendantes en 48 h ». Un événement à une seule source peut donc être « corroboré ». Le statut `confirme` (ACLED/UCDP) n'est produit nulle part. Risque : afficher « vérifié » sur une carte alors que rien n'a été vérifié.

### 3.4 Catégories d'acteurs [Lecture]

- La catégorie `pays` (deux pays différents, sans type) donne 0,7 : un article sur un différend commercial USA/Chine avec un code 19x entre dans cette catégorie. Le cas Canada/États-Unis a été corrigé pour la zone, pas pour le score.
- Les types d'acteurs viennent d'un codage automatique (Actor1Type1/2/3). Aucune mesure d'erreur.
- GOV + COP sans autre type (police gouvernementale) est traité comme `etat` (0,5) : le cas du Yémen sur le prix du pétrole obtient 68. Non corrigé.

## 4. Calibrage et évaluation

### 4.1 Échantillon trop petit et utilisé deux fois [Vérifié ; partiellement traité sur la branche `modification-safa`, voir [VALIDATION.md](VALIDATION.md)]

> **Correction du 06/11/2026** : intervalles de confiance (Wilson) dans l'évaluation (au seuil 50 : précision 52 % [33-70], rappel 68 % [46-85]) ; deuxième échantillon de 150 événements tiré, d'un autre moment, stratifié par score, règles gelées, à annoter à l'aveugle. **Non résolu tant qu'il n'est pas annoté.** Voir section 10.10. Le texte ci-dessous décrit l'état **avant** correction.

- **19 pertinents sur 100** après révision. Un seul article qui change de côté fait varier la précision d'environ 2 points et le rappel d'environ 5 points. L'intervalle réel est de ±10 à 20 points (le document le dit).
- Le seuil de 50, les filtres du 04/11 et le chemin `/category/` ont été décidés **en regardant les mêmes 100 événements** qui servent ensuite à les évaluer. Les chiffres « 56 % / 79 % » sont donc optimistes (sur-apprentissage). Exemple : la règle `/category/` a été retirée à cause du n°88, ce qui améliore mécaniquement le résultat.
- Les 100 événements viennent de **24 fichiers sur 2 jours** (02–03/11) : un seul moment de l'actualité, avec les conflits du moment surreprésentés.

### 4.2 Étiquettes [Lecture ; critères écrits, annotation à refaire, voir [VALIDATION.md](VALIDATION.md)]

> **Correction du 06/11/2026** : [calibrage/CRITERES.md](../calibrage/CRITERES.md) (proposition à valider), deux colonnes d'annotateurs, kappa, fichier sans score. Le premier échantillon **n'a pas été réétiqueté**.

- Un seul annotateur, sans critère écrit avant de commencer. Les cas ambigus (analyses de guerre, diplomatie, violence armée non étatique, essais de missiles) sont classés sans règle unique : n°86 est « n » et n°14, 36, 37 sont « y » pour des textes du même genre.
- Cinq étiquettes ont été corrigées **après** avoir vu les scores. Les corrections sont justifiées dans le document, mais le risque d'ajuster l'étiquette au score existe. Les deux colonnes (`Opinion`, `opinion_revisee`) sont conservées, ce qui limite le problème.
- Les 5 corrections reposent sur 10 articles relus en entier et le reste d'après le titre.
- L'échantillon tire 1 événement par article : les gros articles (nombreux événements) pèsent comme les petits, alors que l'affichage de la carte est par événement.

### 4.3 Étiquette faible [Lecture]

`analyse_gdelt.py` classe les événements d'après des mots de l'adresse. La liste « conflit » contient `attack`, `strike`, `raid`, `conflict`, la liste « fait divers » `election`, `student`, `game`, `fire-`, `teen`. Elle est circulaire avec les filtres de `regles.py` (mêmes mots). Les tableaux de l'analyse qui l'utilisent comparent des règles entre elles, ils ne mesurent pas la précision. Plus de la moitié des articles sont « inconnu » ou « mixte ». L'évaluation du filtre « criminalité locale » a dû passer par l'échantillon manuel pour cette raison.

### 4.4 Un tableau a déjà été faux [Lecture]

`analyse_gdelt.md` signale qu'une version précédente du tableau d'effet des filtres comparait deux définitions différentes des zones actives (« 54 % → 56 % »). Elle a été corrigée, mais cela montre le risque d'incohérence entre `evaluer_calibrage.py` (qui a une variable globale `ZONES` à renseigner) et `synthese.py` : un oubli du 3e argument donne une composante « zone » à 0 sans erreur.

## 5. Corpus et données

- **Échantillonnage** : 1 fichier par heure sur 4 (celui de la minute 00), donc les volumes (4 369 événements, 37 conflits) sous-estiment ce qu'on aurait avec tous les fichiers. Ils ne sont pas comparables aux chiffres de `maj.sh`.
- **Corpus mensuel** : 4 fichiers le 1er de chaque mois, un instantané, pas une moyenne. Le 1er juillet 2025 est absent (4 fichiers manquants). Le « pic de mars 2026 = guerre avec l'Iran » est une interprétation, non vérifiée par les données.
- **9 jours** pour la persistance, alors que la cible est 30 jours.
- **GDELT sous-représente** les conflits africains et birmans, peu couverts par la presse anglophone : RDC 1 événement en 9 jours, Birmanie 5, Burkina Faso 1, Centrafrique et Mozambique 0. Aucune solution n'est encore codée (ACLED/UCDP). Les 37 « conflits récurrents » ne sont donc pas la liste des conflits actifs dans le monde.
- **Sources anglophones et occidentales dominantes** : un biais éditorial (ce qui est couvert, ce qui est qualifié de « combat ») que le score ne corrige pas.
- **Dépendance à GDELT** : service public sans garantie, format sans en-tête, 61 colonnes fixes (`lire_ligne` lève une erreur si le format change). Dans `analyse_gdelt.lire`, une ligne mal formée est comptée comme erreur et ignorée ; dans `construire_ref_pays.py` et `echantillon_calibrage.py`, elle arrête le programme (`ValueError` ou `sys.exit`) : comportement incohérent.

## 6. Synthèse en foyers ([synthese.py](../python/synthese.py))

- **Un foyer = une région, pas un sujet** : Téhéran fusionne la guerre Iran–Israël et les élections israéliennes. Les foyers « pays » (`IS`, `IR`, `RS`) doublonnent les foyers régionaux.
- **Nom du foyer = lieu le plus fréquent**, qui peut être une capitale où l'on parle de la guerre sans qu'elle s'y déroule (Moscou, Riyad, Pékin, Séoul figurent parmi les « conflits récurrents »).
- **Faux positifs avoués** : Toronto, Pékin, Séoul.
- **Seuils (3 jours, 5 articles, zone active ≥ 30 %)** posés sans mesure de sensibilité. Un petit changement peut faire basculer des dizaines de foyers.
- **Titres tirés de l'adresse** : beaucoup d'URL n'ont pas de titre (identifiant seul). Le texte ainsi extrait est parfois tronqué ou en langue étrangère. `titre_url` choisit le segment qui a le plus de tirets : heuristique non testée.
- **Résumé LLM** :
  - Ollama n'est pas installé : le chemin `--llm` n'a **jamais été exécuté**.
  - Au premier échec, tous les résumés suivants sont ignorés (`llm_ok`), même si l'échec est ponctuel.
  - La réponse « Pas de conflit armé identifié » est enregistrée telle quelle, sans être utilisée pour retirer le foyer.
  - `llama3.2` (~3 Md de paramètres) est un modèle faible en français, et l'ordre des titres n'est pas contrôlé.
  - Pas de limite de temps globale : 37 appels × 120 s au maximum.
- **Couplage** : `synthese.py` importe `lire` depuis `analyse_gdelt.py` (script à script) alors que `lire` appartient à une bibliothèque : deux scripts ne devraient pas dépendre l'un de l'autre.
- **Dates** : `premier_jour`/`dernier_jour` sont des dates de détection, pas de survenue.

## 7. Prototype de carte

- **Portabilité** : [lancer.sh](../lancer.sh) utilise `open` (macOS uniquement). Sous Linux, le serveur démarre mais la carte ne s'ouvre pas. Sous Windows, il faut Git Bash ou WSL. Le README annonce « macOS ou Linux ».
- **Sécurité (carte.html)** : le lieu, la date et l'URL de la source sont insérés dans `bindPopup` **sans échappement HTML**. Ces valeurs viennent de GDELT, donc d'un tiers : une adresse `javascript:…` ou un lieu contenant du HTML serait exécuté. Risque faible en local, mais à corriger avant toute mise en ligne.
- **CSV fragile** : `maj.sh` sépare par des virgules, remplace seulement celles du lieu ; une adresse contenant une virgule casse les colonnes (la carte recolle le reste avec `reste.join(',')`, mais `awk -F,` a déjà décalé).
- **Dédoublonnage** : seulement sur des lignes **identiques** (`!vu[$0]++`). Le même article indexé dans deux fichiers différents avec un lieu légèrement différent est affiché deux fois.
- **Filtre `JOURS=2`** : compare la date des faits au jour courant. Cela écarte les articles historiques mais aussi un conflit en cours dont la presse parle de faits de la veille+1 ; le cahier des charges demande de redéfinir cette règle (cas de l'Ukraine).
- **Aucun verrou** : lancer `lancer.sh` deux fois fait écrire deux `maj.sh` dans le même dossier `donnees/` et le même `tmp.zip`.
- **Réessais** : à chaque cycle de 15 minutes, `maj.sh` retente tous les fichiers manquants (jusqu'à 96) : un fichier GDELT réellement absent est redemandé indéfiniment.
- **Dépendances externes** : Leaflet depuis unpkg et tuiles Esri, sans repli hors ligne. Les conditions d'usage des tuiles Esri sont à vérifier pour un rendu public.
- **`creer_carte.sh`** régénère `carte.html` et `maj.sh` : toute modification manuelle de ces fichiers peut être écrasée en le relançant.
- Le prototype n'applique **aucune** règle de `regles.py` : il reste un point par article, sans filtre faits divers ni relocalisation.

## 8. Méthode, reproductibilité et documentation

- **Tests automatisés : 76 depuis le 06/11/2026** (voir [TESTS.md](TESTS.md)), mais seulement avec `unittest`, sans intégration continue, et les scripts bash ne sont lus que par `bash -n`. Avant la branche : aucun test, les contrôles étaient des exécutions manuelles et des tableaux dans la documentation.
- **`data/` n'est pas versionné** : les chiffres (4 369 événements, 558 foyers, 37 conflits, 56 %/79 %) ne sont rejouables qu'en retéléchargeant, et les fichiers actuels de GDELT ne seront plus ceux du 25/10 au 03/11 pour le calibrage (`data/calibrage/brut` est à retélécharger). Aucune version de données figée (hachage, liste de fichiers) n'est conservée.
- **Pas de `requirements.txt` ni d'environnement** : le code n'utilise que la bibliothèque standard, mais la version de Python n'est pas fixée.
- **Documentation volumineuse et redondante** : ~1 900 lignes dans `docs/`. Les mêmes chiffres apparaissent dans `README.md`, `SKILL.md`, `analyse_gdelt.md` et `synthese_conflits.md`. Une modification d'un chiffre demande de le corriger à quatre endroits ; des incohérences se sont déjà glissées (tableau corrigé, voir 4.4).
- **`docs/solutions-filtrage-donnees.md`** décrit des filtres `awk` qui n'existent plus dans leur forme d'origine : source de confusion.
- **Seuils et listes de mots dispersés** : `regles.py` regroupe bien les poids, mais les listes de mots existent aussi dans `analyse_gdelt.py` (étiquette faible) avec des écarts.
- **Dates** : la documentation parle d'actions « du 4 novembre », alors que les commits sont du 03 et du 05/11 : la chronologie est à vérifier.
- **Pas de journal des décisions** : les raisons de chaque règle sont dans `analyse_gdelt.md`, mais éparpillées.

## 10. Fragilités introduites ou révélées par les corrections (branche `modification-safa`)

Ajout du 5 novembre 2026, après [CORRECTION_PAYS.md](CORRECTION_PAYS.md) et [RELOCALISATION.md](RELOCALISATION.md).

### 10.1 La relocalisation dépend encore de l'adresse de l'article [Vérifié]

A1 refuse tout déplacement si l'adresse ne contient pas de mot du pays. Une adresse sans titre lisible (`/opinion/88795`, `/story/9381824/`) échoue même pour un vrai conflit. Sur l'échantillon de 100, le seul pertinent perdu (n°25) l'est pour cette raison : **rappel 79 % → 74 %, précision 58 % → 56 %** au seuil 50. Le coût est mesuré sur un seul événement, donc dans le bruit.

### 10.2 Lexiques écrits à la main [Lecture]

- `ref/mots_pays.csv` couvre 46 pays. Un pays absent retombe sur l'ancienne règle (nom du pays et nom de l'acteur).
- Les mots dérivés du nom du pays restent des débuts de mots : « mexico » trouve « new-mexico », « india » trouve « indiana », « turkey » trouve la dinde. Les homonymes ont été évités seulement dans le fichier, pas dans la règle générale.
- `MOTS_CONFLIT_URL` est une liste manuelle ; `strike` désigne aussi une grève, `attack` une crise cardiaque.
- J'ai rédigé le lexique après avoir lu les 56 adresses perdues par A1 + A2 : risque d'ajustement à ces exemples.

### 10.3 La seconde chance repose sur peu d'évidence [Vérifié]

22 événements, 13 articles, concentrés sur un seul conflit (Iran–États-Unis) ; 5 articles sur 13 sont de la diplomatie dont la pertinence n'est pas tranchée. Activée par défaut sur cette base (`RELOC_SECONDE_CHANCE`). Aucune mesure sur une autre semaine ni sur un autre conflit.

### 10.4 Le lieu alternatif peut être faux, même quand la décision est bonne [Vérifié]

Quand le lieu vient du lieu de l'acteur dans l'article (`lieu_methode = acteur_geo`, 200 cas sur 439), il peut être sans lien avec le conflit : évacués d'Oleshky envoyés en Norvège, cessez-le-feu Russie–Ukraine envoyé à Kherson, guerre en Haïti envoyée au Salvador. Les trois restent sous le seuil, mais la fiabilité du lieu n'est pas mesurée.

### 10.5 A2 élargi : un choix non départagé [Lecture]

La version « deux pays comptent comme conflit » conserve des frappes russes sur l'Ukraine que la version stricte perdait, mais l'échantillon de 100 donne le même résultat pour les deux. Le choix repose sur la lecture de quelques adresses par une seule personne.

### 10.6 Table des pays : dépendances nouvelles [Lecture]

- La liste blanche repose sur l'**ordre** du fichier officiel (non-pays d'abord, puis pays à partir de `AFG`). Un changement de structure de `CAMEO.country.txt` casserait la règle (un test le détecterait).
- Les fichiers officiels de GDELT contiennent eux-mêmes des erreurs (Soudan du Sud absent, `GV` nommé « Equatorial Guinea », « Columbia ») : 18 corrections manuelles à maintenir. Une reconstruction sur d'autres données peut produire de nouvelles alertes (`ref/pays_a_verifier.csv`).
- Le seuil de ressemblance des noms (0,9) est choisi à la main.
- Les centres de pays ne sont pas vérifiés un par un.

### 10.7 Mesures et chronologie [Vérifié]

- Les chiffres de la branche viennent de la fenêtre du 27/10 au 05/11/2026, retéléchargée ; ceux des documents de la branche principale viennent du 25/10 au 03/11. Ils ne se comparent pas directement.
- `evaluer_calibrage.py` a été rejoué sur les fichiers retéléchargés, pas sur `data/calibrage/brut` (absent) : les 100 événements ont tous été retrouvés, mais la composante « zone » vient d'une autre fenêtre.
- Les modifications sont **uniquement sur la branche** `modification-safa` : la branche `main` garde l'ancienne table et l'ancienne relocalisation. Les commits sont signés « Safaa » avec l'adresse de l'utilisateur, sans changer la configuration git.
- Aucune décision de relocalisation n'a encore été annotée : le score de confiance géographique n'existe pas.

### 10.8 Filtre « criminalité locale » corrigé : ce que la correction coûte et ce qu'elle laisse [Vérifié]

Voir [FILTRE_CRIME.md](FILTRE_CRIME.md).

- **Le filtre cachait des faiblesses du score.** L'ancien filtre écartait par accident des articles sans rapport (`injury` contenait `jury`, `Sussex` et `Sensex` contenaient `sex-`, `industrial` contenait `trial`). Ils reviennent : sur 19 articles regagnés, 5 sont de vrais conflits et 14 sont du bruit. C'est au score de les écarter. Dans l'échantillon, le n°78 (soirée électorale d'un cabinet nommé Sussex) revient à 56,2 et est affiché : **précision 56 % → 54 %** au seuil 50, rappel inchangé.
- **Le rappel n'est pas mesurable.** L'ancien filtre ne retirait aucun pertinent de l'échantillon : on ne peut pas chiffrer les conflits qu'il faisait perdre.
- **Liste de pays écrite à la main** (`ZONES_VIOLENCE_ARMEE_CRIMINELLE`, 18 codes) : le Nigeria mêle banditisme armé et criminalité de droit commun. La condition « acteur armé ou code de conflit » (2b) dépend du codage automatique de GDELT.
- **Le point 2.2 reste ouvert** : `couple-charged-with-theft` et `man-arrested-after-crisis-talks` passent le filtre.
- **Chiffres de [RELOCALISATION.md](RELOCALISATION.md) légèrement dépassés** : établis avec l'ancien filtre (30 événements de plus passent maintenant).

### 10.9 Fenêtre fixe des zones : ce qu'elle corrige et ce qu'elle laisse [Vérifié]

Voir [FENETRE_ZONE.md](FENETRE_ZONE.md).

- **Un lot court sous-estime maintenant la persistance** au lieu de la surestimer : sans historique, la part d'une zone sur un lot de 15 minutes vaut au plus 1/9 (0,11), sous le seuil de 0,3. La composante « zone » est alors presque nulle et le malus d'ancienneté s'applique aux événements anciens de zones pourtant actives.
- **Pas de stockage de l'historique** : le paramètre `historique` existe et est testé, mais aucun fichier ne le conserve entre deux lots. C'est la condition pour que le correctif serve en production.
- **Le score d'un même événement ne devient pas stable** (lot de 1 jour contre corpus complet : écart moyen 1,41 point, 14 événements sur 458 changent de côté du seuil, contre 4 avant). Seul l'artefact « tout est actif » est supprimé.
- **Un événement de l'échantillon est perdu** : rappel 74 % → 68 %, précision 54 % → 52 % (sur 19 pertinents, mesure fragile). Sa zone n'avait de combat que le premier jour du corpus de 10 jours, désormais hors de la fenêtre de 9.
- **Seuil de 0,3 et seuil d'affichage de 50 non recalibrés** avec le nouveau calcul.

### 10.10 Validation : ce que la correction ne fait pas [Vérifié]

Voir [VALIDATION.md](VALIDATION.md).

- **Les mesures indépendantes sont annotées par Claude seul** : les 2 x 150 événements des échantillons de validation (dont un d'une autre semaine, 13-19/10) (titres seuls, colonne `annotateur2`) ; la colonne humaine `annotateur1` est vide. Les chiffres des corrections de la branche (relocalisation, filtre crime, fenêtre des zones) n'ont pas d'intervalle et leurs écarts (2 à 6 points) sont **inférieurs à l'incertitude** du premier échantillon (±17 à 20 points au seuil 50).
- **Un troisième échantillon d'une autre semaine** (13-19/10) confirme le deuxième (précision 22 % contre 20 % au seuil 50), ce qui écarte l'effet de la relecture des adresses du corpus de 27/10-05/11.
- **Critères non validés** : la règle « les analyses et commentaires sont `n` » renverserait les étiquettes n°14, 36 et 37 du premier échantillon ; il faut décider si l'on réétiquette.
- **Pas de kappa** : l'utilisateur n'annote pas. Mesure faite avec les seules étiquettes de Claude (titres seuls, critères stricts) : au seuil 50, précision 20 % [9-33], rappel 55 % [27-92], sur 13 pertinents. Écart avec le premier échantillon (52 %) en grande partie dû aux critères (les analyses sont `n`) : voir [VALIDATION.md](VALIDATION.md).

## 9. Ordre de correction conseillé

1. ~~Corriger `ref/pays.csv` (§1.1)~~ **fait sur la branche** ; relocalisation (§1.2) : déplacements corrigés, centres et limite de 500 lieux restent à faire. Autres étapes ci-dessous : non faites.
1. (historique) Corriger `ref/pays.csv` (§1.1) : exclure les codes non-pays, retester la relocalisation. Petit chantier, effet direct sur les cartes.
2. ~~Rendre les expressions de `regles.py` robustes (§2.1)~~ **fait pour 2.1** ; reste le §2.2 (mots de conflit en fragments)
2. (historique) Rendre les expressions de `regles.py` robustes (§2.1, §2.2) : limites de mots, retrait de `gang`/`kidnap`/`cartel` quand le lieu est dans une zone de conflit, test sur une liste d'URL.
3. Fixer ce que veut dire une « zone active » dans le pipeline (§3.1) : **fait en partie** (fenêtre fixe de 9 jours) ; reste l'historique de 30 jours persisté sur disque et le recalibrage du seuil.
4. Renommer les statuts ou les calculer comme prévu (§3.3) avant d'écrire l'interface.
5. ~~Classer un deuxième échantillon **à une autre date**, **sans** modifier les règles avant de mesurer (§4.1)~~ **fait** (06/11/2026) : deux échantillons de 150 événements (27/10-05/11 et 13-19/10), règles gelées, annotés par Claude seul (titres seuls) : précision 20 % et 22 %, rappel 55 % et 66 % au seuil 50. Reste : annotation humaine et second lecteur (voir [VALIDATION.md](VALIDATION.md)).
6. ~~Écrire quelques tests (`regles.py` sur une dizaine d'URL et d'événements, `bash -n` sur les scripts)~~ **fait** : 76 tests (voir [TESTS.md](TESTS.md)). Reste : exécuter les scripts bash, intégration continue.
7. Échapper le HTML du prototype ou passer directement à Streamlit (§7).
