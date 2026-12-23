import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from customer_simulation import analysis, runner
from ui.server import Handler, catalog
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
            return "one", "formato errato"

        plan = self.ui.preview(self.data, self.catalog)
        with TemporaryDirectory() as work, patch.object(runner, "ROOT", Path(work)), \
                patch.object(runner.codex, "check_login"), patch.object(runner.codex, "execute", respond):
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
            self.assertEqual(run["jobs"][0]["raw"], "formato errato")
            self.assertTrue(run["jobs"][0]["error"])
            with self.assertRaises(ValueError):
                self.ui.start(plan["ticket"])

    def test_login_error(self):
        plan = self.ui.preview(self.data, self.catalog)
        with patch.object(runner.codex, "check_login", side_effect=RuntimeError("Login mancante")):
            self.ui.start(plan["ticket"])
            self.assertEqual(self.wait_done()["error"], "Login mancante")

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
            finally:
                server.shutdown()
                thread.join()
