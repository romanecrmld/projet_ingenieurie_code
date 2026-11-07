"""Statut de validation des évènements, selon le cahier des charges (fragilité 3.3 de reprise/qualite/FRAGILITES.md).

  non_verifie : ni corroboré ni confirmé ;
  corrobore   : au moins SOURCES_MIN sources indépendantes (domaines différents) rapportent le même fait en 48 h ;
  confirme    : un évènement ACLED ou UCDP correspond (à moins de DISTANCE_KM, à JOURS_TOLERANCE jours près).

Ce statut est indépendant du score de pertinence (regles.score / regles.pertinence) : un évènement peut être
« pertinent » mais « non_verifie », ou « corrobore » mais « rejete » par le score.

Le « même fait » est approché par : même lieu précis, même famille CAMEO (EventRootCode), même paire de pays
d'acteurs, dans une fenêtre de 48 h (DATEADDED), voir cle_fait. Deux articles du même domaine ne comptent qu'une fois. Limite connue : une dépêche d'agence
reprise par plusieurs journaux compte pour plusieurs sources (voir reprise/pipeline/STATUTS.md).
"""
import math
from collections import defaultdict
from datetime import datetime, timedelta
from urllib.parse import urlparse

import regles as R

SOURCES_MIN = 3
FENETRE_HEURES = 48
DISTANCE_KM = 50
JOURS_TOLERANCE = 2

# Suffixes à deux niveaux les plus courants : « bbc.co.uk » -> « bbc.co.uk », « news.yahoo.com » -> « yahoo.com »
_SUFFIXES_DOUBLES = {"co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au", "co.nz", "co.za", "com.br",
                     "com.ng", "com.pk", "co.in", "co.jp", "co.kr", "com.tr", "com.mx", "com.ar", "com.my", "com.sg",
                     "com.ph", "com.cn", "com.hk", "co.il", "com.eg", "com.sa", "com.gh", "co.ke", "com.ua"}


def domaine_source(url):
    """Domaine enregistré de l'adresse, sans sous-domaine : « https://uk.news.yahoo.com/x » -> « yahoo.com »."""
    hote = urlparse(url.lower()).netloc.split("@")[-1].split(":")[0]
    parties = [p for p in hote.split(".") if p]
    if len(parties) >= 3 and ".".join(parties[-2:]) in _SUFFIXES_DOUBLES:
        return ".".join(parties[-3:])
    return ".".join(parties[-2:])


def _heure(e):
    try:
        return datetime.strptime(e["DATEADDED"][:14], "%Y%m%d%H%M%S")
    except (ValueError, KeyError):
        return None


def cle_fait(e):
    """Clé du « même fait » : même lieu précis (identifiant de lieu GDELT, ou coordonnées arrondies à 0,1°), même
    famille CAMEO et même paire de pays d'acteurs. Une clé par région entière (premier essai) rendait 75 % des
    évènements « corroborés » : dans une région en guerre, trois journaux parlent toujours de quelque chose en 48 h."""
    lieu = e.get("ActionGeo_FeatureID") or f"{_arrondi(e['ActionGeo_Lat'])},{_arrondi(e['ActionGeo_Long'])}"
    acteurs = tuple(sorted((e.get("Actor1CountryCode", ""), e.get("Actor2CountryCode", ""))))
    # Lieu « pays entier » (type 1) : trop vague, on exige en plus le même code CAMEO exact
    famille = e["EventCode"] if e.get("ActionGeo_Type") == "1" else e["EventRootCode"]
    return lieu, famille, acteurs


def _arrondi(x):
    try:
        return f"{float(x):.1f}"
    except ValueError:
        return ""


def sources_en_48h(evenements):
    """{GlobalEventID: nombre maximal de domaines distincts dans une fenêtre de 48 h qui contient l'évènement},
    parmi les évènements du même fait (même zone, même famille CAMEO)."""
    groupes = defaultdict(list)
    for e in evenements:
        t = _heure(e)
        if t is not None:
            groupes[cle_fait(e)].append((t, domaine_source(e["SOURCEURL"]), e["GlobalEventID"]))
    fenetre = timedelta(hours=FENETRE_HEURES)
    resultat = {}
    for liste in groupes.values():
        liste.sort()
        n = len(liste)
        # largeur[s] : domaines distincts dans la fenêtre [t_s, t_s + 48 h] (fenêtre glissante, compteur de domaines)
        largeur, compte, fin = [0] * n, defaultdict(int), 0
        for s in range(n):
            while fin < n and liste[fin][0] <= liste[s][0] + fenetre:
                compte[liste[fin][1]] += 1
                fin += 1
            largeur[s] = len(compte)
            compte[liste[s][1]] -= 1
            if compte[liste[s][1]] == 0:
                del compte[liste[s][1]]
        # pour chaque évènement : meilleure fenêtre qui le contient (début entre t - 48 h et t)
        for i, (t, _, ident) in enumerate(liste):
            meilleur, s = 0, i
            while s >= 0 and liste[s][0] >= t - fenetre:
                meilleur = max(meilleur, largeur[s])
                s -= 1
            resultat[ident] = meilleur
    return resultat


def distance_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau (formule de haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(min(1.0, math.sqrt(a)))


def reference_correspondante(e, references):
    """Premier évènement de référence (ACLED/UCDP, voir references.py) à moins de DISTANCE_KM et JOURS_TOLERANCE jours,
    ou None. `references` : liste de dict(source, id, date 'AAAA-MM-JJ', lat, lon)."""
    try:
        lat, lon = float(e["ActionGeo_Lat"]), float(e["ActionGeo_Long"])
        jour = datetime.strptime(e["Day"], "%Y%m%d")
    except (ValueError, KeyError):
        return None
    for r in references:
        try:
            if abs((datetime.strptime(r["date"], "%Y-%m-%d") - jour).days) > JOURS_TOLERANCE:
                continue
            if distance_km(lat, lon, float(r["lat"]), float(r["lon"])) <= DISTANCE_KM:
                return r
        except (ValueError, KeyError, TypeError):
            continue
    return None


def statuts(evenements, references=None):
    """{GlobalEventID: dict(statut, sources_48h, reference)} pour des évènements déjà nettoyés (regles.nettoyer)."""
    sources = sources_en_48h(evenements)
    sortie = {}
    for e in evenements:
        ref = reference_correspondante(e, references) if references else None
        n = sources.get(e["GlobalEventID"], 1)
        statut = "confirme" if ref else "corrobore" if n >= SOURCES_MIN else "non_verifie"
        sortie[e["GlobalEventID"]] = {"statut": statut, "sources_48h": n,
                                      "reference": f"{ref['source']}:{ref['id']}" if ref else ""}
    return sortie


def absents_de_gdelt(references, evenements):
    """Évènements de référence (ACLED/UCDP) sans aucun évènement GDELT correspondant (fragilité 8 : conflits mal
    couverts par la presse indexée par GDELT). Ils peuvent être affichés comme une couche à part sur la carte."""
    pos = []
    for e in evenements:
        try:
            pos.append((float(e["ActionGeo_Lat"]), float(e["ActionGeo_Long"]), datetime.strptime(e["Day"], "%Y%m%d")))
        except (ValueError, KeyError):
            continue
    absents = []
    for r in references:
        try:
            jr, la, lo = datetime.strptime(r["date"], "%Y-%m-%d"), float(r["lat"]), float(r["lon"])
        except (ValueError, KeyError, TypeError):
            continue
        if not any(abs((j - jr).days) <= JOURS_TOLERANCE and distance_km(la, lo, a, b) <= DISTANCE_KM for a, b, j in pos):
            absents.append(r)
    return absents
