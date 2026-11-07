"""Tests de la fenêtre fixe de persistance des zones (regles.parts_zone, point 3.1 de reprise/qualite/FRAGILITES.md).

Lancer : python3 -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import regles as R  # noqa: E402


class TestPartZone(unittest.TestCase):
    def setUp(self):
        self.sauve = R.ZONE_FENETRE_FIXE
        R.ZONE_FENETRE_FIXE = True

    def tearDown(self):
        R.ZONE_FENETRE_FIXE = self.sauve

    def test_lot_court_n_active_pas_tout(self):
        """Un lot d'un seul jour : avant, toute zone valait 1 ; maintenant 1/9."""
        zones = {"AF01": {"20261105"}}
        self.assertAlmostEqual(R.parts_zone(zones, {"20261105"})["AF01"], 1 / 9)
        R.ZONE_FENETRE_FIXE = False
        self.assertEqual(R.parts_zone(zones, {"20261105"})["AF01"], 1.0)

    def test_denominateur_independant_de_la_taille_du_lot(self):
        """Même zone, mêmes trois jours de combat : même part, que le lot couvre 3 ou 9 jours."""
        trois = {"20261103", "20261104", "20261105"}
        zones = {"UP12": trois}
        court = R.parts_zone(zones, trois)["UP12"]
        long_ = R.parts_zone(zones, {f"202611{j:02d}" for j in range(1, 6)} | trois)["UP12"]
        self.assertEqual(court, long_)
        self.assertAlmostEqual(court, 3 / 9)

    def test_seuls_les_derniers_jours_comptent(self):
        """Un combat vieux de plus de 9 jours sort de la fenêtre (corpus de 30 jours)."""
        zones = {"SU05": {"20261001", "20261105"}}
        jours = {"20261001", "20261105"}
        self.assertAlmostEqual(R.parts_zone(zones, jours)["SU05"], 1 / 9)

    def test_historique_fusionne(self):
        """Un lot de 15 minutes plus l'historique des lots précédents donne une vraie persistance."""
        hist = {"SY03": {"20261101", "20261102", "20261103", "20261104"}}
        part = R.parts_zone({"SY03": {"20261105"}}, {"20261105"}, historique=hist)["SY03"]
        self.assertAlmostEqual(part, 5 / 9)
        self.assertGreaterEqual(part, R.SEUIL_ZONE_ACTIVE)

    def test_lot_vide(self):
        self.assertEqual(R.parts_zone({}, set()), {})


class TestHistoriquePersiste(unittest.TestCase):
    """Historique écrit sur disque entre deux lots (historique_zones.py)."""

    def setUp(self):
        import tempfile
        self.dossier = tempfile.mkdtemp()
        self.chemin = Path(self.dossier) / "historique.json"
        self.sauve = R.ZONE_FENETRE_FIXE
        R.ZONE_FENETRE_FIXE = True

    def tearDown(self):
        import shutil
        shutil.rmtree(self.dossier, ignore_errors=True)
        R.ZONE_FENETRE_FIXE = self.sauve

    def test_lots_successifs_rendent_la_zone_active(self):
        """Quatre lots d'un jour chacun : au quatrième, la zone a 4 jours sur 9, au-dessus du seuil de 0,3."""
        import historique_zones as H
        for jour in ("20261102", "20261103", "20261104", "20261105"):
            hist = H.charger(self.chemin)
            lot = {"SY03": {jour}}
            part = R.parts_zone(lot, {jour}, historique=hist)["SY03"]
            H.enregistrer(H.ajouter(hist, lot), self.chemin)
        self.assertAlmostEqual(part, 4 / 9)
        self.assertGreaterEqual(part, R.SEUIL_ZONE_ACTIVE)

    def test_fenetre_glissante_de_30_jours(self):
        import historique_zones as H
        hist = H.ajouter({"A": {"20260901"}, "B": {"20261001"}}, {"B": {"20261105"}})
        self.assertNotIn("A", hist)                           # plus de 30 jours avant le 05/11
        self.assertEqual(hist["B"], {"20261105"})

    def test_fichier_absent_ou_abime(self):
        import historique_zones as H
        self.assertEqual(H.charger(self.chemin), {})
        self.chemin.write_text("{pas du json", encoding="utf-8")
        self.assertEqual(H.charger(self.chemin), {})


if __name__ == "__main__":
    unittest.main()
