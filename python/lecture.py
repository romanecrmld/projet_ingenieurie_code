"""Lecture des fichiers GDELT bruts (bibliothèque partagée par les scripts).

Avant le 06/11/2026, cette fonction était dans analyse_gdelt.py et les autres scripts l'importaient de ce script
(fragilité 6 de reprise/FRAGILITES.md : deux scripts ne devraient pas dépendre l'un de l'autre). Une ligne mal formée
est comptée et ignorée, partout de la même façon (fragilité 5 : comportement incohérent entre scripts).
"""
import zipfile
from pathlib import Path

import regles as R
from gdelt_schema import lire_ligne


def lire(dossier):
    """Renvoie (nb lignes totales, nb erreurs de format, candidats [(fichier, évènement)])."""
    total, erreurs, candidats = 0, 0, []
    for z in sorted(Path(dossier).glob("*.export.CSV.zip")):
        with zipfile.ZipFile(z) as f:
            texte = f.read(f.namelist()[0]).decode("utf-8", "replace")
        for ligne in texte.splitlines():
            total += 1
            try:
                e = lire_ligne(ligne)
            except ValueError:
                erreurs += 1
                continue
            if R.est_candidat(e):
                candidats.append((z.name[:14], e))
    return total, erreurs, candidats
