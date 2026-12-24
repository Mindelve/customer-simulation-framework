from base64 import b64encode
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

import yaml

from customer_simulation import analysis, runner
from ui.server import Handler, catalog, save_image, save_simulation, save_source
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

    def simulation_workspace(self):
        work = self.enterContext(TemporaryDirectory())
        root = Path(work).resolve()
        for folder in ("profiles", "experiments", "protocols", "prompts", "scenarios"):
            copytree(runner.ROOT / folder, root / folder)
        self.enterContext(patch("ui.server.ROOT", root))
        self.enterContext(patch("ui.simulation.ROOT", root))
        self.enterContext(patch.object(runner, "ROOT", root))
        return root / "experiments"

    def test_save_reopen_duplicate_and_update_simulation(self):
        base = self.simulation_workspace()
        source = base / self.data["preset"]
        before = source.read_bytes()
        data = self.data | dict(name="turni_ab", revision=self.catalog["revisions"][self.data["preset"]],
                                update=False, repetitions=2, report=True,
                                variants={"A": {"source": "demo/variant_a.md"},
                                          "B": {"source": "demo/variant_b.md"}})
        key = save_simulation(data, catalog())
        self.assertEqual(key, "turni_ab.yaml")
        saved = catalog()
        config, _, jobs, _ = runner.plan(base / key)
        self.assertEqual(config, saved["presets"][key])
        self.assertTrue(config["analysis"]["enabled"])
        self.assertEqual([runner.job_id(j) for j in jobs],
                         [f"marco_rinaldi_{v}_{i}" for v in "AB" for i in [1, 2]])
        self.assertEqual([j["prompt"] for j in jobs],
                         [j["prompt"] for j in self.ui.preview(data, saved)["jobs"]])
        edit = data | dict(preset=key, revision=saved["revisions"][key], update=True, repetitions=1)
        self.assertEqual(save_simulation(edit, saved), key)
        with self.assertRaisesRegex(ValueError, "cambiata"):
            save_simulation(edit, catalog())
        fresh = catalog()
        copy = edit | dict(update=False, revision=fresh["revisions"][key], name="turni_copia", report=False)
        save_simulation(copy, fresh)
        configs = catalog()["presets"]
        self.assertEqual(configs[key]["repetitions"], 1)
        self.assertTrue(configs[key]["analysis"]["enabled"])
        self.assertFalse(configs["turni_copia.yaml"]["analysis"]["enabled"])
        self.assertEqual(source.read_bytes(), before)
        self.assertFalse((base.parent / "results").exists())
        self.assertIsNone(self.ui.snapshot())

    def test_upload_preview_and_save_image(self):
        base = self.simulation_workspace()
        png = b"\x89PNG\r\n\x1a\nprova"
        data = b64encode(png).decode()
        save_image(dict(name="demo/post.png", data=data))
        save_image(dict(name="demo/post.png", data=data))
        other = b64encode(png + b"altra").decode()
        for name, content in (("demo/post.png", other), ("demo/x.png", b64encode(b"<svg>").decode()),
                              ("../fuori.png", data), ("demo/x.svg", data), ("assente/x.png", data),
                              ("demo/con.png", data), ("demo/x.png", "non base64")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                save_image(dict(name=name, data=content))
        self.assertEqual((base / "demo/post.png").read_bytes(), png)
        self.assertFalse((base / "demo/x.png").exists())
        files = catalog()
        self.assertIn("demo/post.png", files["images"])
        variants = {"A": {"text": "", "image": "demo/post.png"},
                    "B": {"source": "demo/variant_a.md", "image": "demo/post.png"}}
        data = self.data | dict(variants=variants, name="con_immagini", update=False,
                                revision=files["revisions"][self.data["preset"]])
        preview = self.ui.preview(data, files)
        self.assertEqual(self.ui.images, {preview["jobs"][0]["attachment"]: png})
        self.assertTrue(preview["jobs"][0]["prompt"].endswith("Materiale\n[Immagine allegata]"))
        key = save_simulation(data, files)
        saved = catalog()["presets"][key]["variants"]
        self.assertEqual(saved, {"A": "demo/post.png", "B": ["demo/variant_a.md", "demo/post.png"]})
        for bad in ({"text": "Non salvato", "image": "demo/post.png"}, {"image": "../fuori.png"}, {}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                save_simulation(data | dict(name="altra", variants={"A": bad}), files)

    def test_simulation_save_validation_and_local_paths(self):
        base = self.simulation_workspace()
        key = self.data["preset"]
        source = base / key
        source.write_text(source.read_text(encoding="utf-8").replace("[marco_rinaldi]", "all"), encoding="utf-8")
        (base / "outside.md").write_text("Materiale esterno alla demo", encoding="utf-8")
        files = catalog()
        edit = self.data | dict(update=True, revision=files["revisions"][key],
                                profiles=files["presets"][key]["profiles"], concurrency=3)
        save_simulation(edit, files)
        updated = yaml.safe_load(source.read_text(encoding="utf-8"))
        self.assertEqual(updated["variants"], {"A": "variant_a.md"})
        self.assertEqual(updated["profiles"], "all")
        files = catalog()
        edit["revision"] = files["revisions"][key]
        original = {p: p.read_bytes() for p in base.rglob("*") if p.is_file()}
        for changes in (dict(update=False), dict(update=False, name="../escape"),
                        dict(update=False, name="NUL"), dict(preset="../other.yaml"),
                        dict(name="altro"), dict(variants={"B": {"source": "outside.md"}}),
                        dict(variants={"A": {"text": "Senza file"}}), dict(variants={}),
                        dict(variants={"A": {"source": "../README.md"}}),
                        dict(repetitions=0), dict(repetitions=10**9), dict(model="auto"),
                        dict(profiles=[]), dict(revision="vecchia")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                save_simulation(edit | changes, files)
        self.assertEqual(original, {p: p.read_bytes() for p in base.rglob("*") if p.is_file()})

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
        self.simulation_workspace()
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
                data = self.data | dict(name="prova_http", update=False,
                                        revision=self.catalog["revisions"][self.data["preset"]])
                with urlopen(Request(url + "/api/simulations", json.dumps(data).encode(), headers)) as result:
                    self.assertEqual(json.load(result)["preset"], "prova_http.yaml")
                with urlopen(url + "/api/catalog") as result:
                    self.assertIn("prova_http.yaml", json.load(result)["presets"])
                png = b"\x89PNG\r\n\x1a\nprova"
                upload = json.dumps(dict(name="demo/http.png", data=b64encode(png).decode())).encode()
                with urlopen(Request(url + "/api/images", upload, headers)) as result:
                    self.assertEqual(json.load(result)["name"], "demo/http.png")
                with urlopen(url + "/api/images/library/demo/http.png") as result:
                    self.assertEqual(result.headers["Content-Type"], "image/png")
                    self.assertEqual(result.read(), png)
                (runner.ROOT / "fuori.png").write_bytes(png)
                absolute = (runner.ROOT / "fuori.png").as_posix()
                for path in ("library/../README.md", "library/demo/single.yaml", "library/" + absolute,
                             "library/demo/..%2Fdemo/http.png", "plan/assente.png", "results/../x.png"):
                    with self.subTest(path=path), self.assertRaises(HTTPError) as err:
                        urlopen(url + "/api/images/" + path)
                    err.exception.close()
                    self.assertEqual(err.exception.code, 404)
                self.assertIsNone(self.ui.snapshot())
                _log.reset_mock()
                with urlopen(url + "/api/current") as result:
                    self.assertIsNone(json.load(result))
                _log.assert_not_called()
            finally:
                server.shutdown()
                thread.join()
