"""L'orchestration du prototype (`streaming/cli.py`) sans Docker : chaque appel à `docker` est remplacé par un faux qui note la commande.

Ce que les tests prouvent : les bonnes commandes partent dans le bon ordre, le mot de passe ne passe jamais par un argument et est masqué
dans les erreurs, les échecs de Docker, de Flink, de Kafka et de MongoDB sont dits, la démonstration démonte toujours son projet. Ce qu'ils
ne prouvent pas : que Docker, Flink, Kafka et MongoDB réagissent ainsi (`dev.py flux-proto demo` le fait, avec Docker).
"""

import argparse
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from streaming import cli, mongo, simulateur, verifier

MOT = "motdepasse-d-essai-0123456789"


def fini(code=0, sortie="", erreur=""):
    return subprocess.CompletedProcess(["x"], code, sortie.encode(), erreur.encode())


class Faux:
    """Remplace `subprocess.run` : note chaque appel, rend les réponses dans l'ordre (ou une réponse unique)."""

    def __init__(self, *reponses):
        self.reponses, self.appels = list(reponses), []

    def __call__(self, arguments, **options):
        self.appels.append((list(arguments), options))
        if len(self.reponses) > 1:
            return self.reponses.pop(0)
        return self.reponses[0] if self.reponses else fini()


def pointer_env(testcase, chemin):
    """`cli.ENV_FILE` est aussi la valeur par défaut figée de `lire_env` : les deux sont remplacés pour la durée de l'essai."""
    for patcher in (mock.patch.object(cli, "ENV_FILE", chemin), mock.patch.object(cli.lire_env, "__defaults__", (chemin,))):
        patcher.start()
        testcase.addCleanup(patcher.stop)


def configuration(**plus):
    return cli.Configuration(projet="essai", ports={"KAFKA_PORT": "1", "MONGO_PORT": "2", "FLINK_PORT": "3"}, mot_de_passe=MOT, **plus)


class Environnement(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env = Path(self._tmp.name) / ".env"
        pointer_env(self, self.env)

    def test_lire_env_ignore_les_commentaires_et_un_fichier_absent_donne_vide(self):
        self.assertEqual(cli.lire_env(self.env), {})
        self.env.write_text("# c\nA=1\n\n B = deux \nsans-egal\n", encoding="utf-8")
        self.assertEqual(cli.lire_env(self.env), {"A": "1", "B": "deux"})

    def test_un_port_libre_est_un_entier_utilisable(self):
        self.assertTrue(1024 <= cli.port_libre() <= 65535)

    def test_l_environnement_porte_le_projet_les_ports_et_le_mot_de_passe(self):
        env = configuration().environnement()
        self.assertEqual((env["COMPOSE_PROJECT_NAME"], env["KAFKA_PORT"], env[mongo.VARIABLE_MOT_DE_PASSE]), ("essai", "1", MOT))
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertNotIn(mongo.VARIABLE_MOT_DE_PASSE, cli.Configuration().environnement(), "sans mot de passe, la variable n'est pas posée")

    def test_les_deux_fichiers_compose_sont_nommes(self):
        commande = cli.commande_compose("up")
        self.assertEqual(commande[:2], ["docker", "compose"])
        self.assertEqual([commande[i + 1] for i, m in enumerate(commande) if m == "-f"], ["docker-compose.yml", "data/streaming/compose.yml"])

    def test_le_mot_de_passe_vient_de_l_environnement_puis_de_env_sinon_il_est_cree_et_garde(self):
        with mock.patch.dict(os.environ, {mongo.VARIABLE_MOT_DE_PASSE: "deja-dans-l-env"}):
            c = cli.Configuration()
            cli.preparer_mot_de_passe(c, ecrire_dans_env=True)
            self.assertEqual(c.mot_de_passe, "deja-dans-l-env")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.env.write_text(f"{mongo.VARIABLE_MOT_DE_PASSE}=dans-le-fichier\n", encoding="utf-8")
            c = cli.Configuration()
            cli.preparer_mot_de_passe(c, ecrire_dans_env=True)
            self.assertEqual(c.mot_de_passe, "dans-le-fichier")
            self.env.write_text("", encoding="utf-8")
            neuf = cli.Configuration()
            cli.preparer_mot_de_passe(neuf, ecrire_dans_env=True)
            self.assertGreaterEqual(len(neuf.mot_de_passe), 24)
            self.assertIn(neuf.mot_de_passe, self.env.read_text(encoding="utf-8"))
            jetable = cli.Configuration()
            self.env.write_text("", encoding="utf-8")
            cli.preparer_mot_de_passe(jetable, ecrire_dans_env=False)
            self.assertEqual(self.env.read_text(encoding="utf-8"), "", "un projet jetable n'écrit rien dans .env")
            self.assertTrue(jetable.mot_de_passe)

    def test_les_valeurs_du_job_portent_l_adresse_de_mongo_sans_la_mettre_en_argument(self):
        self.env.write_text("MONGO_DB=autre\n", encoding="utf-8")
        valeurs = cli.valeurs_du_job(configuration(), "g")
        self.assertEqual((valeurs["MONGO_BASE"], valeurs["GROUPE"], valeurs["SUJET"]), ("autre", "g", "iot.raw"))
        self.assertIn(f"{mongo.UTILISATEUR}:{MOT}@mongo:27017/autre", valeurs["MONGO_URI"])


class Commandes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Le simulateur est un vrai sous-processus : on le lance une fois, avant que `subprocess.run` soit remplacé dans les essais.
        cls.essai = simulateur.Essai(duree="10s")
        cls.lot = simulateur.messages(cls.essai)
        cls.essai_long = simulateur.Essai(duree="3m")  # assez long pour fermer des fenêtres d'une minute
        cls.lot_long = simulateur.messages(cls.essai_long)

    def setUp(self):
        patcher = mock.patch.object(cli.simulateur, "messages", return_value=self.lot)
        patcher.start()
        self.addCleanup(patcher.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env = Path(self._tmp.name) / ".env"
        self.env.write_text("", encoding="utf-8")
        pointer_env(self, self.env)

    def avec(self, faux):
        return mock.patch.object(cli.subprocess, "run", faux)

    def test_executer_rend_le_resultat_et_envoie_l_entree_en_octets(self):
        faux = Faux(fini(0, "ok"))
        with self.avec(faux):
            resultat = cli.executer(configuration(), ["docker", "ps"], entree="texte")
        self.assertEqual(cli.texte(resultat), "ok")
        self.assertEqual(faux.appels[0][1]["input"], b"texte")
        self.assertEqual(cli.texte(fini()), "")

    def test_un_echec_de_docker_est_dit_avec_la_fin_de_l_erreur(self):
        with self.avec(Faux(fini(3, "", "boum"))), self.assertRaisesRegex(cli.ErreurFlux, r"(?s)échec \(3\).*boum"):
            cli.executer(configuration(), ["docker", "ps"])
        with self.avec(Faux(fini(3))):
            self.assertEqual(cli.executer(configuration(), ["docker", "ps"], controle=False).returncode, 3)

    def test_construire_lance_docker_build_sur_l_image_du_prototype(self):
        faux = Faux()
        with self.avec(faux):
            cli.construire(configuration())
        self.assertEqual(faux.appels[0][0][:4], ["docker", "build", "-t", cli.IMAGE])

    def test_demarrer_enchaine_services_sujets_et_preparation_de_mongo(self):
        faux = Faux(fini(), fini(), fini(0, "PRET\n"))
        with self.avec(faux):
            cli.demarrer(configuration())
        verbes = [[m for m in a if m in ("up", "exec")][0] for a, _ in faux.appels]
        self.assertEqual(verbes, ["up", "up", "exec"])
        self.assertIn("kafka-init", faux.appels[1][0])
        self.assertEqual(faux.appels[2][1]["input"], mongo.SCRIPT_PREPARATION.encode() if isinstance(mongo.SCRIPT_PREPARATION, str) else mongo.SCRIPT_PREPARATION)
        for commande, _ in faux.appels:
            self.assertNotIn(MOT, " ".join(commande), "le mot de passe ne passe jamais par un argument")

    def test_demarrer_sans_env_ou_sans_pret_est_refuse(self):
        self.env.unlink()
        with self.assertRaisesRegex(cli.ErreurFlux, ".env. est absent"):
            cli.demarrer(configuration())
        self.env.write_text("", encoding="utf-8")
        with self.avec(Faux(fini(), fini(), fini(0, "autre chose"))), self.assertRaisesRegex(cli.ErreurFlux, "préparation de MongoDB"):
            cli.demarrer(configuration())

    def test_soumettre_envoie_le_sql_rendu_sur_l_entree_standard(self):
        faux = Faux(fini(0, "Job ID: abc"))
        with self.avec(faux):
            cli.soumettre(configuration())
        commande, options = faux.appels[0]
        self.assertIn("/opt/flink/bin/sql-client.sh", commande)
        self.assertIn(MOT, options["input"].decode(), "le mot de passe est dans le SQL rendu (entrée standard)")
        self.assertNotIn(MOT, " ".join(commande))
        self.assertNotIn("{{", options["input"].decode())

    def test_un_refus_de_flink_est_dit_sans_le_mot_de_passe(self):
        with self.avec(Faux(fini(0, f"[ERROR] mongodb://u:{MOT}@mongo"))), self.assertRaises(cli.ErreurFlux) as e:
            cli.soumettre(configuration())
        self.assertIn("Flink a refusé le job", str(e.exception))
        self.assertNotIn(MOT, str(e.exception))
        self.assertIn("***", str(e.exception))
        with self.avec(Faux(fini(2, "", "mauvais"))), self.assertRaises(cli.ErreurFlux):
            cli.soumettre(configuration())

    def test_attendre_le_job_rend_le_premier_en_cours_ou_echoue_au_delai(self):
        jobs = json.dumps({"jobs": [{"name": "a", "state": "FINISHED"}, {"name": "b", "state": "RUNNING"}]})
        with self.avec(Faux(fini(0, jobs))):
            self.assertEqual(cli.attendre_job(configuration())["name"], "b")
            self.assertEqual(len(cli.etat_des_jobs(configuration())), 2)
        attente = json.dumps({"jobs": [{"name": "a", "state": "CREATED"}]})
        with (self.avec(Faux(fini(0, attente))), mock.patch.object(cli.time, "sleep"), mock.patch.object(cli.time, "monotonic", side_effect=[0, 0, 1000])):
            with self.assertRaisesRegex(cli.ErreurFlux, "aucun job Flink"):
                cli.attendre_job(configuration(), delai_s=1)

    def test_produire_ecrit_une_ligne_par_message_et_dit_un_echec_de_kafka(self):
        essai = self.essai
        for code, doit_echouer in ((0, False), (1, True)):
            producteur = mock.MagicMock()
            producteur.stdin = io.BytesIO()
            producteur.stdin.close = lambda: None
            producteur.stderr = io.BytesIO(b"erreur kafka")
            producteur.wait.return_value = code
            with mock.patch.object(cli.subprocess, "Popen", return_value=producteur) as popen, mock.patch.object(cli.time, "sleep") as dormir:
                if doit_echouer:
                    with self.assertRaisesRegex(cli.ErreurFlux, "producteur Kafka a échoué.*erreur kafka"):
                        cli.produire(configuration(), essai, debit=50.0)
                else:
                    envoyes = cli.produire(configuration(), essai, debit=50.0)
                    self.assertEqual(envoyes, len(self.lot))
                    self.assertEqual(producteur.stdin.getvalue().count(b"\n"), envoyes)
                    self.assertEqual(dormir.call_count, envoyes, "un débit borné attend entre deux messages")
            self.assertIn("kafka-console-producer.sh", " ".join(popen.call_args.args[0]))

    def test_les_ressources_sont_triees_et_vides_sans_conteneur(self):
        with self.avec(Faux(fini(0, ""))):
            self.assertEqual(cli.ressources(configuration()), [])
        with self.avec(Faux(fini(0, "id1 id2\n"), fini(0, "b : 2MiB\n\na : 1MiB\n"))):
            self.assertEqual(cli.ressources(configuration()), ["a : 1MiB", "b : 2MiB"])

    def test_lire_et_attendre_les_agregats(self):
        document = {"_id": {"k": 1}}
        with self.avec(Faux(fini(0, "x"))), mock.patch.object(cli.mongo, "lire_documents", return_value=[document]):
            self.assertEqual(cli.lire_agregats(configuration()), [document])
            self.assertEqual(cli.attendre_agregats(configuration(), 1), [document])
        with (self.avec(Faux(fini(0, "x"))), mock.patch.object(cli.mongo, "lire_documents", return_value=[]), mock.patch.object(cli.time, "sleep"),
              mock.patch.object(cli.time, "monotonic", side_effect=[0, 0, 1000])):
            self.assertEqual(cli.attendre_agregats(configuration(), 1, delai_s=1), [], "au délai : ce qui a été lu, pas une erreur")

    def test_controler_et_afficher_disent_conforme_ou_non(self):
        essai = self.essai_long
        cli.simulateur.messages.return_value = self.lot_long
        rapport = cli.controler(configuration(), essai, documents=[])
        sortie = io.StringIO()
        with redirect_stdout(sortie):
            cli.afficher(rapport)
        self.assertFalse(rapport.conforme)
        self.assertIn("NON CONFORME", sortie.getvalue())
        self.assertIn("FENÊTRES MANQUANTES", sortie.getvalue())
        conforme = verifier.Rapport(documents=2, attendus=2, egales=2, ouvertes=0, ecarts=[], manquantes=[], en_trop=[])
        sortie = io.StringIO()
        with redirect_stdout(sortie):
            cli.afficher(conforme)
        self.assertIn("CONFORME : le flux égale le recalcul.", sortie.getvalue())
        with self.avec(Faux(fini(0, "x"))), mock.patch.object(cli.mongo, "lire_documents", return_value=[]):
            self.assertFalse(cli.controler(configuration(), essai).conforme, "sans documents fournis, MongoDB est lu")

    def test_arreter_efface_les_volumes_seulement_sur_demande(self):
        faux = Faux()
        with self.avec(faux):
            cli.arreter(configuration(), volumes=False)
            cli.arreter(configuration(), volumes=True)
        self.assertNotIn("--volumes", faux.appels[0][0])
        self.assertIn("--volumes", faux.appels[1][0])


def arguments(**plus):
    base = {"projet": "essai", "scenario": simulateur.Essai().scenario, "graine": 7, "debut": simulateur.Essai().debut, "duree": "1m", "run_id": "r",
            "anomalie": [], "debit": 0.0, "delai": 5, "garder": False, "volumes": False}
    return argparse.Namespace(**{**base, **plus})


class Entrees(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env = Path(self._tmp.name) / ".env"
        self.env.write_text("KAFKA_PORT=9999\n", encoding="utf-8")
        pointer_env(self, self.env)

    def test_l_essai_reprend_les_arguments(self):
        essai = cli.essai_depuis(arguments(anomalie=["a:b"], graine=9))
        self.assertEqual((essai.graine, essai.duree, essai.anomalies), (9, "1m", ("a:b",)))

    def test_la_configuration_normale_lit_env_et_la_jetable_prend_des_ports_libres(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            normale = cli.configuration_depuis(arguments())
            jetable = cli.configuration_depuis(arguments(), jetable=True)
        self.assertEqual((normale.projet, normale.ports["KAFKA_PORT"], normale.ports["FLINK_PORT"]), ("essai", "9999", "8081"))
        self.assertTrue(jetable.projet.startswith("novaria-flux-"))
        self.assertEqual(len({jetable.ports[k] for k in ("KAFKA_PORT", "MONGO_PORT", "FLINK_PORT")}), 3)

    def test_l_analyseur_connait_toutes_les_commandes(self):
        analyseur = cli.construire_analyseur()
        for commande in ("build", "up", "job", "produire", "verifier", "demo", "down"):
            self.assertEqual(analyseur.parse_args([commande]).commande, commande)
        self.assertTrue(analyseur.parse_args(["down", "--volumes"]).volumes)
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            analyseur.parse_args([])


class Main(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env = Path(self._tmp.name) / ".env"
        self.env.write_text(f"{mongo.VARIABLE_MOT_DE_PASSE}={MOT}\n", encoding="utf-8")
        pointer_env(self, self.env)
        self.etapes = {nom: mock.patch.object(cli, nom, return_value=None) for nom in ("construire", "demarrer", "soumettre", "arreter")}
        self.faux = {nom: p.start() for nom, p in self.etapes.items()}
        for p in self.etapes.values():
            self.addCleanup(p.stop)

    def lancer(self, *argv):
        sortie, erreur = io.StringIO(), io.StringIO()
        with redirect_stdout(sortie), redirect_stderr(erreur), mock.patch.dict(os.environ, {}, clear=True):
            code = cli.main(list(argv))
        return code, sortie.getvalue(), erreur.getvalue()

    def test_build_up_down_job_produire_verifier(self):
        self.assertEqual(self.lancer("build")[0], 0)
        self.faux["construire"].assert_called_once()
        code, sortie, _ = self.lancer("up")
        self.assertEqual(code, 0)
        self.assertIn("Prêt : Flink", sortie)
        self.lancer("down", "--volumes")
        self.assertTrue(self.faux["arreter"].call_args.args[1])
        with mock.patch.object(cli, "attendre_job", return_value={"name": "mon-job"}):
            code, sortie, _ = self.lancer("job")
        self.assertIn("Job envoyé : mon-job", sortie)
        with mock.patch.object(cli, "produire", return_value=144):
            self.assertIn("144 messages publiés", self.lancer("produire", "--duree", "1m")[1])
        rapport = verifier.Rapport(documents=1, attendus=1, egales=1, ouvertes=0, ecarts=[], manquantes=[], en_trop=[])
        with mock.patch.object(cli, "controler", return_value=rapport):
            self.assertEqual(self.lancer("verifier")[0], 0)
        pire = verifier.Rapport(documents=0, attendus=1, egales=0, ouvertes=0, ecarts=[], manquantes=["x"], en_trop=[])
        with mock.patch.object(cli, "controler", return_value=pire):
            self.assertEqual(self.lancer("verifier")[0], 1)

    def test_une_erreur_attendue_donne_le_code_1_et_un_message(self):
        self.faux["demarrer"].side_effect = cli.ErreurFlux("Docker absent")
        code, _, erreur = self.lancer("up")
        self.assertEqual(code, 1)
        self.assertIn("ERREUR : Docker absent", erreur)

    def test_la_demo_reussie_demonte_le_projet_et_une_demo_en_echec_aussi(self):
        rapport = verifier.Rapport(documents=1, attendus=1, egales=1, ouvertes=0, ecarts=[], manquantes=[], en_trop=[])
        document = {"_id": {"k": 1}, "valeur": 2}
        with (mock.patch.object(cli, "attendre_job", return_value={"name": "j", "state": "RUNNING"}), mock.patch.object(cli, "produire", return_value=10),
              mock.patch.object(cli, "attendre_agregats", return_value=[document]), mock.patch.object(cli, "ressources", return_value=["a : 1MiB"]),
              mock.patch.object(cli, "controler", return_value=rapport)):
            code, sortie, _ = self.lancer("demo", "--duree", "1m")
        self.assertEqual(code, 0)
        self.assertIn("exemple de document", sortie)
        self.assertIn("mémoire : a : 1MiB", sortie)
        self.assertIn("supprimé", sortie)
        self.assertTrue(self.faux["arreter"].call_args.kwargs["volumes"])
        self.faux["arreter"].reset_mock()
        self.faux["demarrer"].side_effect = cli.ErreurFlux("Kafka ne démarre pas")
        code, _, erreur = self.lancer("demo", "--duree", "1m")
        self.assertEqual(code, 1)
        self.assertIn("ÉCHEC : Kafka ne démarre pas", erreur)
        self.faux["arreter"].assert_called_once()
        self.faux["arreter"].reset_mock()
        self.lancer("demo", "--duree", "1m", "--garder")
        self.faux["arreter"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
