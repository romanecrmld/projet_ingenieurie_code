"""Incertitude des mesures de calibrage (point 4.1 de reprise/qualite/FRAGILITES.md).

Sans dépendance : intervalle de Wilson (proportion simple) et rééchantillonnage par article pondéré par strate.
"""
import math
import random


def wilson(succes, total, z=1.96):
    """Intervalle de confiance de Wilson à 95 % pour une proportion. Renvoie (bas, haut) en %, ou None si total = 0."""
    if total <= 0:
        return None
    p = succes / total
    d = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / d
    marge = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return 100 * max(0.0, centre - marge), 100 * min(1.0, centre + marge)


def texte_intervalle(succes, total):
    iv = wilson(succes, total)
    return "-" if iv is None else f"{100 * succes / total:.0f} % [{iv[0]:.0f}-{iv[1]:.0f}]"


def mesures_ponderees(lignes, seuil):
    """lignes : (score, pertinent 0/1, poids). Renvoie (précision, rappel) pondérés, ou None si indéfini."""
    garde = sum(w for s, _, w in lignes if s >= seuil)
    vp = sum(w for s, y, w in lignes if s >= seuil and y)
    pos = sum(w for _, y, w in lignes if y)
    return (vp / garde if garde else None, vp / pos if pos else None)


def bootstrap(lignes, seuil, graine=7, tirages=2000):
    """Intervalles à 95 % (précision, rappel) par rééchantillonnage.

    lignes : (score, pertinent, poids, strate, article). On rééchantillonne les ARTICLES à l'intérieur de chaque
    strate : plusieurs évènements d'un même article ne comptent pas pour des observations indépendantes.
    Renvoie ((bas, haut) précision, (bas, haut) rappel) en %, None si trop peu de tirages définis."""
    rng = random.Random(graine)
    groupes = {}
    for s, y, w, strate, art in lignes:
        groupes.setdefault(strate, {}).setdefault(art, []).append((s, y, w))
    liste = {k: list(v.values()) for k, v in groupes.items()}
    precisions, rappels = [], []
    for _ in range(tirages):
        tir = []
        for arts in liste.values():
            for _ in arts:
                tir.extend(rng.choice(arts))
        p, r = mesures_ponderees(tir, seuil)
        if p is not None:
            precisions.append(p)
        if r is not None:
            rappels.append(r)

    def ic(v):
        if len(v) < tirages // 2:
            return None
        v.sort()
        return 100 * v[int(0.025 * len(v))], 100 * v[int(0.975 * len(v)) - 1]
    return ic(precisions), ic(rappels)


def kappa(a, b):
    """Kappa de Cohen entre deux séries d'étiquettes 'y'/'n' (accord corrigé du hasard). None si indéfini."""
    paires = [(x, y) for x, y in zip(a, b) if x in ("y", "n") and y in ("y", "n")]
    n = len(paires)
    if n == 0:
        return None, 0, 0.0
    accord = sum(1 for x, y in paires if x == y) / n
    pa, pb = sum(1 for x, _ in paires if x == "y") / n, sum(1 for _, y in paires if y == "y") / n
    attendu = pa * pb + (1 - pa) * (1 - pb)
    return (None if attendu == 1 else (accord - attendu) / (1 - attendu)), n, accord
