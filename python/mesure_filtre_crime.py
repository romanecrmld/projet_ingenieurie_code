"""Mesure l'effet des corrections du filtre « criminalité locale » (point 2.1 de reprise/qualite/FRAGILITES.md).

Utilisation : python3 python/mesure_filtre_crime.py DOSSIER_ZIP ANNOTATIONS.csv [--liste]

Trois variantes, mêmes données :
  ancien     : fragments de mots, partout ;
  piste 1    : mots entiers (avec leurs terminaisons) ;
  piste 1+2  : + les mots ambigus (gang, cartel, kidnap, drug…) ne retirent rien dans les pays de violence armée ;
  piste 1+2b : idem, mais seulement si l'évènement a aussi un acteur armé ou un code de conflit.
Avec --liste, imprime les adresses que la variante « piste 1+2b » (réglage retenu) garde alors que l'ancien filtre les retirait
(et l'inverse), pour les relire à la main.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
import evaluer_calibrage as EC           # noqa: E402
from analyse_gdelt import etiquette      # noqa: E402
from lecture import lire                 # noqa: E402

VARIANTES = [("ancien", False, False, False), ("piste 1", True, False, False), ("piste 1+2", True, True, False),
             ("piste 1+2b", True, True, True)]


def regler(entiers, zones, conflit):
    R.CRIME_MOTS_ENTIERS, R.CRIME_ZONES_ARMEES, R.CRIME_AMBIGUS_EXIGE_CONFLIT = entiers, zones, conflit


def sur_evenements(cand):
    """Évènements écartés par le filtre crime, et nombre d'évènements affichés (score >= seuil)."""
    ecartes = {}
    garde = []
    for _, e in cand:
        if not R.passe_filtre_strict(e) or R.est_blog(e):
            continue
        motif, mot = R.motif_crime_local(e)
        if motif:
            ecartes[e["GlobalEventID"]] = (e, motif, mot)
        else:
            garde.append(e)
    propres = [R.relocaliser(e) for e in garde]
    jours = {e["DATEADDED"][:8] for e in propres}
    zones = defaultdict(set)
    for e in propres:
        if R.compte_pour_zone(e):
            zones[R.cle_zone(e)].add(e["DATEADDED"][:8])
    part = R.parts_zone(zones, jours)
    affiches = sum(1 for e in propres if R.score(e, part.get(R.cle_zone(e), 0))[0] >= R.SEUIL_CORROBORE)
    return ecartes, len(propres), affiches


def sur_echantillon(annot, evts, dossier):
    EC.ZONES.clear()
    EC.ZONES.update(EC.parts_zone(dossier))
    sortie, retires = {}, {}
    for col in ("Opinion", "opinion_revisee"):
        paires, pos, lignes = EC.evaluer(annot, evts, col)
        sortie[col] = (pos, {int(l[0]): l[1:] for l in lignes})
    for a in annot:
        e = evts.get(a["event_id"])
        if e and R.passe_filtre_strict(e) and not R.est_blog(e) and R.est_crime_local(e):
            retires[a["num"]] = a.get("opinion_revisee") or a.get("Opinion")
    return sortie, retires


if __name__ == "__main__":
    dossier, annotations = sys.argv[1], sys.argv[2]
    _, _, cand = lire(dossier)
    annot = EC.lire_annotations(annotations)
    evts = EC.retrouver({a["event_id"] for a in annot}, dossier)
    res = {}
    for nom, ent, zon, con in VARIANTES:
        regler(ent, zon, con)
        res[nom] = (sur_evenements(cand), sur_echantillon(annot, evts, dossier))

    print("## Évènements\n")
    print("| Variante | Écartés (crime) | dont mots sûrs | dont mots ambigus | Conservés | Affichés (score >= 50) |")
    print("|---|---|---|---|---|---|")
    for nom, ((ec, n, aff), _) in res.items():
        c = Counter(m for _, m, _ in ec.values())
        print(f"| {nom} | {len(ec)} | {c['crime'] + c['crime_ancien']} | {c['crime_ambigu']} | {n} | {aff} |")
    print("\n## Calibrage manuel (classement révisé, seuil 50)\n")
    print("| Variante | Retirés de l'échantillon | dont pertinents | Gardés | Précision | Rappel |")
    print("|---|---|---|---|---|---|")
    for nom, (_, (sortie, retires)) in res.items():
        g, vp, pr, ra = sortie["opinion_revisee"][1][50]
        print(f"| {nom} | {len(retires)} | {sum(1 for v in retires.values() if v.startswith('y'))} | {g} | {pr} | {ra} |")

    if "--liste" in sys.argv:
        ancien, nouveau = res["ancien"][0][0], res["piste 1+2b"][0][0]
        gardes_en_plus = {k: v for k, v in ancien.items() if k not in nouveau}
        retires_en_plus = {k: v for k, v in nouveau.items() if k not in ancien}
        print(f"\n## Gardés maintenant, retirés avant : {len(gardes_en_plus)} évènements\n")
        vus = set()
        for k, (e, motif, mot) in gardes_en_plus.items():
            if e["SOURCEURL"] in vus:
                continue
            vus.add(e["SOURCEURL"])
            print(f"- [{motif}:{mot}] {etiquette(e['SOURCEURL'])} {e['ActionGeo_CountryCode']}/{e['Actor1CountryCode']}/{e['Actor2CountryCode']} {e['SOURCEURL'][8:120]}")
        print(f"\n## Retirés maintenant, gardés avant : {len(retires_en_plus)} évènements\n")
        for k, (e, motif, mot) in list(retires_en_plus.items())[:40]:
            print(f"- [{motif}:{mot}] {e['SOURCEURL'][8:120]}")
