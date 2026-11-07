"""Évalue le score sur l'échantillon de validation annoté à l'aveugle (points 4.1 et 4.2 de reprise/qualite/FRAGILITES.md).

Utilisation :
  python3 python/evaluer_validation.py ANNOTES.csv CLES.csv DOSSIER_ZIP [--colonne=annotateur1]

- Précision et rappel PONDÉRÉS par le poids de strate (retrouve les vraies proportions malgré le suréchantillonnage),
  avec un intervalle à 95 % obtenu en rééchantillonnant les articles à l'intérieur de chaque strate.
- Accord entre annotateurs (annotateur1 / annotateur2) : accord brut et kappa de Cohen, si les deux colonnes sont remplies.
- Les étiquettes autres que y/n (par exemple « ? ») sont exclues et comptées.
- Les scores sont RECALCULÉS avec les règles actuelles de regles.py : si elles ont changé depuis le tirage
  (empreinte notée dans le fichier de clés), l'échantillon n'est plus indépendant des règles. Le script le signale.
"""
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
import evaluer_calibrage as EC           # noqa: E402
from echantillon_validation import empreinte_regles   # noqa: E402
from statistiques import bootstrap, kappa, mesures_ponderees   # noqa: E402

SEUILS = (30, 40, 50, 55, 60, 70)


def lire_csv(chemin):
    with open(chemin, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    annotes, cles, dossier = lire_csv(args[0]), {c["event_id"]: c for c in lire_csv(args[1])}, args[2]
    colonne = next((a.split("=")[1] for a in sys.argv[1:] if a.startswith("--colonne=")), "annotateur1")

    empreintes = {c["empreinte_regles"] for c in cles.values()}
    if empreinte_regles() not in empreintes:
        print(f"ATTENTION : règles tirées avec l'empreinte {', '.join(sorted(empreintes))}, empreinte actuelle "
              f"{empreinte_regles()} : regles.py a changé depuis le tirage, l'échantillon n'est plus indépendant des règles.\n")

    evts = EC.retrouver({a["event_id"] for a in annotes}, dossier)
    EC.ZONES.clear()
    EC.ZONES.update(EC.parts_zone(dossier))

    exclus = Counter()
    lignes = []
    for a in annotes:
        lab = EC.label(a.get(colonne))
        if lab is None:
            exclus[(a.get(colonne) or "vide").strip() or "vide"] += 1
            continue
        e, c = evts.get(a["event_id"]), cles[a["event_id"]]
        n = R.nettoyer(e) if e else None
        s = R.score(n, EC.ZONES.get(R.cle_zone(n), 0))[0] if n else -1
        lignes.append((s, 1 if lab else 0, float(c["poids"]), c["strate"], a["url"]))
    print(f"{len(lignes)} évènements annotés ({colonne}), exclus : {dict(exclus) or 'aucun'}")
    pertinents = Counter(l[3] for l in lignes if l[1])
    print("Pertinents par strate :", dict(pertinents), "\n")

    print("| Seuil | Précision pondérée [IC 95 %] | Rappel pondéré [IC 95 %] |\n|---|---|---|")
    for seuil in SEUILS:
        p, r = mesures_ponderees([(s, y, w) for s, y, w, _, _ in lignes], seuil)
        icp, icr = bootstrap(lignes, seuil)
        fmt = lambda v, ic: "-" if v is None else f"{100 * v:.0f} %" + (f" [{ic[0]:.0f}-{ic[1]:.0f}]" if ic else "")
        print(f"| {seuil} | {fmt(p, icp)} | {fmt(r, icr)} |")

    if "annotateur1" in annotes[0] and "annotateur2" in annotes[0]:
        k, n, accord = kappa([a["annotateur1"].strip().lower()[:1] for a in annotes],
                             [a["annotateur2"].strip().lower()[:1] for a in annotes])
        if n:
            print(f"\nAccord entre annotateurs : {n} évènements communs, accord brut {100 * accord:.0f} %, "
                  f"kappa de Cohen {'-' if k is None else f'{k:.2f}'}")
            print("Désaccords à discuter :")
            for a in annotes:
                x, y = a["annotateur1"].strip().lower()[:1], a["annotateur2"].strip().lower()[:1]
                if x in ("y", "n") and y in ("y", "n") and x != y:
                    print(f"  n°{a['num']:>4} {a['code']:>4} {a['url'][8:100]}")


if __name__ == "__main__":
    main()
