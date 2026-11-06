"""Où partent les évènements relocalisés ? Vérifie que la table des pays ne les envoie pas au mauvais endroit.

Utilisation : python3 python/diagnostic_relocalisation.py DOSSIER_ZIP [PAYS.csv] [N]

Affiche le nombre d'évènements relocalisés, les N pays de destination les plus fréquents
(20 par défaut) et les codes d'acteur à l'origine. Si un pays arrive en tête sans raison
(Russie, Israël, Afrique du Sud…), la table est à revoir.
PAYS.csv (facultatif) permet de comparer avec une autre version de la table, ex. celle d'un ancien commit.
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
from lecture import lire                 # noqa: E402


def diagnostic(dossier, n=20):
    _, _, cand = lire(dossier)
    destinations, origines, total, reloc = Counter(), Counter(), 0, 0
    for _, e in cand:
        if not R.passe_filtre_strict(e) or not R.passe_filtres_source(e):
            continue
        total += 1
        lieu = R.localiser(e)
        if lieu["corrige"]:
            reloc += 1
            destinations[(lieu["pays"], lieu["nom"])] += 1
            etr = [e[f"Actor{a}CountryCode"] for a in ("1", "2") if e[f"Actor{a}CountryCode"] not in ("", "USA")]
            origines[etr[0] if etr else "?"] += 1
    return total, reloc, destinations.most_common(n), origines.most_common(n)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2].endswith(".csv"):
        R.FICHIER_PAYS = Path(sys.argv[2])
        R._PAYS = None
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    total, reloc, dest, orig = diagnostic(sys.argv[1], n)
    print(f"{total} évènements après filtres, {reloc} relocalisés ({100 * reloc / max(total, 1):.1f} %)")
    print("\nDestinations :")
    for (pays, nom), k in dest:
        print(f"  {k:5d}  {pays}  {nom}")
    print("\nCode d'acteur à l'origine :")
    for c, k in orig:
        print(f"  {k:5d}  {c}")
