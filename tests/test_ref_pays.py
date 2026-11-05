"""Tests de la table des pays (ref/pays.csv). Lancer : python3 -m unittest discover -s tests

Ils échouent si une erreur connue revient (régions prises pour des pays, Palestine placée en
Israël, deux codes pour le même FIPS) ou si la table s'écarte des fichiers officiels.
Ils ne demandent aucune donnée GDELT.
"""
import csv
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "python"))
import construire_ref_pays as C          # noqa: E402

PAYS = {l["cameo"]: l for l in csv.DictReader(open(RACINE / "ref" / "pays.csv", encoding="utf-8"))}
CORRECTIONS = C.lire_corrections()
FIPS_OFFICIELS = dict(C.lire_table(RACINE / "ref" / "FIPS.country.txt", en_tete=False))


class TestRefPays(unittest.TestCase):
    def test_aucune_region_dans_la_table(self):
        """Les 25 non-pays du fichier officiel (The West, Africa, Baghdad…) sont exclus."""
        officiels = C.codes_pays_officiels()
        intrus = [c for c in PAYS if c not in officiels and c not in CORRECTIONS]
        self.assertEqual(intrus, [])
        for region in ("WST", "AFR", "SEA", "MEA", "ASA", "CAS", "SAS", "CRB", "SAF", "BAG"):
            self.assertNotIn(region, PAYS)

    def test_palestine_pas_en_israel(self):
        for code in ("PSE", "WSB"):
            self.assertEqual(PAYS[code]["fips"], "WE", code)
        self.assertEqual(PAYS["PSE"]["nom"], "Palestine")
        self.assertEqual(PAYS["GZS"]["fips"], "GZ")
        self.assertEqual(PAYS["ISR"]["fips"], "IS")

    def test_un_fips_pour_un_seul_code(self):
        """Deux codes CAMEO ne partagent un FIPS que s'ils sont tous deux corrigés à la main (WSB et PSE -> WE)."""
        par_fips = {}
        for c, l in PAYS.items():
            par_fips.setdefault(l["fips"], []).append(c)
        for fips, codes in par_fips.items():
            if len(codes) > 1:
                self.assertTrue(all(c in CORRECTIONS for c in codes), f"{fips} partagé par {codes}")

    def test_fips_connus_du_fichier_officiel(self):
        inconnus = {c: l["fips"] for c, l in PAYS.items() if l["fips"] not in FIPS_OFFICIELS}
        self.assertEqual(inconnus, {})

    def test_corrections_appliquees(self):
        for code, c in CORRECTIONS.items():
            self.assertEqual((PAYS[code]["fips"], PAYS[code]["nom"]), (c["fips"], c["nom"]), code)

    def test_soudan_du_sud_present(self):
        """Absent du fichier CAMEO officiel (antérieur à 2011), ajouté par correction."""
        self.assertEqual(PAYS["SSD"]["fips"], "OD")

    def test_coordonnees_valides(self):
        for c, l in PAYS.items():
            self.assertTrue(-90 <= float(l["lat"]) <= 90 and -180 <= float(l["lon"]) <= 180, c)

    def test_noms_proches(self):
        self.assertTrue(C.noms_proches("Bahamas", "Bahamas, The"))
        self.assertTrue(C.noms_proches("Democratic Republic of the Congo", "Democratic Republic of the Congo"))
        self.assertFalse(C.noms_proches("Guinea", "Equatorial Guinea"))
        self.assertFalse(C.noms_proches("Mauritania", "Iraq"))


if __name__ == "__main__":
    unittest.main()
