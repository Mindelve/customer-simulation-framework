import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from customer_simulation import analysis, runner

DEMO = runner.ROOT / "experiments/demo/experiment.yaml"


class OrchestratorTests(unittest.TestCase):
    def test_states_and_failures(self):
        config, schema, jobs = runner.plan(DEMO)
        self.assertEqual(len(jobs), 6)
        self.assertEqual(len({j["instructions"] for j in jobs}), 6)
        self.assertEqual(len({j["prompt"] for j in jobs}), 1)
        states = []
        config["concurrency"] = 1
        with TemporaryDirectory() as work, patch.object(runner, "ROOT", Path(work)), \
                patch.object(runner.codex, "check_login"), patch.object(runner.codex, "execute") as cli:
            cli.side_effect = [("a", "non-json"), ("b", "{}"), subprocess.TimeoutExpired("codex", 120),
                               subprocess.CalledProcessError(1, ["codex", "segreto"])]
            directory, rows = runner.run(config, schema, jobs[:4],
                                          lambda d, name, state: states.append(state))
            self.assertIn("pending", states[0].values())
            self.assertIn("running", states[0].values())
            self.assertEqual(set(states[-1].values()), {"failed"})
            self.assertEqual(rows[0]["raw"], "non-json")
            self.assertEqual(rows[1]["raw"], "{}")
            self.assertIn("Timeout", rows[2]["error"])
            self.assertNotIn("segreto", rows[3]["error"])
            self.assertEqual(json.loads((directory / "status.json").read_text()), states[-1])

    def test_cancel_before_start(self):
        config, schema, jobs = runner.plan(DEMO)
        cancelled = runner.Event()
        cancelled.set()
        with TemporaryDirectory() as work, patch.object(runner.codex, "execute") as cli:
            (Path(work) / "responses").mkdir()
            row = runner.simulate(Path(work), config, schema, jobs[0], cancelled)
            cli.assert_not_called()
            self.assertEqual(row["status"], "failed")
            self.assertIn("Interrotto", row["error"])


class MetricsTests(unittest.TestCase):
    def test_denominators(self):
        rows = [{"status": "completed", "structured": {"attention": True, "trust": 4}},
                {"status": "completed", "structured": {"attention": False, "trust": None}},
                {"status": "failed", "structured": None}]
        metrics = analysis.summarize(rows)
        self.assertEqual(metrics["attention"], dict(n=2, yes=1, rate=0.5))
        self.assertEqual(metrics["scores"]["trust"], dict(n=1, mean=4))
        self.assertEqual(metrics["scores"]["relevance"], dict(n=0, mean=None))
        self.assertEqual(metrics["failed"], 1)
        self.assertIsNone(analysis.summarize(rows[-1:])["attention"]["rate"])


class ProviderSetupTests(unittest.TestCase):
    def test_claude_prefers_explicit_path_then_path_then_vscode(self):
        claude = runner.claude
        with TemporaryDirectory() as work, patch.object(claude.sys, "platform", "win32"), \
                patch.object(Path, "home", return_value=Path(work)), \
                patch.dict(claude.os.environ, {}, clear=True), patch.object(claude, "which") as which:
            extension = Path(work) / ".vscode/extensions/anthropic.claude-code-2.1.357-win32-x64"
            binary = extension / "resources/native-binary/claude.exe"
            binary.parent.mkdir(parents=True)
            binary.touch()
            which.return_value = "path-cli"
            with patch.dict(claude.os.environ, {"CLAUDE_EXE": "custom-cli"}):
                self.assertEqual(claude.executable(), "custom-cli")
                which.assert_not_called()
            self.assertEqual(claude.executable(), "path-cli")
            which.return_value = None
            self.assertEqual(claude.executable(), str(binary))
            binary.unlink()
            with self.assertRaisesRegex(RuntimeError, "CLI Claude non trovata"):
                claude.check_login()

    def test_codex_prefers_path_then_vscode(self):
        codex = runner.codex
        with TemporaryDirectory() as work, patch.object(codex.sys, "platform", "win32"), \
                patch.object(Path, "home", return_value=Path(work)), patch.object(codex, "which") as which:
            extension = Path(work) / ".vscode/extensions/openai.chatgpt-26.1218.51550-win32-x64"
            binary = extension / "bin/windows-x86_64/codex.exe"
            binary.parent.mkdir(parents=True)
            binary.touch()
            which.return_value = "path-cli"
            self.assertEqual(codex.executable(), "path-cli")
            which.return_value = None
            self.assertEqual(codex.executable(), str(binary))
            binary.unlink()
            with self.assertRaisesRegex(RuntimeError, "CLI Codex non trovata"):
                codex.check_login()

    def test_codex_uses_existing_windows_configuration_without_overriding_home(self):
        codex = runner.codex
        with TemporaryDirectory() as work, patch.object(codex.sys, "platform", "win32"), \
                patch.dict(codex.os.environ, {"USERPROFILE": work}, clear=True):
            self.assertNotIn("CODEX_HOME", codex.environment())
            home = Path(work) / ".codex"
            home.mkdir()
            self.assertEqual(codex.environment()["CODEX_HOME"], str(home))
            with patch.dict(codex.os.environ, {"HOME": "custom-home"}):
                self.assertNotIn("CODEX_HOME", codex.environment())
            with patch.dict(codex.os.environ, {"CODEX_HOME": "custom-codex-home"}):
                self.assertEqual(codex.environment()["CODEX_HOME"], "custom-codex-home")


class PlanTests(unittest.TestCase):
    def test_variants(self):
        path = DEMO.with_name("ab.yaml")
        config, schema, jobs = runner.plan(path, repetitions=2)
        self.assertEqual(len({runner.job_id(job) for job in jobs}), 4 * len(config["profiles"]))
        a, b = [j for j in jobs if j["customer"] == "marco_rinaldi" and j["repetition"] == 1]
        self.assertEqual(a["instructions"], b["instructions"])
        self.assertNotEqual(a["prompt"], b["prompt"])
        self.assertNotIn("senza installare", a["prompt"])
        self.assertNotIn("Ancora a ricopiare", b["prompt"])

    def test_invalid_settings(self):
        for bad in [dict(profiles=[]), dict(model="auto"), dict(repetitions=0),
                    dict(concurrency=True), dict(variants={"A": "../outside.md"}),
                    dict(analysis={"provider": "unknown"}), dict(api_key="unexpected")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                runner.plan(DEMO, **bad)

    def test_discover_new_profile(self):
        with TemporaryDirectory() as work, patch.object(runner, "ROOT", Path(work)):
            from shutil import copytree
            for folder in ("scenarios", "protocols"):
                copytree(DEMO.parents[2] / folder, Path(work) / folder)
            profiles = Path(work) / "profiles"
            profiles.mkdir()
            (profiles / "new_person.md").write_text("Un nuovo cliente")
            _, _, jobs = runner.plan(DEMO, profiles="all")
            self.assertEqual([j["customer"] for j in jobs], ["new_person"])


class OfflineWorkflowTests(unittest.TestCase):
    def test_saved_panel_and_repeat_analysis(self):
        config, schema, jobs = runner.plan(DEMO.with_name("ab.yaml"), profiles=["marco_rinaldi"])
        response = dict.fromkeys(analysis.SCORES)
        response.update(first_reaction="Scorro oltre", attention=False, next_action="ignore",
                        objections=[], positive_signals=[], negative_signals=[], customer_feedback=None)
        with TemporaryDirectory() as work, patch.object(runner, "ROOT", Path(work)), \
                patch.object(runner.codex, "check_login"), patch.object(runner.codex, "execute") as cli:
            cli.side_effect = [("1", json.dumps(response)), ("2", json.dumps(response)),
                               ("3", "Primo report"), ("4", "Secondo report")]
            directory, rows = runner.run(config, schema, jobs)
            self.assertEqual([row["status"] for row in rows], ["completed"] * 2)
            files = list((directory / "responses").glob("*.json"))
            before = [p.read_bytes() for p in files]
            metrics = analysis.analyze(directory)
            self.assertEqual(cli.call_count, 2)
            self.assertEqual(metrics["by_variant"]["B"]["next_action"], {"ignore": 1})
            for _ in range(2):
                self.assertEqual(metrics, analysis.analyze(directory, qualitative=True))
            self.assertEqual(cli.call_count, 4)
            self.assertEqual(len(list((directory / "analysis").glob("*.md"))), 2)
            self.assertEqual(before, [p.read_bytes() for p in files])
            runner.save(directory / "status.json", {runner.job_id(jobs[0]): "running"})
            with self.assertRaises(ValueError):
                analysis.analyze(directory, qualitative=True)
            self.assertEqual(cli.call_count, 4)

    def test_login_refuses_api(self):
        with patch.object(subprocess, "run") as call, \
                patch.object(runner.codex, "executable", return_value="codex"), \
                patch.object(runner.claude, "executable", return_value="claude"):
            call.return_value = subprocess.CompletedProcess([], 0, stdout="API key", stderr="")
            with self.assertRaises(RuntimeError):
                runner.codex.check_login()
            call.return_value.stdout = '{"loggedIn":true,"authMethod":"api_key"}'
            with self.assertRaises(RuntimeError):
                runner.claude.check_login()
