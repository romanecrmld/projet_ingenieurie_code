"""Prépare les données de la carte (site/conflits.json) à partir des fichiers GDELT bruts (fragilité 9).

Utilisation : python3 python/carte_donnees.py DOSSIER_ZIP DOSSIER_SITE [HEURES]

Avant, maj.sh filtrait les fichiers avec awk et écrivait un CSV séparé par des virgules : aucune règle de regles.py
n'était appliquée, et une adresse contenant une virgule décalait les colonnes. Ici :
  1. lecture des fichiers bruts (*.export.CSV.zip) des HEURES dernières heures (24 par défaut, date de détection) ;
  2. nettoyage complet (regles.nettoyer : filtre strict, blogs, criminalité locale, relocalisation) ;
  3. persistance des zones avec l'historique sur disque (historique_zones.py, fragilité 3.1) ;
  4. score, pertinence, statut de validation (validation.py ; `confirme` si data/references.json existe) ;
  5. un seul point par article et par lieu (le même article indexé dans deux fichiers n'apparaît qu'une fois) ;
  6. écriture atomique de conflits.json et absents.json (évènements ACLED/UCDP sans équivalent GDELT).
Les évènements « rejete » ne sont pas écrits : la page ne reçoit que ce qu'elle peut afficher.
"""
import json
import os
import sys
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import historique_zones as H              # noqa: E402
import regles as R                        # noqa: E402
import validation as V                    # noqa: E402
from gdelt_schema import lire_ligne       # noqa: E402
from titres import titre_url              # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
HISTORIQUE = RACINE / "data" / "historique_zones.json"
REFERENCES = RACINE / "data" / "references.json"


def lire_lot(dossier, heures, maintenant=None):
    """Évènements candidats des fichiers des `heures` dernières heures. Renvoie (évènements, lignes illisibles)."""
    maintenant = maintenant or datetime.now(timezone.utc)
    limite = (maintenant - timedelta(hours=heures)).strftime("%Y%m%d%H%M%S")
    evts, erreurs = {}, 0
    for z in sorted(Path(dossier).glob("*.export.CSV.zip")):
        if z.name[:14] < limite:
            continue
        try:
            with zipfile.ZipFile(z) as f:
                texte = f.read(f.namelist()[0]).decode("utf-8", "replace")
        except (zipfile.BadZipFile, IndexError, OSError):
            erreurs += 1                         # fichier tronqué : ignoré, il sera retéléchargé
            continue
        for ligne in texte.splitlines():
            try:
                e = lire_ligne(ligne)
            except ValueError:
                erreurs += 1
                continue
            if R.est_candidat(e):
                evts[e["GlobalEventID"]] = e
    return list(evts.values()), erreurs


def preparer(evenements, historique=None, references=None):
    """Évènements à afficher (dicts prêts pour le JSON), et historique mis à jour."""
    propres = [x for x in (R.nettoyer(e) for e in evenements) if x]
    jours = {e["DATEADDED"][:8] for e in propres}
    zone_jours = defaultdict(set)
    for e in propres:
        if R.compte_pour_zone(e):
            zone_jours[R.cle_zone(e)].add(e["DATEADDED"][:8])
    historique = historique or {}
    part = R.parts_zone(zone_jours, jours, historique=historique)
    statuts = V.statuts(propres, references)
    sortie, vus = [], set()
    for e in sorted(propres, key=lambda x: x["DATEADDED"], reverse=True):
        score = R.score(e, part.get(R.cle_zone(e), 0))[0]
        pert = R.pertinence(score)
        cle = (e["SOURCEURL"], round(float(e["ActionGeo_Lat"]), 2), round(float(e["ActionGeo_Long"]), 2))
        if pert == "rejete" or cle in vus:
            continue
        vus.add(cle)
        s = statuts[e["GlobalEventID"]]
        sortie.append({
            "id": e["GlobalEventID"], "date": e["Day"], "detection": e["DATEADDED"], "code": e["EventCode"],
            "lieu": e["ActionGeo_FullName"], "lat": float(e["ActionGeo_Lat"]), "lon": float(e["ActionGeo_Long"]),
            "pays": e["ActionGeo_CountryCode"],
            "pays_nom": e["ActionGeo_FullName"].split(",")[-1].strip() or e["ActionGeo_CountryCode"],
            "titre": titre_url(e["SOURCEURL"]) or "", "source": e["SOURCEURL"], "domaine": V.domaine_source(e["SOURCEURL"]),
            "score": score, "pertinence": pert, "statut": s["statut"], "sources_48h": s["sources_48h"],
            "reference": s["reference"], "acteurs": " / ".join(x for x in (e["Actor1Name"], e["Actor2Name"]) if x),
            "relocalise": bool(e.get("lieu_corrige")),
            "lieu_gdelt": e.get("lieu_gdelt_nom", "") if e.get("lieu_corrige") else "",
        })
    return sortie, H.ajouter(historique, zone_jours)


def ecrire_json(objet, chemin):
    """Écriture atomique : la page ne lit jamais un fichier à moitié écrit."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(objet, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, chemin)


def main(dossier, site, heures=24):
    evts, erreurs = lire_lot(dossier, heures)
    references = json.loads(REFERENCES.read_text(encoding="utf-8")) if REFERENCES.exists() else None
    historique = H.charger(HISTORIQUE)
    points, historique = preparer(evts, historique, references)
    H.enregistrer(historique, HISTORIQUE)
    absents = V.absents_de_gdelt(references, evts) if references else []
    maj = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ecrire_json({"mise_a_jour": maj, "heures": heures, "evenements": points,
                 "references_disponibles": references is not None, "lignes_illisibles": erreurs},
                Path(site) / "conflits.json")
    ecrire_json({"mise_a_jour": maj, "evenements": absents}, Path(site) / "absents.json")
    print(f"{len(evts)} candidats, {len(points)} affichés, {len(absents)} absents de GDELT, {erreurs} lignes illisibles")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 24)
