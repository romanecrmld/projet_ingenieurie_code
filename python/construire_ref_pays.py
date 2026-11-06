"""Construit la table des pays : code CAMEO (3 lettres), code FIPS (2 lettres), nom, centre.

Utilisation :
    python3 python/construire_ref_pays.py DOSSIER_ZIP ref/pays.csv [ref/pays_a_verifier.csv]

GDELT n'utilise pas les mêmes codes pour le pays d'un acteur (CAMEO, proche de l'ISO à 3 lettres)
et pour un lieu (FIPS à 2 lettres). La correspondance est construite en quatre temps :

1. LISTE BLANCHE (ref/CAMEO.country.txt, table officielle) : seuls les vrais pays sont gardés.
   Le fichier officiel mélange pays et non-pays (régions comme « The West », « Africa », ou
   « Baghdad ») : les 25 premières lignes ne sont pas des pays, sauf la Cisjordanie (WSB) et
   la bande de Gaza (GZS), gardées comme territoires.
2. CORRECTIONS (ref/pays_corrections.csv) : décisions prises à la main, elles priment sur tout.
3. STATISTIQUE : pour les autres codes, le code FIPS le plus fréquent parmi les lieux associés à
   l'acteur. Elle n'est retenue que si elle passe les contrôles ci-dessous.
4. ALERTES (ref/pays_a_verifier.csv) : un code qui échoue à un contrôle n'entre PAS dans
   pays.csv (l'évènement n'est alors pas relocalisé pour ce code) et est listé avec son motif.

Contrôles : `nom_different` (le nom officiel CAMEO ne ressemble pas au nom FIPS de
ref/FIPS.country.txt), `peu_donnees` (moins de MIN_OCCURRENCES occurrences), `part_faible` (le
code FIPS dominant pèse moins de PART_MIN), `fips_partage` (deux codes CAMEO pour le même FIPS).
Quand le nom officiel correspond au nom FIPS, il sert de preuve indépendante : les contrôles
`peu_donnees` et `part_faible` ne s'appliquent alors pas (ex. Jordanie, 45 % seulement).

Les fichiers officiels viennent de https://www.gdeltproject.org/data/lookups/ (CAMEO.country.txt
et FIPS.country.txt) ; ils sont recopiés dans ref/ pour que la construction soit reproductible.
"""
import csv
import difflib
import re
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).parent))
from centres_pays import lire as lire_centres  # noqa: E402
from gdelt_schema import lire_ligne      # noqa: E402

REF = Path(__file__).resolve().parent.parent / "ref"
MIN_OCCURRENCES = 30    # en dessous, la statistique seule n'est pas assez solide
PART_MIN = 0.5          # part minimale du code FIPS le plus fréquent
TERRITOIRES = {"WSB", "GZS"}           # Cisjordanie et Gaza : dans la zone « non-pays » du fichier officiel
PREMIER_PAYS = "AFG"                   # le fichier officiel liste d'abord les non-pays, puis les pays dans l'ordre alphabétique


def lire_table(chemin, en_tete=True):
    """Fichier officiel (code<TAB>libellé) -> liste de (code, libellé) dans l'ordre.

    CAMEO.country.txt a une ligne d'en-tête, FIPS.country.txt n'en a pas."""
    lignes = Path(chemin).read_text(encoding="utf-8").splitlines()[1 if en_tete else 0:]
    return [tuple(l.split("\t", 1)) for l in lignes if "\t" in l]


def codes_pays_officiels(chemin=REF / "CAMEO.country.txt"):
    """Dictionnaire code CAMEO -> nom officiel, limité aux vrais pays et aux territoires."""
    table = lire_table(chemin)
    codes = [c for c, _ in table]
    debut_pays = codes.index(PREMIER_PAYS)
    return {c: nom for i, (c, nom) in enumerate(table) if i >= debut_pays or c in TERRITOIRES}


def lire_corrections(chemin=REF / "pays_corrections.csv"):
    """Corrections manuelles : code CAMEO -> ligne (fips, nom, lat, lon, commentaire)."""
    if not Path(chemin).exists():
        return {}
    return {l["cameo"]: l for l in csv.DictReader(open(chemin, encoding="utf-8"))}


def normaliser(nom):
    """Nom en minuscules, sans accents ni mots vides, pour comparer deux libellés."""
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    nom = re.sub(r"\b(the|of|and)\b", " ", nom)
    return " ".join(re.findall(r"[a-z]+", nom))


def noms_proches(a, b):
    """Vrai si deux libellés désignent vraisemblablement le même pays.

    Pas de test d'inclusion : « Guinea » ne doit pas correspondre à « Equatorial Guinea »,
    ni « Niger » à « Nigeria »."""
    a, b = normaliser(a), normaliser(b)
    return bool(a) and bool(b) and (a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.9)


def statistiques(dossier):
    """Lit les fichiers GDELT et renvoie (assoc CAMEO -> Counter(FIPS), centres, noms)."""
    assoc = defaultdict(Counter)
    centres, noms = {}, {}
    points = defaultdict(list)            # FIPS -> [(lat, lon, nom)] pour la médiane
    for z in sorted(Path(dossier).glob("*.export.CSV.zip")):
        with zipfile.ZipFile(z) as f:
            for ligne in f.read(f.namelist()[0]).decode("utf-8", "replace").splitlines():
                e = lire_ligne(ligne)
                for a in ("1", "2"):
                    pays, geo = e[f"Actor{a}CountryCode"], e[f"Actor{a}Geo_CountryCode"]
                    if pays and geo:
                        assoc[pays][geo] += 1
                for p in ("Actor1Geo", "Actor2Geo", "ActionGeo"):
                    # Plus de limite aux 500 premiers lieux (point C, 06/11/2026) : la médiane ne dépend plus
                    # de l'ordre des fichiers.
                    if e[f"{p}_Lat"]:
                        points[e[f"{p}_CountryCode"]].append(
                            (float(e[f"{p}_Lat"]), float(e[f"{p}_Long"]), e[f"{p}_FullName"].split(",")[-1].strip()))
                    if e[f"{p}_Type"] == "1" and e[f"{p}_Lat"]:
                        centres[e[f"{p}_CountryCode"]] = (e[f"{p}_Lat"], e[f"{p}_Long"])
                        noms[e[f"{p}_CountryCode"]] = e[f"{p}_FullName"]
    for fips, pts in points.items():
        if fips not in centres and len(pts) >= 3:
            centres[fips] = (round(median(p[0] for p in pts), 4), round(median(p[1] for p in pts), 4))
            noms[fips] = Counter(p[2] for p in pts).most_common(1)[0][0]
    return assoc, centres, noms


# Codes pays CAMEO qui diffèrent du code ISO 3166-1 alpha-3 (utilisé par Wikidata)
CAMEO_VERS_ISO = {"TMP": "TLS"}


def construire(dossier):
    """Renvoie (lignes de pays.csv, alertes). Chaque alerte : dict(cameo, nom_officiel, fips, nom_fips, part, n, motif)."""
    officiels = codes_pays_officiels()
    corrections = lire_corrections()
    noms_fips = dict(lire_table(REF / "FIPS.country.txt", en_tete=False))
    assoc, centres, noms = statistiques(dossier)

    lignes, alertes, candidats = {}, [], {}
    # Une correction peut aussi ajouter un pays absent du fichier officiel (ex. le Soudan du Sud, créé en 2011)
    a_traiter = dict(officiels)
    a_traiter.update({c: l["nom"] for c, l in corrections.items() if c not in a_traiter})
    for cameo, nom_off in a_traiter.items():
        if cameo in corrections:                                        # 2. décision manuelle
            c = corrections[cameo]
            lignes[cameo] = [cameo, c["fips"], c["nom"], c["lat"], c["lon"], sum(assoc[cameo].values())]
            continue
        compte = assoc.get(cameo)                                       # 3. statistique
        if not compte:
            continue                                                    # code jamais vu : rien à signaler
        fips, n = compte.most_common(1)[0]
        part = n / sum(compte.values())
        nom_ok = noms_proches(nom_off, noms_fips.get(fips, ""))
        motifs = []
        if not nom_ok:
            motifs.append("nom_different")
            if sum(compte.values()) < MIN_OCCURRENCES:
                motifs.append("peu_donnees")
            if part < PART_MIN:
                motifs.append("part_faible")
        if fips not in centres:
            motifs.append("sans_centre")
        candidats[cameo] = (fips, n, part, motifs, nom_ok)

    # Deux codes CAMEO pour le même FIPS : seul celui dont le nom correspond au FIPS est gardé
    par_fips = defaultdict(list)
    for cameo, (fips, *_) in candidats.items():
        par_fips[fips].append(cameo)
    for fips, codes in par_fips.items():
        deja = [c for c, l in lignes.items() if l[1] == fips]
        fautifs = [c for c in codes if not candidats[c][4]] if len(codes) + len(deja) > 1 else []
        if len(codes) > 1 and len(fautifs) == 0:
            fautifs = codes                                 # plusieurs noms corrects : on ne tranche pas
        for c in fautifs:
            candidats[c][3].append("fips_partage")

    for cameo, (fips, n, part, motifs, nom_ok) in candidats.items():
        if motifs:
            alertes.append({"cameo": cameo, "nom_officiel": officiels[cameo], "fips": fips,
                            "nom_fips": noms_fips.get(fips, "?"), "part": f"{part:.2f}", "occurrences": n,
                            "motif": " ".join(dict.fromkeys(motifs))})
        else:
            lignes[cameo] = [cameo, fips, noms[fips], *centres[fips], n]
    # Point B (06/11/2026) : centre de référence Wikidata (ref/centres_pays.csv, construit par centres_pays.py)
    # quand il existe, sauf décision manuelle. Le centre tiré de GDELT ne sert plus qu'en repli.
    reference = lire_centres()
    for cameo, l in lignes.items():
        iso = CAMEO_VERS_ISO.get(cameo, cameo)
        if cameo in corrections:
            l.append("correction")
        elif iso in reference:
            l[3], l[4] = reference[iso]
            l.append("wikidata")
        else:
            l.append("gdelt")
    return sorted(lignes.values()), sorted(alertes, key=lambda a: -a["occurrences"])


    return sorted(lignes.values()), sorted(alertes, key=lambda a: -a["occurrences"])


if __name__ == "__main__":
    lignes, alertes = construire(sys.argv[1])
    with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cameo", "fips", "nom", "lat", "lon", "occurrences", "source_centre"])
        w.writerows(lignes)
    sortie_alertes = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(sys.argv[2]).with_name("pays_a_verifier.csv")
    with open(sortie_alertes, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cameo", "nom_officiel", "fips", "nom_fips", "part", "occurrences", "motif"])
        w.writeheader()
        w.writerows(alertes)
    print(f"{len(lignes)} pays -> {sys.argv[2]} ; {len(alertes)} à vérifier -> {sortie_alertes}")
