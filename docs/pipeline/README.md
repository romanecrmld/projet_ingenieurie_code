# Le traitement des données

Comment les évènements GDELT sont filtrés, relocalisés, notés et regroupés. Un document par étape. Vue d'ensemble de toute la documentation : [docs/README.md](../README.md).

| Document | Contenu | À lire quand |
|---|---|---|
| [CORRECTION_PAYS.md](CORRECTION_PAYS.md) | Table des pays (codes d'acteurs vers pays), centres de référence | On touche à `ref/pays.csv` |
| [RELOCALISATION.md](RELOCALISATION.md) | Déplacement des évènements placés à tort aux États-Unis : conditions, lexique, seconde chance | On touche à la relocalisation |
| [FILTRE_CRIME.md](FILTRE_CRIME.md) | Filtre « criminalité locale » et mots de conflit | On touche aux filtres |
| [FENETRE_ZONE.md](FENETRE_ZONE.md) | Persistance des zones, historique sur 30 jours | On touche à la composante « zone » du score |
| [SCORE.md](SCORE.md) | Recalibrage du score et du seuil d'affichage | On touche aux poids ou au seuil |
| [STATUTS.md](STATUTS.md) | Statuts de validation (non vérifié, corroboré, confirmé), ACLED et UCDP | On touche à « corroboré » ou « confirmé » |
| [FOYERS.md](FOYERS.md) | Regroupement des évènements en foyers de conflit | On touche à `synthese.py` |
