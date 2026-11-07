"""Recalibrage du score (fragilités 3.2, 3.4 et 4.1 de docs/qualite/FRAGILITES.md).

  python3 python/recalibrer.py reglage   # compare les variantes sur l'échantillon de RÉGLAGE (27/10 - 05/11)
  python3 python/recalibrer.py final     # mesure UNE FOIS la variante retenue sur l'échantillon de TEST (13 - 19/10)

Protocole décidé avant de regarder les résultats (06/11/2026) :
- les variantes sont comparées sur l'échantillon de réglage seulement (calibrage/echantillon_validation.csv) ;
- critère : F1 pondérée (moyenne harmonique de la précision et du rappel pondérés), à seuil choisi pour chaque
  variante ; à F1 égale à 0,02 près, la variante la plus simple (le moins de changements) est préférée ;
- la variante retenue est ensuite mesurée une seule fois sur l'échantillon de test (calibrage/echantillon_validation2.csv),
  sans retour en arrière ; le résultat est publié tel quel, même s'il est moins bon ;
- étiquettes : colonne `annotateur2` (Claude, titres seuls, critères de docs/qualite/CRITERES.md) ; les « ? » sont exclus.
Les poids d'échantillonnage restent ceux du tirage : ils décrivent la façon dont l'échantillon a été tiré, et restent
valables même si les règles (donc les scores) ont changé depuis.
"""
import csv
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import evaluer_calibrage as EC            # noqa: E402
import regles as R                        # noqa: E402
from statistiques import bootstrap, mesures_ponderees   # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
REGLAGE = ("calibrage/echantillon_validation.csv", "calibrage/echantillon_validation_cles.csv", "data/analyse/recent")
TEST = ("calibrage/echantillon_validation2.csv", "calibrage/echantillon_validation2_cles.csv", "data/analyse/validation2")
SEUILS = list(range(30, 81, 5))


def lire_csv(chemin):
    with open(RACINE / chemin, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def charger(echantillon, colonne="annotateur2"):
    annotes, cles, dossier = echantillon
    annot = lire_csv(annotes)
    cles = {c["event_id"]: c for c in lire_csv(cles)}
    evts = EC.retrouver({a["event_id"] for a in annot}, RACINE / dossier)
    lignes = []
    for a in annot:
        lab = EC.label(a.get(colonne))
        if lab is None or a["event_id"] not in evts:
            continue
        c = cles[a["event_id"]]
        lignes.append((evts[a["event_id"]], 1 if lab else 0, float(c["poids"]), c["strate"], a["url"]))
    return lignes, RACINE / dossier


@contextmanager
def reglages(**valeurs):
    """Applique temporairement des réglages de regles.py (constantes ou dictionnaires)."""
    anciens = {k: getattr(R, k) for k in valeurs}
    try:
        for k, v in valeurs.items():
            setattr(R, k, v)
        yield
    finally:
        for k, v in anciens.items():
            setattr(R, k, v)


def noter(lignes, dossier):
    EC.ZONES.clear()
    EC.ZONES.update(EC.parts_zone(dossier))
    sortie = []
    for e, y, w, strate, url in lignes:
        n = R.nettoyer(e)
        s = R.score(n, EC.ZONES.get(R.cle_zone(n), 0))[0] if n else -1
        sortie.append((s, y, w, strate, url))
    return sortie


def meilleur_seuil(notes):
    meilleur = None
    for seuil in SEUILS:
        p, r = mesures_ponderees([(s, y, w) for s, y, w, _, _ in notes], seuil)
        if p is None or r is None or p + r == 0:
            continue
        f1 = 2 * p * r / (p + r)
        if meilleur is None or f1 > meilleur[0] + 1e-9:
            meilleur = (f1, seuil, p, r)
    return meilleur


# Variantes : (nom, nombre de changements, réglages). Décidées avant de regarder les résultats ; chacune répond à une
# fragilité écrite dans FRAGILITES.md (3.2 importance constante, 3.4 catégorie « pays », poids jamais optimisés).
POIDS = dict(R.POIDS)
# Les réglages ci-dessous partent des valeurs d'AVANT le recalibrage du 06/11/2026 (pays 0,7), pour que la mesure
# reste rejouable après l'application du résultat dans regles.py.
SCORE_ACTEURS_AVANT = {**R.SCORE_ACTEURS, "pays": 0.7}
VARIANTES = [
    ("actuelle", 0, {"SCORE_ACTEURS": SCORE_ACTEURS_AVANT}),
    ("sans importance constante (3.2)", 1, {"IMPORTANCE_NEUTRE": 0.0, "SCORE_ACTEURS": SCORE_ACTEURS_AVANT}),
    ("catégorie pays 0,7 -> 0,4 (3.4)", 1, {"SCORE_ACTEURS": {**R.SCORE_ACTEURS, "pays": 0.4}}),
    ("acteurs 40 / couverture 10", 1, {"POIDS": {**POIDS, "acteurs": 40, "couverture": 10},
                                      "SCORE_ACTEURS": SCORE_ACTEURS_AVANT}),
    ("action 30 / couverture 10", 1, {"POIDS": {**POIDS, "action": 30, "couverture": 10},
                                     "SCORE_ACTEURS": SCORE_ACTEURS_AVANT}),
    ("zone 20 / couverture 10", 1, {"POIDS": {**POIDS, "zone": 20, "couverture": 10}, "SCORE_ACTEURS": SCORE_ACTEURS_AVANT}),
    ("pays 0,4 + acteurs 40 / couverture 10", 2,
     {"SCORE_ACTEURS": {**R.SCORE_ACTEURS, "pays": 0.4}, "POIDS": {**POIDS, "acteurs": 40, "couverture": 10}}),
]


def tableau(lignes, dossier, variantes):
    resultats = []
    for nom, n, regl in variantes:
        with reglages(**regl):
            notes = noter(lignes, dossier)
        m = meilleur_seuil(notes)
        with reglages(**regl):
            p50, r50 = mesures_ponderees([(s, y, w) for s, y, w, _, _ in notes], 50)
        resultats.append((nom, n, m, p50, r50, notes))
    return resultats


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "reglage"
    if mode == "reglage":
        lignes, dossier = charger(REGLAGE)
        print(f"Réglage : {len(lignes)} évènements annotés, {sum(y for _, y, *_ in lignes)} pertinents\n")
        print("| Variante | Seuil retenu | F1 | Précision | Rappel | Précision au seuil 50 | Rappel au seuil 50 |")
        print("|---|---|---|---|---|---|---|")
        for nom, n, m, p50, r50, _ in tableau(lignes, dossier, VARIANTES):
            f1, seuil, p, r = m
            print(f"| {nom} | {seuil} | {f1:.2f} | {100 * p:.0f} % | {100 * r:.0f} % | {100 * p50:.0f} % | {100 * r50:.0f} % |")
    else:
        nom = sys.argv[2]
        seuil = int(sys.argv[3])
        regl = next(v[2] for v in VARIANTES if v[0] == nom)
        lignes, dossier = charger(TEST)
        with reglages(**regl):
            notes = noter(lignes, dossier)
        p, r = mesures_ponderees([(s, y, w) for s, y, w, _, _ in notes], seuil)
        icp, icr = bootstrap(notes, seuil)
        print(f"TEST (une seule mesure) : variante « {nom} », seuil {seuil}, {len(lignes)} évènements, "
              f"{sum(y for _, y, *_ in lignes)} pertinents")
        print(f"Précision {100 * p:.0f} % [{icp[0]:.0f}-{icp[1]:.0f}], rappel {100 * r:.0f} % [{icr[0]:.0f}-{icr[1]:.0f}]")
        with reglages(SCORE_ACTEURS=SCORE_ACTEURS_AVANT):
            notes0 = noter(lignes, dossier)
        p0, r0 = mesures_ponderees([(s, y, w) for s, y, w, _, _ in notes0], 50)
        print(f"Pour comparaison, règles d'avant le recalibrage au seuil 50 : précision {100 * p0:.0f} %, rappel {100 * r0:.0f} %")
