"""Bridge between the local HTTP UI and the framework's offline plan and runner."""

import json
import logging
from secrets import token_hex
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Lock, Thread

import yaml

from customer_simulation import runner, analysis
from customer_simulation.context import ROOT, image_name, read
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


def configuration(data, catalog):
    preset = catalog["presets"][data["preset"]]
    if "revision" in data and data["revision"] != catalog["revisions"][data["preset"]]:
        raise ValueError("Configurazione cambiata. Ricarica la pagina prima di continuare.")
    config = preset | {k: data[k] for k in ("name", "profiles", "scenario", "protocol",
                                            "concurrency", "provider", "model")}
    if not config["profiles"]:
        raise ValueError("Seleziona almeno un profilo")
    if not isinstance(config["profiles"], list) or not set(config["profiles"]) <= catalog["profiles"].keys():
        raise ValueError("Selezione dei profili non valida")
    for field in ("scenario", "protocol"):
        if config[field] not in catalog[field + "s"]:
            raise ValueError("Scenario o protocollo non disponibile")
    config["analysis"] = preset.get("analysis", {}) | {"enabled": data["report"]}
    config["repetitions"] = data.get("repetitions", preset["repetitions"])
    if not isinstance(data["variants"], dict) or not data["variants"]:
        raise ValueError("Scegli almeno un materiale")
    # Avoid allocating unbounded job lists from a numeric HTTP input.
    count = len(config["profiles"]) * len(data["variants"])
    if type(config["repetitions"]) is not int or config["repetitions"] < 1:
        raise ValueError("Le ripetizioni devono essere un intero positivo")
    original_count = len(preset["profiles"]) * len(preset["variants"]) * preset["repetitions"]
    if count * config["repetitions"] > max(10_000, original_count):
        raise ValueError("Il piano supera le 10.000 sessioni. Riduci il panel, le varianti o le ripetizioni.")
    return config


def prepare(data, catalog):
    config = configuration(data, catalog)
    # Staging only. The runner composes each prompt before this directory disappears.
    with TemporaryDirectory() as work:
        path = Path(work) / "experiment.yaml"
        config["variants"] = {}
        materials = {}
        for i, (key, item) in enumerate(data["variants"].items()):
            text = catalog["materials"][item["source"]] if item.get("source") else item.get("text", "")
            if not isinstance(text, str):
                raise ValueError("Testo non valido")
            files = []
            if text.strip():
                name = f"material_{i+1}.txt"
                (path.parent / name).write_text(text, encoding="utf-8", newline="")
                files.append(name)
                materials[name] = text
            if item.get("image"):
                if item["image"] not in catalog["images"]:
                    raise ValueError("Immagine non disponibile. Ricarica la pagina.")
                image = (ROOT / "experiments" / item["image"]).read_bytes()
                # Same path the runner uses in the result folder, so the saved YAML stays valid.
                name = "inputs/" + image_name(image)
                (path.parent / "inputs").mkdir(exist_ok=True)
                (path.parent / name).write_bytes(image)
                files.append(name)
            if not files:
                raise ValueError("Inserisci un testo o un'immagine per ogni variante")
            config["variants"][key] = files[0] if len(files) == 1 else files
        path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        return (*runner.plan(path), materials)


class Simulation:
    def __init__(self):
        self.lock = Lock()
        self.pending = None
        self.current = None
        self.images = {}

    def preview(self, data, catalog):
        plan = prepare(data, catalog)
        config, _, jobs, images, _ = plan
        ticket = token_hex(16)
        with self.lock:
            self.pending = ticket, plan
            self.images = images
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

    def execute(self, config, schema, jobs, images, materials):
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
            directory, results = runner.run(config, schema, jobs, images, progress)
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
