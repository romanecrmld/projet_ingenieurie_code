"""Exporte les évènements écartés par le nettoyage, avec le motif et le mot responsable (piste 3 du point 2.1).

Utilisation : python3 python/export_filtre.py DOSSIER_ZIP SORTIE.csv [N] [--motif crime|crime_ambigu|blog|code_non_conflit]

Une ligne par évènement écarté : motif, mot déclencheur, adresse, pays, acteurs, code. La colonne `filtre_correct`
est vide : y = l'évènement devait bien être écarté, n = c'était un vrai conflit retiré à tort. Avec N, tirage
au hasard (graine 42). Sert à relire le filtre et à mesurer ses faux positifs.
"""
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
from lecture import lire                 # noqa: E402

CHAMPS = ["event_id", "motif", "mot", "url", "pays_action", "acteur1_pays", "acteur2_pays", "code_cameo", "filtre_correct"]


def ecartes(dossier, motif=None):
    _, _, cand = lire(dossier)
    lignes, vus = [], set()
    for _, e in cand:
        m, mot = R.motif_ecartement(e)
        if m == "garde" or (motif and m != motif) or e["SOURCEURL"] in vus:
            continue
        vus.add(e["SOURCEURL"])
        lignes.append({"event_id": e["GlobalEventID"], "motif": m, "mot": mot, "url": e["SOURCEURL"],
                       "pays_action": e["ActionGeo_CountryCode"], "acteur1_pays": e["Actor1CountryCode"],
                       "acteur2_pays": e["Actor2CountryCode"], "code_cameo": e["EventCode"], "filtre_correct": ""})
    return lignes


if __name__ == "__main__":
    motif = sys.argv[sys.argv.index("--motif") + 1] if "--motif" in sys.argv else None
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] != "--motif"]
    lignes = ecartes(args[0], motif)
    if len(args) > 2:
        random.Random(42).shuffle(lignes)
        lignes = lignes[:int(args[2])]
    Path(args[1]).parent.mkdir(parents=True, exist_ok=True)
    with open(args[1], "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS)
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} évènements écartés -> {args[1]}")
