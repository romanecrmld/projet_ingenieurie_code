"""Manifeste des fichiers de données : liste figée (nom, taille, empreinte SHA-256) d'un corpus GDELT (fragilité 10).

  python3 python/manifeste.py ecrire   DOSSIER ref/manifestes/NOM.csv
  python3 python/manifeste.py verifier DOSSIER ref/manifestes/NOM.csv

`data/` n'est pas versionné (trop lourd, et les données ACLED ne doivent pas être redistribuées). Le manifeste, lui,
est versionné : il dit exactement sur quels fichiers un chiffre a été calculé, et `verifier` dit si un corpus
retéléchargé est identique (GDELT peut republier un fichier, ou ne plus le servir).
"""
import csv
import hashlib
import sys
from pathlib import Path


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def lister(dossier):
    return {p.name: (p.stat().st_size, empreinte(p)) for p in sorted(Path(dossier).glob("*.export.CSV.zip"))}


def ecrire(dossier, sortie):
    Path(sortie).parent.mkdir(parents=True, exist_ok=True)
    fichiers = lister(dossier)
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["fichier", "taille", "sha256"])
        for nom, (taille, h) in fichiers.items():
            w.writerow([nom, taille, h])
    return len(fichiers)


def verifier(dossier, manifeste):
    """(manquants, différents, en_trop) : listes de noms de fichiers."""
    with open(manifeste, encoding="utf-8") as f:
        attendu = {l["fichier"]: (int(l["taille"]), l["sha256"]) for l in csv.DictReader(f)}
    present = lister(dossier)
    manquants = sorted(set(attendu) - set(present))
    differents = sorted(n for n in set(attendu) & set(present) if attendu[n] != present[n])
    en_trop = sorted(set(present) - set(attendu))
    return manquants, differents, en_trop


if __name__ == "__main__":
    action, dossier, chemin = sys.argv[1:4]
    if action == "ecrire":
        print(f"{ecrire(dossier, chemin)} fichiers -> {chemin}")
    else:
        m, d, t = verifier(dossier, chemin)
        print(f"manquants : {len(m)}, différents : {len(d)}, en trop : {len(t)}")
        for nom in m + d:
            print("  ", nom)
        sys.exit(1 if m or d else 0)
