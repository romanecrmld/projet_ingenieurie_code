"""Exporte chaque décision de relocalisation avec ses indices, pour l'évaluer à la main (option A4).

Utilisation : python3 python/export_decisions_lieu.py DOSSIER_ZIP SORTIE.csv [N]

Une ligne par évènement qui a un lieu alternatif (situé aux États-Unis avec un acteur étranger) :
le lieu de GDELT, le lieu proposé, la décision, les indices qui l'ont produite et le score.
La colonne `lieu_correct` est vide : y = le lieu à afficher est le bon, n = il est faux (l'évènement
n'a pas lieu là), ? = on ne sait pas. Avec N, on tire N lignes au hasard (graine 42) pour l'annotation.

Une fois ces lignes annotées, on peut estimer la fiabilité de chaque indice (lieu_methode, lieu_cat_acteurs,
lieu_pays_url, lieu_mot_conflit_url…) et en tirer un score de confiance géographique, au lieu de fixer des poids à la main.
"""
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
from analyse_gdelt import lire           # noqa: E402

CHAMPS = ["event_id", "url", "lieu_motif", "lieu_methode", "lieu_cat_acteurs", "lieu_code_conflit", "lieu_pays_url",
          "lieu_mot_conflit_url", "acteur1_pays", "acteur2_pays", "code_cameo", "lieu_gdelt_nom", "lieu_gdelt_pays",
          "lieu_acteur_nom", "lieu_acteur_pays", "lieu_acteur_lat", "lieu_acteur_lon", "score", "lieu_correct"]


def decisions(dossier):
    _, _, cand = lire(dossier)
    propres = [x for x in (R.nettoyer(e) for _, e in cand) if x]
    jours = {e["DATEADDED"][:8] for e in propres}
    zones = defaultdict(set)
    for e in propres:
        if R.compte_pour_zone(e):
            zones[R.cle_zone(e)].add(e["DATEADDED"][:8])
    part = {k: len(v) / max(len(jours), 1) for k, v in zones.items()}
    lignes = []
    for e in propres:
        if "lieu_motif" not in e:
            continue
        lignes.append({"event_id": e["GlobalEventID"], "url": e["SOURCEURL"], "acteur1_pays": e["Actor1CountryCode"],
                       "acteur2_pays": e["Actor2CountryCode"], "code_cameo": e["EventCode"],
                       "score": R.score(e, part.get(R.cle_zone(e), 0))[0], "lieu_correct": "",
                       **{c: e[c] for c in CHAMPS if c in e}})
    return lignes


if __name__ == "__main__":
    lignes = decisions(sys.argv[1])
    if len(sys.argv) > 3:
        random.Random(42).shuffle(lignes)
        lignes = lignes[:int(sys.argv[3])]
    Path(sys.argv[2]).parent.mkdir(parents=True, exist_ok=True)
    with open(sys.argv[2], "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS, extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} décisions -> {sys.argv[2]}")
