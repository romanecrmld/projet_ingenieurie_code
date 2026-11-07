"""Tests des outils d'incertitude du calibrage (python/statistiques.py, points 4.1 et 4.2 de reprise/qualite/FRAGILITES.md)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import statistiques as S  # noqa: E402


class TestStatistiques(unittest.TestCase):
    def test_wilson_valeur_connue(self):
        """13 pertinents sur 25 gardés (échantillon de 100, seuil 50) : intervalle large, environ 33 à 70 %."""
        bas, haut = S.wilson(13, 25)
        self.assertAlmostEqual(bas, 33.5, delta=1)
        self.assertAlmostEqual(haut, 70.0, delta=1)

    def test_wilson_bornes(self):
        self.assertIsNone(S.wilson(0, 0))
        self.assertEqual(S.wilson(0, 10)[0], 0.0)
        self.assertGreater(S.wilson(10, 10)[1], 99.9)

    def test_mesures_ponderees(self):
        # (score, pertinent, poids) : un pertinent gardé de poids 1, un pertinent perdu de poids 3
        p, r = S.mesures_ponderees([(60, 1, 1.0), (60, 0, 1.0), (10, 1, 3.0)], 50)
        self.assertAlmostEqual(p, 0.5)
        self.assertAlmostEqual(r, 0.25)

    def test_bootstrap_intervalle_contient_la_mesure(self):
        lignes = [(60 if i % 2 else 10, 1 if i % 3 else 0, 1.0, "s", f"a{i}") for i in range(60)]
        (pb, ph), (rb, rh) = S.bootstrap(lignes, 50, tirages=300)
        p, r = S.mesures_ponderees([(s, y, w) for s, y, w, _, _ in lignes], 50)
        self.assertLessEqual(pb, 100 * p)
        self.assertGreaterEqual(ph, 100 * p)
        self.assertLessEqual(rb, 100 * r)
        self.assertGreaterEqual(rh, 100 * r)

    def test_bootstrap_par_article_plus_large(self):
        """Dix évènements d'un même article n'équivalent pas à dix observations indépendantes."""
        independants = [(60, 1 if i < 5 else 0, 1.0, "s", f"a{i}") for i in range(10)]
        groupes = [(60, 1 if i < 5 else 0, 1.0, "s", "a0" if i < 5 else "a1") for i in range(10)]
        lar = lambda l: (lambda ic: ic[1] - ic[0])(S.bootstrap(l, 50, tirages=400)[0])
        self.assertGreater(lar(groupes), lar(independants))

    def test_kappa(self):
        self.assertAlmostEqual(S.kappa(list("yyynn"), list("yyynn"))[0], 1.0)
        self.assertLess(S.kappa(list("yynn"), list("nyny"))[0], 0.1)
        self.assertEqual(S.kappa(list("y?"), list("?y"))[1], 0)          # les « ? » sont exclus


if __name__ == "__main__":
    unittest.main()
