"""Tire un deuxième échantillon de validation, à annoter À L'AVEUGLE (points 4.1 et 4.2 de docs/qualite/FRAGILITES.md).

Utilisation :
  python3 python/echantillon_validation.py DOSSIER_ZIP SORTIE.csv [N] [--exclure-jours 20261102,20261103]
                                           [--exclure-annotations calibrage/echantillon_100_annote.csv]

Ce qui change par rapport à python/echantillon_calibrage.py :
- **autre moment** : les jours du premier échantillon (02 et 03/11) sont exclus, ainsi que ses évènements ;
- **par évènement**, non un par article : la carte affiche des évènements, un gros article pèse comme il pèse à l'écran
  (le script d'évaluation rééchantillonne par article pour ne pas sous-estimer l'incertitude) ;
- **stratifié par score** : le premier échantillon n'avait que 19 pertinents. Les strates « écarté par un filtre »,
  « score < 30 », « 30 à 50 » et « >= 50 » sont tirées avec des effectifs choisis et un poids (taille de la strate
  / effectif tiré) pour retrouver les vraies proportions ;
- **à l'aveugle** : le fichier à annoter ne contient NI score NI strate NI poids. Ils sont dans SORTIE_cles.csv,
  à ne pas ouvrir avant la fin de l'annotation (sinon on ajuste l'étiquette au score) ;
- **deux colonnes d'étiquettes** (annotateur1, annotateur2) pour mesurer l'accord entre deux lecteurs.
  Critères d'étiquetage écrits : docs/qualite/CRITERES.md, à lire AVANT d'annoter.

Les règles (regles.py) doivent être GELÉES avant l'annotation : l'empreinte de regles.py est notée dans le fichier de clés et ne rien
changer aux filtres ni au score avant d'avoir mesuré (sinon l'échantillon n'est plus indépendant des règles).
"""
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
from lecture import lire                 # noqa: E402

def empreinte_regles():
    """Empreinte (10 caractères) de python/regles.py : change dès qu'une règle ou un seuil change."""
    import hashlib
    contenu = (Path(__file__).parent / "regles.py").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(contenu).hexdigest()[:10]



GRAINE = 2026                            # graine différente du premier échantillon (42)
EFFECTIFS = {"ecarte": 25, "bas": 30, "moyen": 40, "haut": 55}     # 150 au total, par défaut
BORNES = {"bas": 30, "moyen": 50}


def strate(score):
    if score < 0:
        return "ecarte"
    return "bas" if score < BORNES["bas"] else "moyen" if score < BORNES["moyen"] else "haut"


def noter(cand):
    """[(strate, score, e)] pour tous les évènements candidats (score -1 : écarté par un filtre)."""
    propres = []
    for _, e in cand:
        n = R.nettoyer(e) if R.passe_filtres_source(e) and R.passe_filtre_strict(e) else None
        propres.append((e, n))
    jours = {n["DATEADDED"][:8] for _, n in propres if n}
    zones = defaultdict(set)
    for _, n in propres:
        if n and R.compte_pour_zone(n):
            zones[R.cle_zone(n)].add(n["DATEADDED"][:8])
    part = R.parts_zone(zones, jours)
    sortie = []
    for e, n in propres:
        s = R.score(n, part.get(R.cle_zone(n), 0))[0] if n else -1
        sortie.append((strate(s), s, e))
    return sortie


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dossier, sortie = args[0], args[1]
    n_total = int(args[2]) if len(args) > 2 else sum(EFFECTIFS.values())
    options = {a.split("=")[0]: a.split("=")[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    jours_exclus = set(options.get("--exclure-jours", "20261102,20261103").split(","))
    ids_exclus = set()
    if "--exclure-annotations" in options:
        with open(options["--exclure-annotations"], encoding="utf-8-sig") as f:
            ids_exclus = {l["event_id"] for l in csv.DictReader(f, delimiter=";")}

    _, _, cand = lire(dossier)
    cand = [(f, e) for f, e in cand if e["DATEADDED"][:8] not in jours_exclus and e["GlobalEventID"] not in ids_exclus]
    vus, uniques = set(), []
    for f, e in cand:                                    # un évènement n'apparaît qu'une fois
        if e["GlobalEventID"] not in vus:
            vus.add(e["GlobalEventID"])
            uniques.append((f, e))
    notes = noter(uniques)

    par_strate = defaultdict(list)
    for st, s, e in notes:
        par_strate[st].append((s, e))
    echelle = n_total / sum(EFFECTIFS.values())
    rng = random.Random(GRAINE)
    tires = []
    for st, eff in EFFECTIFS.items():
        pool = par_strate[st]
        k = min(len(pool), max(1, round(eff * echelle)))
        for s, e in rng.sample(pool, k):
            tires.append((st, s, len(pool) / k, e))
    rng.shuffle(tires)                                   # l'ordre ne révèle pas la strate

    commit = empreinte_regles()
    cles = Path(sortie).with_name(Path(sortie).stem + "_cles.csv")
    with open(sortie, "w", newline="", encoding="utf-8-sig") as f, open(cles, "w", newline="", encoding="utf-8-sig") as g:
        w, k = csv.writer(f, delimiter=";"), csv.writer(g, delimiter=";")
        w.writerow(["num", "event_id", "date_event", "date_detection", "code", "acteur1", "acteur2", "lieu", "pays_fips",
                    "nb_articles", "url", "annotateur1", "annotateur2", "commentaire"])
        k.writerow(["num", "event_id", "strate", "poids", "score_au_tirage", "empreinte_regles"])
        for i, (st, s, poids, e) in enumerate(tires, 1):
            w.writerow([i, e["GlobalEventID"], e["Day"], e["DATEADDED"], e["EventCode"], e["Actor1Name"], e["Actor2Name"],
                        e["ActionGeo_FullName"], e["ActionGeo_CountryCode"], e["NumArticles"], e["SOURCEURL"], "", "", ""])
            k.writerow([i, e["GlobalEventID"], st, f"{poids:.4f}", s, commit])
    print(f"{len(uniques)} évènements candidats (jours exclus : {sorted(jours_exclus)}), {len(tires)} tirés "
          f"(graine {GRAINE}, règles gelées, empreinte {commit})")
    for st in EFFECTIFS:
        print(f"  strate {st:7s} : {len(par_strate[st]):5d} évènements, {sum(1 for t in tires if t[0] == st):3d} tirés")
    print(f"À annoter : {sortie}\nClés (NE PAS OUVRIR avant la fin de l'annotation) : {cles}")


if __name__ == "__main__":
    main()
