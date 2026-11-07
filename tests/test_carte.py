"""Tests de la carte (fragilité 9 de reprise/FRAGILITES.md) : préparation des données et règles de sécurité du site.

Le JavaScript n'est pas exécuté (pas de navigateur dans les tests) : on vérifie statiquement qu'il n'insère pas de
HTML venu des données, et que la page charge Leaflet avec une empreinte SRI.
"""
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "python"))
sys.path.insert(0, str(RACINE / "tests"))
import carte_donnees as C                  # noqa: E402
from test_scripts import ligne_gdelt       # noqa: E402

SITE = RACINE / "site"


class TestPreparation(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    def fichier(self, horodatage, lignes):
        with zipfile.ZipFile(self.dossier / f"{horodatage}.export.CSV.zip", "w") as z:
            z.writestr(f"{horodatage}.export.CSV", "\n".join(lignes))

    def test_regles_appliquees_et_doublons_retires(self):
        maintenant = datetime(2026, 11, 5, 13, 0, tzinfo=timezone.utc)
        conflit = ligne_gdelt(1, "https://x.org/russia-shells-kharkiv")
        meme_article = ligne_gdelt(2, "https://x.org/russia-shells-kharkiv")          # même article, autre fichier
        fait_divers = ligne_gdelt(3, "https://z.org/man-charged-with-murder", Actor1Type1Code="", Actor1CountryCode="",
                                  Actor2CountryCode="", ActionGeo_CountryCode="US", ActionGeo_Type="3")
        self.fichier("20261105120000", [conflit, fait_divers])
        self.fichier("20261105121500", [meme_article])
        self.fichier("20261101120000", [ligne_gdelt(4, "https://x.org/old")])            # hors des 24 h
        (self.dossier / "20261105123000.export.CSV.zip").write_bytes(b"tronque")         # fichier abîmé
        evts, erreurs = C.lire_lot(self.dossier, 24, maintenant)
        self.assertEqual(sorted(e["GlobalEventID"] for e in evts), ["1", "2", "3"])
        self.assertEqual(erreurs, 1)
        points, hist = C.preparer(evts)
        self.assertEqual(len(points), 1)                     # fait divers écarté, même article affiché une seule fois
        p = points[0]
        self.assertEqual(p["statut"], "non_verifie")
        self.assertIn(p["pertinence"], ("pertinent", "a_verifier"))
        self.assertEqual(hist, {"UP07": {"20261105"}})

    def test_ecriture_atomique(self):
        chemin = self.dossier / "site" / "conflits.json"
        C.ecrire_json({"a": "é"}, chemin)
        self.assertEqual(json.loads(chemin.read_text(encoding="utf-8")), {"a": "é"})
        self.assertFalse(list(chemin.parent.glob("*.tmp")))


class TestSecuriteSite(unittest.TestCase):
    def test_pas_de_html_venu_des_donnees(self):
        js = (SITE / "carte.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")
        self.assertIn("textContent", js)
        self.assertIn("u.protocol === 'http:' || u.protocol === 'https:'", js)   # pas de lien javascript:

    def test_leaflet_fige_avec_empreinte(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        for f in ("leaflet.js", "leaflet.css"):
            self.assertRegex(html, rf'leaflet@1\.9\.4/dist/{f}"\s+integrity="sha256-')

    def test_pas_de_script_en_ligne_et_csp(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html))
        self.assertIn("Content-Security-Policy", html)

    def test_panneau_de_presse_sans_html_injecte(self):
        """Les titres de l'API viennent d'un tiers : textContent et liens http(s) seulement."""
        js = (SITE / "carte.js").read_text(encoding="utf-8")
        debut = js.index("function afficherPresse")
        fin = js.index("async function charger")
        bloc = js[debut:fin]
        self.assertNotRegex(bloc, r"innerHTML|insertAdjacentHTML|document\.write")
        self.assertIn("textContent", bloc)
        self.assertIn("lienSur(a.url)", bloc)
        self.assertIn("noopener noreferrer", bloc)
        html = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="presse"', html)

    def test_liens_externes_isoles(self):
        js = (SITE / "carte.js").read_text(encoding="utf-8")
        self.assertIn("noopener noreferrer", js)


if __name__ == "__main__":
    unittest.main()
