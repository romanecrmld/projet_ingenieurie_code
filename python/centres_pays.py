"""Centres de référence des pays, tirés de l'API de Wikidata (point B de la relocalisation, fragilité 1.2).

Utilisation : python3 python/centres_pays.py [ref/centres_pays.csv]

Avant, le centre d'un pays venait des données GDELT elles-mêmes (lieu « pays » de GDELT, ou médiane des 500 premiers
lieux cités) : un point arbitraire, qui dépendait de l'ordre des fichiers. Ici, on interroge le service SPARQL public
de Wikidata (sans clé) : pour chaque code ISO 3166-1 alpha-3 (propriété P298), la coordonnée du pays (P625).
Les codes pays CAMEO sont presque tous des codes ISO alpha-3 ; ceux qui ne le sont pas restent sans centre de référence
et gardent l'ancien calcul (voir construire_ref_pays.py).

Le résultat est écrit dans un fichier versionné (ref/centres_pays.csv) : la carte n'appelle pas l'API à chaque lancement.
Quand Wikidata donne plusieurs points pour un pays, on garde le premier par ordre de longitude puis de latitude, pour un
résultat stable ; tous sont listés dans la colonne `autres`.
"""
import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://query.wikidata.org/sparql"
AGENT = "carte-des-conflits/0.1 (projet etudiant ; https://www.gdeltproject.org)"
REQUETE = """SELECT ?iso ?coord WHERE {
  ?pays wdt:P298 ?iso ; wdt:P625 ?coord .
  FILTER NOT EXISTS { ?pays wdt:P576 ?fin }          # pas les États disparus
}"""
SORTIE = Path(__file__).resolve().parent.parent / "ref" / "centres_pays.csv"


def interroger(requete=REQUETE, url=URL, delai=60):
    """Appelle l'API SPARQL de Wikidata et renvoie la liste des résultats (dict variable -> valeur)."""
    adresse = url + "?" + urllib.parse.urlencode({"query": requete, "format": "json"})
    req = urllib.request.Request(adresse, headers={"User-Agent": AGENT, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=delai) as r:
        donnees = json.loads(r.read().decode("utf-8"))
    return [{k: v["value"] for k, v in ligne.items()} for ligne in donnees["results"]["bindings"]]


def point(wkt):
    """« Point(23.65 -2.88) » -> (lat, lon) en flottants. Wikidata écrit longitude puis latitude."""
    lon, lat = wkt.strip()[len("Point("):-1].split()
    return float(lat), float(lon)


def centres(resultats):
    """{ISO3: (lat, lon, [autres points])} : un point stable par pays."""
    par_iso = {}
    for r in resultats:
        try:
            par_iso.setdefault(r["iso"].upper(), []).append(point(r["coord"]))
        except (KeyError, ValueError):
            continue
    sortie = {}
    for iso, pts in par_iso.items():
        pts = sorted(set(pts), key=lambda p: (p[1], p[0]))
        sortie[iso] = (round(pts[0][0], 4), round(pts[0][1], 4), pts[1:])
    return sortie


def ecrire(c, chemin=SORTIE):
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["iso3", "lat", "lon", "autres", "source"])
        for iso in sorted(c):
            lat, lon, autres = c[iso]
            w.writerow([iso, lat, lon, " ".join(f"{a:.4f}/{b:.4f}" for a, b in autres), "wikidata P625"])


def lire(chemin=SORTIE):
    """{ISO3: (lat, lon)} depuis le fichier versionné (vide s'il n'existe pas)."""
    if not Path(chemin).exists():
        return {}
    with open(chemin, encoding="utf-8") as f:
        return {l["iso3"]: (l["lat"], l["lon"]) for l in csv.DictReader(f)}


if __name__ == "__main__":
    chemin = Path(sys.argv[1]) if len(sys.argv) > 1 else SORTIE
    c = centres(interroger())
    ecrire(c, chemin)
    print(f"{len(c)} pays -> {chemin} ({sum(1 for v in c.values() if v[2])} avec plusieurs points dans Wikidata)")
