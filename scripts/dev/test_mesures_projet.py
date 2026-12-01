"""mesures_projet.py (GES-12) : les calculs sur des données GitHub fabriquées, sans réseau.

    Linux : python3 -m unittest discover -s scripts/dev -p "test_mesures_projet.py"      Windows : py -3 -m unittest discover -s scripts/dev -p "test_mesures_projet.py"
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mesures_projet as m  # noqa: E402


def issue(etat, jalon, cree, ferme=None):
    return {"state": etat, "milestone": {"title": jalon}, "created_at": cree + "T10:00:00Z", "closed_at": ferme + "T10:00:00Z" if ferme else None}


def pr(numero, auteur, base, etat="MERGED", fusion_par=None, revues=(), corps="", cree="2026-11-01T10:00:00Z", fusionne="2026-11-01T11:00:00Z"):
    return {"number": numero, "author": {"login": auteur}, "baseRefName": base, "state": etat, "mergedBy": {"login": fusion_par or auteur}, "body": corps,
            "reviews": [{"state": s, "author": {"login": a}} for s, a in revues], "createdAt": cree, "mergedAt": fusionne}


ISSUES = [issue("closed", "M1", "2026-10-16", "2026-10-30"), issue("closed", "M1", "2026-10-17", "2026-11-03"), issue("open", "M5", "2026-11-17")]
JALONS = [{"title": "M1", "due_on": "2026-11-01T00:00:00Z"}, {"title": "M5", "due_on": "2026-12-06T00:00:00Z"}]
PRS = [
    pr(1, "A", "main", revues=[("APPROVED", "B")], corps="Closes #3", fusion_par="B"),
    pr(2, "A", "main", revues=[("APPROVED", "A")]),  # une approbation de soi-même ne compte pas
    pr(3, "A", "dev-x"),
    pr(4, "app/dependabot", "main", revues=[("APPROVED", "B")]),
    pr(5, "B", "main", etat="CLOSED"),
]
RUNS = [
    {"conclusion": "success", "event": "push", "databaseId": 1}, {"conclusion": "failure", "event": "pull_request", "databaseId": 2},
    {"conclusion": "failure", "event": "pull_request", "databaseId": 3}, {"conclusion": "cancelled", "event": "pull_request", "databaseId": 4},
]


class Issues(unittest.TestCase):
    def test_totaux_et_jalons(self):
        i = m.mesurer(ISSUES, JALONS, PRS, RUNS)["issues"]
        self.assertEqual((i["total"], i["fermees"], i["creees_avant_le_18_10"]), (3, 2, 2))
        self.assertEqual((i["derniere_creation"], i["derniere_fermeture"]), ("2026-11-17", "2026-11-03"))
        self.assertEqual(i["par_jalon"]["M1"], {"ouvertes": 0, "fermees": 2, "fermees_apres_echeance": 1, "derniere_fermeture": "2026-11-03"})
        self.assertEqual(i["par_jalon"]["M5"]["ouvertes"], 1)


class PullRequests(unittest.TestCase):
    def setUp(self):
        self.p = m.mesurer(ISSUES, JALONS, PRS, RUNS)["pull_requests"]

    def test_les_robots_et_les_pr_fermees_sans_fusion_ne_comptent_pas(self):
        self.assertEqual((self.p["total"], self.p["humaines_fusionnees"], self.p["robots"]), (5, 3, 1))

    def test_l_approbation_doit_venir_de_l_autre_membre(self):
        self.assertEqual(self.p["par_branche_cible"]["main"], {"fusionnees": 2, "approuvees_par_l_autre": 1, "fusionnees_par_leur_auteur": 1})

    def test_une_pr_fusionnee_par_son_auteur_sans_approbation_est_vue(self):
        self.assertEqual(self.p["par_branche_cible"]["dev-x"], {"fusionnees": 1, "approuvees_par_l_autre": 0, "fusionnees_par_leur_auteur": 1})

    def test_closes_et_delai(self):
        self.assertEqual(self.p["avec_closes"], 1)
        self.assertEqual(self.p["delai_median_heures"], 1.0)


class Ci(unittest.TestCase):
    def test_echecs_et_evenements(self):
        ci = m.mesurer(ISSUES, JALONS, PRS, RUNS)["ci"]
        self.assertEqual((ci["executions"], ci["echecs"], ci["annulees"]), (4, 2, 1))
        self.assertEqual(ci["par_evenement"]["pull_request"], {"failure": 2, "cancelled": 1})

    def test_les_jobs_distinguent_controles_et_tests(self):
        jobs = {"2": ["sonarqube", "snyk"], "3": ["sonarqube", "frontend"]}
        ci = m.mesurer(ISSUES, JALONS, PRS, RUNS, jobs)["ci"]
        self.assertEqual(ci["jobs_en_echec"], {"sonarqube": 2, "snyk": 1, "frontend": 1})
        self.assertEqual(ci["echecs_uniquement_sur_controles"], 1)

    def test_le_rapport_se_lit(self):
        texte = m.rapport(m.mesurer(ISSUES, JALONS, PRS, RUNS, {"2": ["snyk"], "3": ["snyk"]}))
        for attendu in ("2 fermées sur 3", "50.0 %", "uniquement sur sonarqube, snyk, docker ou gitleaks : 2"):
            self.assertIn(attendu, texte)


if __name__ == "__main__":
    unittest.main()
