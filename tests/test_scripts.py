"""Tests des scripts : syntaxe des scripts bash (`bash -n`), compilation des scripts Python, et un parcours complet
sur un petit fichier GDELT fabriqué (étape 6 de l'ordre de correction de reprise/qualite/FRAGILITES.md).

Lancer : python3 -m unittest discover -s tests
`bash -n` lit le script sans l'exécuter : il détecte une erreur de syntaxe, pas un mauvais comportement.
"""
import py_compile
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "python"))
from gdelt_schema import COLONNES_EVENTS  # noqa: E402

SCRIPTS_BASH = sorted(list(RACINE.glob("*.sh")) + list((RACINE / "scripts").glob("*.sh")) + list((RACINE / "docker").glob("*.sh")))
SCRIPTS_PYTHON = sorted(list((RACINE / "python").glob("*.py")) + list((RACINE / "app").glob("*.py")))


def ligne_gdelt(identifiant, url, code="190", jour="20261105", **champs):
    e = {c: "" for c in COLONNES_EVENTS}
    e.update({"GlobalEventID": str(identifiant), "Day": jour, "DATEADDED": jour + "120000", "SOURCEURL": url,
              "EventCode": code, "EventRootCode": code[:2], "ActionGeo_Lat": "49.99", "ActionGeo_Long": "36.23",
              "ActionGeo_Type": "4", "ActionGeo_CountryCode": "UP", "ActionGeo_ADM1Code": "UP07",
              "ActionGeo_FullName": "Kharkiv, Ukraine", "NumArticles": "6", "NumSources": "3",
              "Actor1Type1Code": "MIL", "Actor1CountryCode": "RUS", "Actor2CountryCode": "UKR"})
    e.update(champs)
    return "\t".join(e[c] for c in COLONNES_EVENTS)


class TestScriptsBash(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bash"), "bash absent")
    def test_syntaxe_bash(self):
        self.assertTrue(SCRIPTS_BASH, "aucun script bash trouvé")
        for s in SCRIPTS_BASH:
            with self.subTest(script=s.name):
                r = subprocess.run(["bash", "-n", str(s)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)


class TestScriptsPython(unittest.TestCase):
    def test_compilation(self):
        self.assertTrue(SCRIPTS_PYTHON)
        for s in SCRIPTS_PYTHON:
            with self.subTest(script=s.name):
                py_compile.compile(str(s), cfile=str(Path(tempfile.gettempdir()) / (s.stem + ".pyc")), doraise=True)


class TestParcoursComplet(unittest.TestCase):
    """Un petit fichier GDELT fabriqué, lu par analyse_gdelt.lire puis synthese.foyers : rien ne casse, les bons
    évènements restent, les faits divers sont écartés."""

    @classmethod
    def setUpClass(cls):
        cls.dossier = tempfile.mkdtemp()
        lignes = [ligne_gdelt(1, "https://x.org/russia-shells-kharkiv-overnight"),
                  ligne_gdelt(2, "https://y.org/ukraine-says-russian-strike-hits-kharkiv"),
                  ligne_gdelt(3, "https://z.org/man-charged-with-murder", Actor1Type1Code="", Actor1CountryCode="",
                              Actor2CountryCode="", ActionGeo_CountryCode="US", ActionGeo_Type="3"),
                  ligne_gdelt(4, "https://z.org/discussion-about-the-weather", code="040", ActionGeo_Lat="")]
        with zipfile.ZipFile(Path(cls.dossier) / "20261105120000.export.CSV.zip", "w") as z:
            z.writestr("20261105120000.export.CSV", "\n".join(lignes))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dossier, ignore_errors=True)

    def test_lecture(self):
        from lecture import lire
        total, erreurs, cand = lire(self.dossier)
        self.assertEqual((total, erreurs), (4, 0))
        self.assertEqual(len(cand), 3)                                  # le 4e n'est ni localisé ni de la famille 18-20

    def test_foyers(self):
        import regles as R
        import synthese
        foyers = synthese.foyers(self.dossier)
        self.assertEqual(len(foyers), 1)
        f = foyers[0]
        self.assertEqual(f["zone"], "UP07")
        self.assertEqual(f["evenements"], 2)
        self.assertEqual(f["articles"], 2)
        self.assertGreaterEqual(f["score_moyen"], R.SEUIL_CORROBORE)


if __name__ == "__main__":
    unittest.main()
