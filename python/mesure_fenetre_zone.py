"""Mesure la dépendance du score à la taille du lot analysé (point 3.1 de reprise/qualite/FRAGILITES.md).

Utilisation : python3 python/mesure_fenetre_zone.py DOSSIER_ZIP ANNOTATIONS.csv

Deux calculs de la part de jours de la zone (part_zone), mêmes données :
  ancien : dénominateur = nombre de jours du lot analysé ;
  fixe   : dénominateur = JOURS_FENETRE_ZONE (9 jours), sur les 9 derniers jours.
Le lot est simulé en ne gardant que les k derniers jours du corpus (k = 1, 3, 5, toute la fenêtre).
Pour chaque lot : régions « actives » (part >= SEUIL_ZONE_ACTIVE), évènements affichés (score >= 50), et
variation du score d'un même évènement d'un lot à l'autre.
"""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
import evaluer_calibrage as EC           # noqa: E402
from lecture import lire                 # noqa: E402


def calcul(propres):
    jours = {e["DATEADDED"][:8] for e in propres}
    zones = defaultdict(set)
    for e in propres:
        if R.compte_pour_zone(e):
            zones[R.cle_zone(e)].add(e["DATEADDED"][:8])
    part = R.parts_zone(zones, jours)
    notes = {e["GlobalEventID"]: R.score(e, part.get(R.cle_zone(e), 0))[0] for e in propres}
    actives = sum(1 for v in part.values() if v >= R.SEUIL_ZONE_ACTIVE)
    return notes, actives, len(part)


if __name__ == "__main__":
    dossier, annotations = sys.argv[1], sys.argv[2]
    _, _, cand = lire(dossier)
    propres = [x for x in (R.nettoyer(e) for _, e in cand) if x]
    tous_jours = sorted({e["DATEADDED"][:8] for e in propres})
    print(f"Jours du corpus : {len(tous_jours)} ({tous_jours[0]} à {tous_jours[-1]}), évènements : {len(propres)}\n")

    resultats = {}
    for nom, fixe in (("ancien", False), ("fixe", True)):
        R.ZONE_FENETRE_FIXE = fixe
        for k in (1, 3, 5, len(tous_jours)):
            gardes = set(tous_jours[-k:])
            lot = [e for e in propres if e["DATEADDED"][:8] in gardes]
            notes, actives, nb = calcul(lot)
            resultats[(nom, k)] = (notes, actives, nb, sum(1 for s in notes.values() if s >= R.SEUIL_CORROBORE), len(lot))

    print("| Calcul | Jours du lot | Évènements | Régions avec combats | dont « actives » | Affichés (score >= 50) |")
    print("|---|---|---|---|---|---|")
    for (nom, k), (notes, actives, nb, aff, n) in resultats.items():
        print(f"| {nom} | {k} | {n} | {nb} | {actives} | {aff} ({100 * aff / max(n, 1):.0f} %) |")

    # Variation du score d'un même évènement : lot de 1 jour contre corpus complet
    print("\nScore d'un même évènement du dernier jour, lot de 1 jour contre corpus complet :")
    kmax = len(tous_jours)
    for nom in ("ancien", "fixe"):
        a, b = resultats[(nom, 1)][0], resultats[(nom, kmax)][0]
        communs = [i for i in a if i in b]
        ecarts = [abs(a[i] - b[i]) for i in communs]
        change = sum(1 for i in communs if (a[i] >= R.SEUIL_CORROBORE) != (b[i] >= R.SEUIL_CORROBORE))
        print(f"- {nom} : écart moyen {sum(ecarts) / max(len(ecarts), 1):.2f} point, "
              f"{change} évènements sur {len(communs)} changent de côté du seuil 50")

    # Calibrage manuel avec le corpus complet
    annot = EC.lire_annotations(annotations)
    evts = EC.retrouver({a["event_id"] for a in annot}, dossier)
    print("\nCalibrage manuel (classement révisé, corpus complet) :\n")
    print("| Calcul | Seuil 50 : gardés | Précision | Rappel |")
    print("|---|---|---|---|")
    for nom, fixe in (("ancien", False), ("fixe", True)):
        R.ZONE_FENETRE_FIXE = fixe
        EC.ZONES.clear()
        EC.ZONES.update(EC.parts_zone(dossier))
        _, _, lignes = EC.evaluer(annot, evts, "opinion_revisee")
        g, vp, pr, ra = {int(l[0]): l[1:] for l in lignes}[50]
        print(f"| {nom} | {g} | {pr} | {ra} |")
