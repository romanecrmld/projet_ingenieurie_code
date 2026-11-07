"""Tests de la synthèse en foyers (python/synthese.py, fragilité 6 de reprise/qualite/FRAGILITES.md). Le modèle est simulé."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import synthese as S  # noqa: E402


def foyer(lieu="Kharkiv"):
    return {"lieu": lieu, "titres": ["russia shells kharkiv"], "type": "conflit_recurrent"}


class TestResumes(unittest.TestCase):
    def test_un_echec_ponctuel_n_arrete_pas_tout(self):
        reponses = iter([None, "Combats à Kharkiv.", "Frappes à Odessa."])
        liste = S.resumer([foyer(), foyer(), foyer()], True, appel=lambda *a: next(reponses))
        self.assertEqual([f["resume"] for f in liste][1:], ["Combats à Kharkiv.", "Frappes à Odessa."])
        self.assertEqual(liste[0]["resume"], "russia shells kharkiv")            # repli sur les titres

    def test_abandon_apres_echecs_consecutifs(self):
        appels = []
        S.resumer([foyer() for _ in range(5)], True, appel=lambda *a: appels.append(1))
        self.assertEqual(len(appels), S.LLM_ECHECS_MAX)

    def test_duree_maximale(self):
        temps = iter(range(0, 10_000, 400))                                      # chaque lecture : +400 s
        appels = []
        S.resumer([foyer() for _ in range(5)], True, appel=lambda *a: appels.append(1) or "ok",
                  horloge=lambda: next(temps))
        self.assertLess(len(appels), 5)

    def test_pas_de_conflit_signale(self):
        liste = S.resumer([foyer("Toronto")], True, appel=lambda *a: "Pas de conflit armé identifié.")
        self.assertTrue(liste[0]["llm_pas_de_conflit"])

    def test_sans_llm(self):
        liste = S.resumer([foyer()], False, appel=lambda *a: self.fail("ne doit pas être appelé"))
        self.assertEqual(liste[0]["resume"], "russia shells kharkiv")


if __name__ == "__main__":
    unittest.main()
