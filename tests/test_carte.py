"""Tests de la carte (fragilité 9 de reprise/qualite/FRAGILITES.md) : préparation des données et règles de sécurité du site.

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
    """Deux pages (carte et tableau de bord) : mêmes règles de sécurité, vérifiées statiquement."""

    PAGES = ("index.html", "dashboard.html")
    SCRIPTS = ("commun.js", "carte.js", "dashboard.js")

    def lire(self, nom):
        return (SITE / nom).read_text(encoding="utf-8")

    def test_les_deux_pages_et_leurs_fichiers_existent(self):
        for nom in self.PAGES + self.SCRIPTS + ("style.css",):
            self.assertTrue((SITE / nom).exists(), nom)
        for page in self.PAGES:                                              # chaque script ou feuille appelé existe
            for chemin in re.findall(r'(?:src|href)="([^":]+\.(?:js|css))"', self.lire(page)):
                self.assertTrue((SITE / chemin).exists(), f"{page} appelle {chemin}")

    def test_navigation_entre_les_pages(self):
        js = self.lire("commun.js")
        self.assertIn("'index.html'", js)
        self.assertIn("'dashboard.html'", js)
        self.assertIn("C.entete('carte')", self.lire("carte.js"))
        self.assertIn("C.entete('tableau')", self.lire("dashboard.js"))

    def test_pas_de_html_venu_des_donnees(self):
        for nom in self.SCRIPTS:
            js = self.lire(nom)
            with self.subTest(script=nom):
                self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function")
                self.assertNotRegex(js, r"setAttribute\(\s*['\"]style['\"]")     # la politique de sécurité interdit les styles en ligne
        self.assertIn("textContent", self.lire("commun.js"))

    def test_liens_seulement_http_et_isoles(self):
        js = self.lire("commun.js")
        self.assertIn("u.protocol === 'http:' || u.protocol === 'https:'", js)   # pas de lien javascript:
        self.assertIn("noopener noreferrer", js)
        for nom in ("carte.js", "dashboard.js"):                                  # les pages passent par C.lien, jamais par href direct
            self.assertNotRegex(self.lire(nom), r"\.href\s*=")

    def test_leaflet_fige_avec_empreinte_sur_la_carte_seulement(self):
        html = self.lire("index.html")
        for f in ("leaflet.js", "leaflet.css"):
            self.assertRegex(html, rf'leaflet@1\.9\.4/dist/{f}"\s+integrity="sha256-')
        self.assertNotIn("unpkg", self.lire("dashboard.html"))                    # le tableau de bord n'a aucune dépendance externe

    def test_pas_de_script_ni_style_en_ligne_et_csp(self):
        for page in self.PAGES:
            html = self.lire(page)
            with self.subTest(page=page):
                self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html))
                self.assertIsNone(re.search(r"<style[\s>]", html))
                self.assertIsNone(re.search(r"\sstyle=", html))                 # un attribut style serait bloqué par la politique
                self.assertIsNone(re.search(r"\son[a-z]+=", html))              # pas de onclick= et assimilés
                self.assertIn("Content-Security-Policy", html)
                self.assertIn("default-src 'self'", html)

    def test_chaque_identifiant_demande_par_le_code_existe(self):
        """Une faute de frappe dans getElementById ferait échouer la page en silence : on la détecte ici."""
        dynamiques = {"maj"}                                                      # créés par commun.js
        for page, script in (("index.html", "carte.js"), ("dashboard.html", "dashboard.js")):
            html, js = self.lire(page), self.lire(script)
            for ident in set(re.findall(r"getElementById\('([^']+)'\)", js)) - dynamiques:
                with self.subTest(page=page, identifiant=ident):
                    self.assertIn(f'id="{ident}"', html)
        self.assertIn('id="entete"', self.lire("index.html"))
        self.assertIn('id="entete"', self.lire("dashboard.html"))

    def test_panneau_de_presse_sans_html_injecte(self):
        """Les titres de l'API viennent d'un tiers : textContent et liens http(s) seulement."""
        js = self.lire("commun.js")
        debut = js.index("function presseCourte")
        bloc = js[debut:js.index("window.Conflits", debut)]
        self.assertNotRegex(bloc, r"innerHTML|insertAdjacentHTML|document\.write")
        self.assertIn("textContent", bloc)
        self.assertIn("lien(a.titre", bloc)
        self.assertIn('id="presse"', self.lire("dashboard.html").replace('id="g-presse"', 'id="presse"'))
        self.assertIn('id="presse-resume"', self.lire("index.html"))

    def test_theme_clair_sombre(self):
        css = self.lire("style.css")
        self.assertIn("prefers-color-scheme: dark", css)
        self.assertIn(':root[data-theme="dark"]', css)
        self.assertIn("themechange", self.lire("commun.js"))
        self.assertIn("themechange", self.lire("carte.js"))                       # le fond de carte suit le thème

    def test_palette_validee(self):
        """Couleurs de la palette de référence (validées avec validate_palette.py en clair et en sombre)."""
        css = self.lire("style.css")
        for couleur in ("#2a78d6", "#eb6834", "#3987e5", "#d95926"):
            self.assertIn(couleur, css)


if __name__ == "__main__":
    unittest.main()
