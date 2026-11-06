# Tests automatisés (étape 6 de l'ordre de correction)

Branche `modification-safa`, travail du 6 novembre 2026. Il traite l'étape 6 de [FRAGILITES.md](FRAGILITES.md), section 9 : « écrire quelques tests (`regles.py` sur une dizaine d'URL et d'événements, `bash -n` sur les scripts) », et la fragilité 10 (« aucun test automatisé »).

```bash
python3 -m unittest discover -s tests          # 76 tests, 2 échecs attendus (point 2.2), moins d'une seconde
```

Aucun test ne demande de données GDELT ni de réseau. Seule bibliothèque : `unittest` (déjà dans Python).

## 1. Ce qui existe maintenant

| Fichier | Tests | Ce qui est vérifié |
|---|---|---|
| [test_regles.py](../tests/test_regles.py) (nouveau) | 27 | Cohérence des réglages (poids = 100, seuils ordonnés) ; `categorie_acteurs` (9 cas) ; filtre strict et `est_candidat` ; **score calculé à la main** (75 pour un acteur armé, code 190, 10 articles, ville hors États-Unis) ; zone, plafond de couverture, malus d'ancienneté, date invalide, bornes 0 à 100 ; `statut` aux seuils ; `compte_pour_zone` ; `est_blog` ; `titre_url` ; `lire_ligne` (61 colonnes, format inattendu) ; `nettoyer` |
| [test_scripts.py](../tests/test_scripts.py) (nouveau) | 5 | `bash -n` sur les 4 scripts bash ; compilation des 16 scripts Python ; **parcours complet** sur un petit fichier GDELT fabriqué : `analyse_gdelt.lire` puis `synthese.foyers` donnent un foyer, deux événements, deux articles, un score au-dessus du seuil, le fait divers écarté |
| [test_filtre_crime.py](../tests/test_filtre_crime.py) | 9 | Filtre « criminalité locale » (2.1), dont 2 échecs attendus pour 2.2 |
| [test_relocalisation.py](../tests/test_relocalisation.py) | 17 | Relocalisation A1, A2, A4, seconde chance |
| [test_ref_pays.py](../tests/test_ref_pays.py) | 8 | Table des pays |
| [test_part_zone.py](../tests/test_part_zone.py) | 5 | Fenêtre fixe des zones (3.1) |
| [test_statistiques.py](../tests/test_statistiques.py) | 6 | Intervalle de Wilson, rééchantillonnage, kappa |

## 2. Les tests détectent-ils vraiment quelque chose ?

Vérification faite en cassant volontairement le code, puis en le restaurant : `MALUS_ANCIENNETE` 15 → 14, `SEUIL_CORROBORE` 50 → 30, retrait de `MIL` des acteurs armés, et une erreur de syntaxe dans `creer_carte.sh`. Résultat : **10 tests échouent** (dont ceux de la relocalisation, qui dépendent de la notion d'acteur armé), dont `test_score_calcule_a_la_main`, `test_statut_aux_seuils`, `test_syntaxe_bash` (pour `creer_carte.sh`).

Un cas échappe : le test du malus compare à `R.MALUS_ANCIENNETE` et non à 15. Changer le malus ne le fait donc pas échouer, mais `test_score_calcule_a_la_main` échoue seulement si le score de base change. **Les tests protègent contre une régression du code, pas contre un mauvais choix de seuil ou de poids** : ceux-là se jugent sur le calibrage (voir [VALIDATION.md](VALIDATION.md)).

## 3. Ce qui n'est pas testé

- **Les scripts bash ne sont pas exécutés**, seulement lus (`bash -n`) : `maj.sh`, `lancer.sh`, `scripts/telecharger_echantillon.sh` (téléchargement, suppression de vieux fichiers, boucle de 15 minutes) restent sans test de comportement.
- **Le prototype** (`carte.html`, échappement HTML, point 9 de FRAGILITES.md) n'est pas testé.
- **`analyse_gdelt.py`** : seule la lecture est vérifiée ; les rapports Markdown qu'il écrit ne le sont pas.
- **`synthese.py`** : un seul foyer fabriqué ; pas de test sur la règle « conflit récurrent » (3 jours, 5 articles, zone active), ni sur le regroupement de plusieurs foyers.
- **`evaluer_calibrage.py` et les scripts de mesure** : ils tournent à la main, sans test.
- **Pas de test sur les données réelles** : toutes les valeurs attendues viennent d'événements fabriqués. Un format GDELT qui change n'est détecté que par `lire_ligne` (colonnes comptées).
- **Les valeurs de seuils et de poids** : voir section 2.
- **Intégration continue** : rien ne lance les tests automatiquement (ni GitHub Actions, ni hook git). C'est à lancer à la main avant un commit.
- **`titre_url`** : l'heuristique du segment au plus de tirets n'a que 3 cas fabriqués.

## 4. Remarques

- Le parcours complet teste `synthese.foyers` avec l'ordre de grandeur réel (hors Ollama : le résumé du modèle n'est pas appelé par `foyers`).
- Les tests de `test_scripts.py` dépendent de `bash` : ils sont ignorés (`skip`) s'il est absent, par exemple sur un Windows sans Git Bash.
- Les nombres de 4 chiffres sont retirés de `titre_url` (années, identifiants) ; un test le documente (« article-2026-strike » devient « article strike »).
