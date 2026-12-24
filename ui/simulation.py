"""Bridge between the local HTTP UI and the framework's offline plan and runner."""

import json
import logging
from secrets import token_hex
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Lock, Thread

import yaml

from customer_simulation import runner, analysis
from customer_simulation.context import ROOT, read
from .diagnostics import exception_details


logger = logging.getLogger(__name__)


def local_file(path):
    return path.is_file() and path.resolve() == path


def history():
    base = ROOT / "results"
    if not base.is_dir():
        return []
    runs = []
    for path in base.iterdir():
        config = path / "experiment.yaml"
        if not local_file(config):
            continue
        try:
            data = yaml.safe_load(read(config))
            runs.append(dict(directory=path.name, name=data["name"], model=data["model"],
                             modified=config.stat().st_mtime,
                             report=any(local_file(f) for f in (path / "analysis").glob("report_*.md"))))
        except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError):
            continue
    return sorted(runs, key=lambda x: x["modified"], reverse=True)


def reports(directory):
    return {p.name: read(p) for p in sorted((directory / "analysis").glob("report_*.md"), reverse=True)
            if local_file(p)}


def archive(name):
    if name not in {r["directory"] for r in history()}:
        raise ValueError("Simulazione non trovata")
    path = ROOT / "results" / name
    config = yaml.safe_load(read(path / "experiment.yaml"))
    rows = [json.loads(read(p)) for p in sorted((path / "responses").glob("*.json")) if local_file(p)]
    if not rows:
        raise ValueError("Nessuna risposta salvata")
    status = path / "status.json"
    st = json.loads(read(status)) if local_file(status) else None
    complete = st is None or st == {runner.job_id(r): r["status"] for r in rows}
    config["profiles"] = list(dict.fromkeys(r["customer"] for r in rows))
    config["variants"] = {r["variant"]: config["variants"][r["variant"]] for r in rows}
    config.setdefault("repetitions", max(r["repetition"] for r in rows))
    metrics = path / "analysis/metrics.json"
    saved = reports(path)
    return dict(directory=name, config=config, jobs=rows, reports=saved,
                phase="finished" if complete else "incomplete",
                analysis="Report disponibile" if saved else "Metriche disponibili",
                metrics=json.loads(read(metrics)) if complete and local_file(metrics)
                else analysis.calculate_metrics(rows))


def prepare(data, catalog):
    preset = catalog["presets"][data["preset"]]
    config = preset | {k: data[k] for k in ("name", "profiles", "scenario", "protocol",
                                            "concurrency", "provider", "model")}
    if not isinstance(config["profiles"], list) or not set(config["profiles"]) <= catalog["profiles"].keys():
        raise ValueError("Selezione dei profili non valida")
    for field in ("scenario", "protocol"):
        if config[field] not in catalog[field + "s"]:
            raise ValueError("Scenario o protocollo non disponibile")
    analyst = preset.get("analysis", {}) | {"enabled": data["report"]}
    config["analysis"] = analyst
    # Staging only. The runner composes each prompt before this directory disappears.
    with TemporaryDirectory() as work:
        path = Path(work) / "experiment.yaml"
        config["variants"] = {}
        materials = {}
        for i, key in enumerate(preset["variants"]):
            item = data["variants"][key]
            text = catalog["materials"][item["source"]] if item.get("source") else item["text"]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Inserisci un testo per ogni variante")
            name = f"material_{i+1}.txt"
            (path.parent / name).write_text(text, encoding="utf-8", newline="")
            config["variants"][key] = name
            materials[name] = text
        path.write_text(yaml.safe_dump(config), encoding="utf-8")
        return (*runner.plan(path), materials)


class Simulation:
    def __init__(self):
        self.lock = Lock()
        self.pending = None
        self.current = None

    def preview(self, data, catalog):
        plan = prepare(data, catalog)
        config, _, jobs, _ = plan
        ticket = token_hex(16)
        with self.lock:
            self.pending = ticket, plan
        return dict(ticket=ticket, config=config, jobs=[dict(j, status="pending") for j in jobs],
                    phase="pending")

    def start(self, ticket):
        with self.lock:
            if self.current and self.current["phase"] in ("running", "analyzing"):
                raise ValueError("Simulazione già in corso")
            if not self.pending or ticket != self.pending[0]:
                raise ValueError("Anteprima scaduta o già avviata. Ricontrolla il piano.")
            _, plan = self.pending
            self.pending = None
            self.current = dict(config=plan[0], jobs=[dict(j, status="pending") for j in plan[2]],
                                phase="running", analysis="In attesa")
            Thread(target=self.execute, args=plan).start()
            return self.current.copy()

    def snapshot(self):
        with self.lock:
            return self.current.copy() if self.current else None

    def update(self, **values):
        with self.lock:
            self.current.update(values)

    def execute(self, config, schema, jobs, materials):
        rows = {runner.job_id(job): dict(job, status="pending") for job in jobs}

        def progress(directory, name, states):
            if materials:
                for filename, text in materials.items():
                    (directory / filename).write_text(text, encoding="utf-8", newline="")
                materials.clear()
            state = states[name]
            if state in ("completed", "failed"):
                rows[name] = json.loads(read(directory / "responses" / f"{name}.json"))
            else:
                rows[name] = dict(rows[name], status=state)
            if state == "failed":
                logger.error("%s · %s fallita · %r", directory.name, name, rows[name]["error"])
            elif state == "completed":
                logger.info("%s · %s completata", directory.name, name)
            else:
                logger.info("%s · %s avviata", directory.name, name)
            self.update(directory=directory.name, jobs=list(rows.values()))

        try:
            logger.info("Avvio %s · %s / %s · %d sessioni · verifica accesso alla CLI",
                        config["name"], config["provider"], config["model"], len(jobs))
            if (ROOT / "results").resolve() != ROOT / "results":
                raise ValueError("Cartella risultati non valida")
            directory, results = runner.run(config, schema, jobs, progress)
            failed = any(r["status"] == "failed" for r in results)
            report = config["analysis"]["enabled"] and not failed
            self.update(phase="analyzing", analysis="Analisi in corso")
            logger.info("%s · Calcolo metriche%s", directory.name, " e report" if report else "")
            try:
                metrics = analysis.analyze(directory, qualitative=report)
            except Exception as exc:
                if report:
                    logger.error("%s · Report non riuscito · %s", directory.name, exception_details(exc))
                    self.update(phase="finished", metrics=analysis.calculate_metrics(results),
                                analysis="Errore nel report", error="Report non riuscito. Consulta il terminale di Simula.")
                    return
                raise
            label = "Report pronto" if report else "Metriche pronte"
            if failed and config["analysis"]["enabled"]:
                label += " · Report saltato per errori nel panel"
            saved_reports = reports(directory)
            logger.info("%s · %d completate, %d fallite · %s",
                        directory.name, metrics["completed"], metrics["failed"], label)
            self.update(phase="finished", metrics=metrics, analysis=label, reports=saved_reports)
        except Exception as exc:
            logger.error("%s · Operazione fallita · %s", config["name"], exception_details(exc))
            self.update(phase="error", error=str(exc) if isinstance(exc, (ValueError, RuntimeError))
                        else "Operazione fallita. Consulta il terminale di Simula.",
                        analysis="Analisi non completata")
