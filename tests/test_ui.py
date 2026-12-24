import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from shutil import copytree
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from customer_simulation import analysis, runner
from ui.server import Handler, catalog, save_source
from ui.simulation import Simulation, archive


class UiTests(unittest.TestCase):
    def setUp(self):
        self.catalog = catalog()
        name = "demo/single.yaml"
        self.data = dict(self.catalog["presets"][name], preset=name, report=False,
                         variants={"A": {"source": "demo/variant_a.md"}})
        self.ui = Simulation()

    def test_preview(self):
        preview = self.ui.preview(self.data, self.catalog)
        job = preview["jobs"][0]
        self.assertEqual(runner.job_id(job), "marco_rinaldi_A_1")
        self.assertEqual(job["prompt"], runner.plan(runner.ROOT / "experiments/demo/single.yaml")[2][0]["prompt"])
        # The dashboard reads scenario and material back from this exact layout.
        self.assertEqual(job["prompt"], f"Scenario\n{self.catalog['scenarios'][self.data['scenario']]}"
                         f"\nProtocollo\n{self.catalog['protocols'][self.data['protocol']]}"
                         f"\nMateriale\n{self.catalog['materials']['demo/variant_a.md']}")
        self.assertIn(self.catalog["profiles"]["marco_rinaldi"], job["instructions"])
        self.data["variants"]["A"] = {"text": "Testo <b>originale</b>"}
        new = self.ui.preview(self.data, self.catalog)["jobs"][0]
        self.assertEqual(job["instructions"], new["instructions"])
        self.assertTrue(new["prompt"].endswith("Testo <b>originale</b>"))

    def test_validation(self):
        for changes in (dict(name="../outside"), dict(profiles=["../README"]),
                        dict(variants={"A": {"source": "../README.md"}}),
                        dict(provider="shell"), dict(model="auto"), dict(concurrency=False)):
            with self.subTest(changes=changes), self.assertRaises((KeyError, ValueError)):
                self.ui.preview(self.data | changes, self.catalog)

    def test_save_sources(self):
        def save(kind, name, text, previous=None):
            save_source(dict(kind=kind, name=name, text=text, previous=previous), files)

        with TemporaryDirectory() as work, patch("ui.server.ROOT", Path(work).resolve()):
            root = Path(work).resolve()
            (root / "scenarios").mkdir()
            (root / "experiments/demo").mkdir(parents=True)
            files = {"scenarios": {}, "materials": {}, "profiles": {}}
            (root / "profiles").mkdir()
            save("scenarios", "email", "Apri la posta.\nÈ tardi.")
            save("materials", "demo/nuovo.md", "Testo")
            scenario = root / "scenarios/email.md"
            self.assertEqual(scenario.read_bytes().decode("utf-8"), "Apri la posta.\nÈ tardi.")
            files["scenarios"]["email"] = "Apri la posta.\nÈ tardi."
            save("scenarios", "email", "Aggiornato", files["scenarios"]["email"])
            for args in (("scenarios", "email", "Sovrascritto"), ("scenarios", "email", "Conflitto", "vecchio"),
                         ("scenarios", "../fuori", "x"), ("materials", "../fuori.md", "x"),
                         ("materials", "../scenarios/email.md", "x", "Aggiornato"),
                         ("materials", "demo/single.yaml", "x"), ("materials", "assente/a.md", "x"),
                         ("protocols", "marco", "x"), ("scenarios", "vuoto", " "),
                         ("profiles", "vuoto", " "), ("profiles", "con", "x"),
                         ("profiles", "../fuori", "x"), ("profiles", "anna.md", "x"),
                         ("profiles", "assente", "x", "vecchio"), ("profiles", "a" * 81, "x")):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    save(*args)
            self.assertEqual(scenario.read_text(encoding="utf-8"), "Aggiornato")
            self.assertEqual({p.name for p in root.rglob("*") if p.is_file()}, {"email.md", "nuovo.md"})

    def test_profile_library_and_independent_previews(self):
        source = runner.ROOT
        with TemporaryDirectory() as work, patch("ui.server.ROOT", Path(work).resolve()), \
                patch.object(runner, "ROOT", Path(work).resolve()):
            root = runner.ROOT
            for folder in ("profiles", "experiments", "protocols", "prompts", "scenarios"):
                copytree(source / folder, root / folder)
            preset = root / "experiments/demo/all.yaml"
            preset.write_text((root / "experiments/demo/single.yaml").read_text(encoding="utf-8")
                              .replace("[marco_rinaldi]", "all"), encoding="utf-8")
            text = "# Lia, fioraia\n\n### Abitudini\nLegge tra un ordine e l’altro.\n"
            data = dict(kind="profiles", name="lia", text=text, previous=None)
            save_source(data, catalog())
            created = catalog()
            self.assertEqual(created["profiles"]["lia"], text)
            self.assertNotIn("lia", created["presets"]["demo/experiment.yaml"]["profiles"])
            self.assertIn("lia", created["presets"]["demo/all.yaml"]["profiles"])
            for changes in ({}, {"name": "LIA"}, {"previous": "vecchio"}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    save_source(data | changes, created)
            panel = self.data | {"profiles": ["lia", "marco_rinaldi"]}
            before = self.ui.preview(panel, created)["jobs"]
            save_source(data | {"name": "copia_lia"}, created)
            updated = text.replace("Lia,", "Elisa,")
            save_source(data | {"text": updated, "previous": text}, catalog())
            latest = catalog()
            self.assertEqual(latest["profiles"]["copia_lia"], text)
            self.assertEqual(latest["profiles"]["lia"], updated)
            after = self.ui.preview(panel, latest)["jobs"]
            self.assertEqual(before[0]["instructions"], created["customerPrefix"] + text)
            self.assertEqual(after[0]["instructions"], latest["customerPrefix"] + updated)
            self.assertEqual(before[1], after[1])
            self.assertEqual([runner.job_id(j) for j in after], ["lia_A_1", "marco_rinaldi_A_1"])
            self.assertFalse((root / "results").exists())

    def wait_done(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            run = self.ui.snapshot()
            if run["phase"] in ("finished", "error"):
                return run
            time.sleep(.02)
        self.fail("Worker ancora in esecuzione")

    def test_progress_duplicate_and_failure(self):
        entered, release = Event(), Event()

        def respond(*args):
            entered.set()
            release.wait(3)
            return "one", "risposta non valida riservata"

        plan = self.ui.preview(self.data, self.catalog)
        with TemporaryDirectory() as work, patch.object(runner, "ROOT", Path(work)), \
                patch.object(runner.codex, "check_login"), patch.object(runner.codex, "execute", respond), \
                self.assertLogs("ui.simulation", level="INFO") as logs:
            self.ui.start(plan["ticket"])
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.ui.snapshot()["jobs"][0]["status"], "running")
                with self.assertRaises(ValueError):
                    self.ui.start(plan["ticket"])
            finally:
                release.set()
            run = self.wait_done()
            self.assertEqual(run["metrics"]["failed"], 1)
            self.assertEqual(run["jobs"][0]["raw"], "risposta non valida riservata")
            self.assertTrue(run["jobs"][0]["error"])
            with self.assertRaises(ValueError):
                self.ui.start(plan["ticket"])
        output = "\n".join(logs.output)
        self.assertIn("marco_rinaldi_A_1 avviata", output)
        self.assertIn("marco_rinaldi_A_1 fallita", output)
        self.assertIn("0 completate, 1 fallite", output)
        self.assertNotIn("risposta non valida riservata", output)

    def test_login_error(self):
        plan = self.ui.preview(self.data, self.catalog)
        with patch.object(runner.codex, "check_login", side_effect=RuntimeError("Login mancante")), \
                self.assertLogs("ui.simulation", level="ERROR") as logs:
            self.ui.start(plan["ticket"])
            self.assertEqual(self.wait_done()["error"], "Login mancante")
        self.assertIn("Login mancante", "\n".join(logs.output))

    def test_cli_error_logs_exit_code_without_command_or_output(self):
        plan = self.ui.preview(self.data, self.catalog)
        error = subprocess.CalledProcessError(7, ["codex", "argomento riservato"], stderr="output riservato")
        with patch.object(runner.codex, "check_login", side_effect=error), \
                self.assertLogs("ui.simulation", level="ERROR") as logs:
            self.ui.start(plan["ticket"])
            self.assertIn("Consulta il terminale", self.wait_done()["error"])
        output = "\n".join(logs.output)
        self.assertIn("codice di uscita CLI 7", output)
        self.assertNotIn("riservato", output)

    def test_analysis_and_read_only_archive(self):
        response = dict.fromkeys(analysis.SCORES)
        response.update(first_reaction="Passo oltre", attention=False, next_action="ignore",
                        objections=[], positive_signals=[], negative_signals=[], customer_feedback=None)
        plan = self.ui.preview(self.data | {"report": True}, self.catalog)
        with TemporaryDirectory() as work, patch.object(runner, "ROOT", Path(work)), \
                patch("ui.simulation.ROOT", Path(work)), patch.object(runner.codex, "check_login"), \
                patch.object(runner.codex, "execute") as execute:
            execute.side_effect = [("1", json.dumps(response)), ("2", "Report di prova")]
            self.ui.start(plan["ticket"])
            run = self.wait_done()
            self.assertEqual(run["phase"], "finished")
            self.assertEqual(run["metrics"]["next_action"], {"ignore": 1})
            self.assertIsNone(run["metrics"]["scores"]["trust"]["mean"])
            self.assertIn("Report di prova", next(iter(run["reports"].values())))
            path = Path(work) / "results" / run["directory"]
            material = path / run["config"]["variants"]["A"]
            self.assertEqual(material.read_text(encoding="utf-8"), self.catalog["materials"]["demo/variant_a.md"])
            self.assertEqual(archive(path.name)["reports"], run["reports"])
            # Legacy runs can lack status and metrics. Reading them must leave them intact.
            (path / "status.json").unlink()
            (path / "analysis/metrics.json").unlink()
            before = {p: p.read_bytes() for p in path.rglob("*") if p.is_file()}
            self.assertEqual(archive(path.name)["metrics"], run["metrics"])
            self.assertEqual(before, {p: p.read_bytes() for p in path.rglob("*") if p.is_file()})
            self.assertEqual(execute.call_count, 2)

    @patch.object(Handler, "log_message")
    def test_http_boundaries(self, _log):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.simulation = self.ui
            url = f"http://127.0.0.1:{server.server_port}"
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                with urlopen(url) as page:
                    self.assertIn(b"Simula", page.read())
                for path in ("/server.py", "/../README.md", "/api/history/..", "/results/"):
                    with self.assertRaises(HTTPError) as err:
                        urlopen(url + path)
                    err.exception.close()
                    self.assertEqual(err.exception.code, 404)
                for headers in ({"Host": "example.org"}, {"Origin": "https://example.org"}, {}):
                    with self.assertRaises(HTTPError) as err:
                        urlopen(Request(url + "/api/start", b"{}", headers))
                    err.exception.close()
                    self.assertEqual(err.exception.code, 403)
                headers = {"Content-Type": "application/json", "Origin": url}
                with urlopen(Request(url + "/api/preview", json.dumps(self.data).encode(), headers)) as result:
                    self.assertEqual(len(json.load(result)["jobs"]), 1)
                self.assertIsNone(self.ui.snapshot())
                _log.reset_mock()
                with urlopen(url + "/api/current") as result:
                    self.assertIsNone(json.load(result))
                _log.assert_not_called()
            finally:
                server.shutdown()
                thread.join()
