"""Mesure l'effet des conditions de relocalisation (A1, A2) sur les évènements et sur le calibrage manuel.

Utilisation : python3 python/mesure_relocalisation.py DOSSIER_ZIP ANNOTATIONS.csv

Cinq variantes sont comparées, avec les mêmes données :
  ancienne        : on déplace tout évènement situé aux États-Unis avec un acteur étranger ;
  A2 strict seul  : acteur armé ou code de conflit exigé ;
  A1 seul         : l'adresse doit parler du pays de l'acteur ;
  A1 + A2 strict  : les deux conditions ;
  A1 + A2 élargi  : idem, mais deux pays différents (RUSSIA contre UKRAINE) comptent comme conflit.
Le réglage par défaut de regles.py est la dernière variante.
La composante « zone » est recalculée pour chaque variante.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
import evaluer_calibrage as EC           # noqa: E402
from analyse_gdelt import lire           # noqa: E402

VARIANTES = [("ancienne", False, False, False, False), ("A2 strict seul", True, False, False, False),
             ("A1 seul", False, True, False, False), ("A1 + A2 strict", True, True, False, False),
             ("A1 + A2 élargi", True, True, True, False), ("A1 + A2 élargi + 2e chance", True, True, True, True)]


def reglages(a2, a1, elargi, chance):
    R.RELOC_EXIGE_CONFLIT, R.RELOC_EXIGE_PAYS_DANS_URL, R.RELOC_CONFLIT_ELARGI_PAYS = a2, a1, elargi
    R.RELOC_SECONDE_CHANCE = chance


def sur_evenements(cand):
    """Motifs de décision et nombre d'évènements affichés (score >= seuil) pour la variante en cours."""
    propres = [x for x in (R.nettoyer(e) for _, e in cand) if x]
    jours = {e["DATEADDED"][:8] for e in propres}
    zones = defaultdict(set)
    for e in propres:
        if R.compte_pour_zone(e):
            zones[R.cle_zone(e)].add(e["DATEADDED"][:8])
    part = {k: len(v) / max(len(jours), 1) for k, v in zones.items()}
    motifs = Counter(e.get("lieu_motif", "aucun") for e in propres)
    affiches = sum(1 for e in propres if R.score(e, part.get(R.cle_zone(e), 0))[0] >= R.SEUIL_CORROBORE)
    return len(propres), motifs, affiches


def sur_echantillon(annot, evts, dossier):
    """Précision et rappel (seuil 40, 50, 60) et score de chaque annotation pour la variante en cours."""
    EC.ZONES.clear()
    EC.ZONES.update(EC.parts_zone(dossier))
    sortie = {}
    for col in ("Opinion", "opinion_revisee"):
        paires, pos, lignes = EC.evaluer(annot, evts, col)
        sortie[col] = (pos, {int(l[0]): l[1:] for l in lignes})
    scores = {}
    for a in annot:
        e = evts.get(a["event_id"])
        n = R.nettoyer(e) if e else None
        scores[a["num"]] = (R.score(n, EC.ZONES.get(R.cle_zone(n), 0))[0] if n else -1,
                            (n or {}).get("lieu_motif", "aucun"))
    return sortie, scores


if __name__ == "__main__":
    dossier, annotations = sys.argv[1], sys.argv[2]
    _, _, cand = lire(dossier)
    annot = EC.lire_annotations(annotations)
    evts = EC.retrouver({a["event_id"] for a in annot}, dossier)

    resultats = {}
    for nom, a2, a1, el, ch in VARIANTES:
        reglages(a2, a1, el, ch)
        resultats[nom] = (sur_evenements(cand), sur_echantillon(annot, evts, dossier))

    print("## Évènements (après filtres)\n")
    print("| Variante | Évènements | Déplacés (dont 2e chance) | Refusés (pas de conflit) | Refusés (adresse sans pays) | Affichés (score >= 50) |")
    print("|---|---|---|---|---|---|")
    for nom, ((n, m, aff), _) in resultats.items():
        print(f"| {nom} | {n} | {m['deplace'] + m['deplace_seconde_chance']} ({m['deplace_seconde_chance']}) | {m['refus_pas_de_conflit']} | {m['refus_url_sans_pays']} | {aff} |")
    # Avec la variante « ancienne » les refus sont comptés comme déplacés
    for col in ("Opinion", "opinion_revisee"):
        print(f"\n## Calibrage manuel ({col}, {resultats['ancienne'][1][0][col][0]} pertinents)\n")
        print("| Variante | Seuil | Gardés | Pertinents | Précision | Rappel |")
        print("|---|---|---|---|---|---|")
        for nom, (_, (sortie, _)) in resultats.items():
            for seuil in (40, 50, 60):
                g, vp, pr, ra = sortie[col][1][seuil]
                print(f"| {nom} | {seuil} | {g} | {vp} | {pr} | {ra} |")
    print("\n## Annotations dont le score ou la décision change (ancienne -> A1 + A2 élargi + 2e chance)\n")
    print("| N° | Opinion révisée | Score ancien | Score nouveau | Décision nouvelle |")
    print("|---|---|---|---|---|")
    lab = {a["num"]: a.get("opinion_revisee") or a.get("Opinion") for a in annot}
    anc, nou = resultats["ancienne"][1][1], resultats["A1 + A2 élargi + 2e chance"][1][1]
    for num in anc:
        if anc[num][0] != nou[num][0] or anc[num][1] != nou[num][1]:
            print(f"| {num} | {lab[num]} | {anc[num][0]} | {nou[num][0]} | {nou[num][1]} |")
