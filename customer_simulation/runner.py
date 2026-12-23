from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import re
import subprocess
from threading import Event, Lock

import jsonschema
import yaml

from . import claude, codex
from .context import ROOT, compose, read


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def provider(settings):
    cli = {"codex": codex, "claude": claude}.get(settings["provider"])
    if cli is None or settings["model"] not in cli.MODELS:
        raise ValueError("Provider o modello non verificato")
    if settings["effort"] not in ("low", "medium", "high", "xhigh", "max"):
        raise ValueError("Effort non valido")
    return cli


def plan(path, **overrides):
    config = yaml.safe_load(read(path))
    if not isinstance(config, dict):
        raise ValueError("Configurazione YAML non valida")
    config.update({k: v for k, v in overrides.items() if v is not None})
    allowed = {"name", "scenario", "protocol", "profiles", "variants", "concurrency",
               "repetitions", "provider", "model", "effort", "analysis"}
    if config.keys() - allowed:
        raise ValueError("Campi di configurazione sconosciuti")
    config.setdefault("repetitions", 1)
    config.setdefault("effort", "low")
    provider(config)
    analyst = config.get("analysis", {})
    if not isinstance(analyst, dict) or analyst.keys() - {"enabled", "provider", "model", "effort"}:
        raise ValueError("Configurazione analista non valida")
    if type(analyst.get("enabled", False)) is not bool:
        raise ValueError("analysis.enabled deve essere booleano")
    provider(config | analyst)
    for key in ("concurrency", "repetitions"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"{key} deve essere un intero positivo")
    profiles = config["profiles"]
    if profiles == "all":
        profiles = sorted(p.stem for p in (ROOT / "profiles").glob("*.md"))
    if not isinstance(profiles, list) or not profiles or len(set(profiles)) != len(profiles):
        raise ValueError("Specificare profili distinti o all")
    variants = config["variants"]
    if not isinstance(variants, dict) or not variants:
        raise ValueError("Specificare almeno una variante")
    for key in [config["name"], config["scenario"], config["protocol"], *profiles, *variants]:
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", key):
            raise ValueError(f"Identificativo non valido: {key}")
    protocol = ROOT / "protocols" / (config["protocol"] + ".md")
    schema = json.loads(read(protocol.with_suffix(".json")))
    jsonschema.Draft202012Validator.check_schema(schema)
    scenario = ROOT / "scenarios" / (config["scenario"] + ".md")
    jobs = []
    for variant, filename in variants.items():
        stimulus = (path.parent / filename).resolve()
        if not stimulus.is_relative_to(path.parent.resolve()) or stimulus.suffix not in (".md", ".txt"):
            raise ValueError("Materiale testuale richiesto nella cartella dell'esperimento")
        for customer in profiles:
            profile = ROOT / "profiles" / (customer + ".md")
            instructions, prompt = compose(profile, scenario, stimulus, protocol)
            for repetition in range(1, config["repetitions"] + 1):
                jobs.append(dict(customer=customer, variant=variant, repetition=repetition,
                                 instructions=instructions, prompt=prompt))
    if len({job_id(job).casefold() for job in jobs}) != len(jobs):
        raise ValueError("Nomi di risposta duplicati")
    config["profiles"] = profiles
    return config, schema, jobs


def job_id(job):
    return f"{job['customer']}_{job['variant']}_{job['repetition']}"


def simulate(directory, config, schema, job, cancelled):
    result = dict(job, synthetic=True, provider=config["provider"], model=config["model"],
                  effort=config["effort"], status="failed", raw=None, structured=None,
                  error=None, started=datetime.now().isoformat())
    try:
        if cancelled.is_set():
            raise RuntimeError("Interrotto prima dell'avvio")
        result["thread_id"], result["raw"] = provider(config).execute(
            job["prompt"], config["model"], config["effort"], job["instructions"], schema)
        if not isinstance(result["raw"], str):
            raise ValueError("Messaggio finale mancante")
        data = json.loads(result["raw"])
        jsonschema.validate(data, schema)
        result.update(status="completed", structured=data)
    except jsonschema.ValidationError as exc:
        result["error"] = f"Formato non valido: {exc.json_path}"
    except subprocess.TimeoutExpired:
        result["error"] = "Timeout CLI"
    except subprocess.CalledProcessError as exc:
        result["error"] = f"CLI terminata con codice {exc.returncode}"
    except (ValueError, RuntimeError, OSError) as exc:
        result["error"] = str(exc)
    result["finished"] = datetime.now().isoformat()
    save(directory / "responses" / f"{job_id(job)}.json", result)
    return result


def run(config, schema, jobs, progress=None):
    provider(config).check_login()
    directory = ROOT / "results" / (config["name"] + datetime.now().strftime("_%Y%m%d_%H%M%S_%f"))
    directory.mkdir(parents=True)
    (directory / "responses").mkdir()
    (directory / "experiment.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    save(directory / "schema.json", schema)
    states = {job_id(job): "pending" for job in jobs}
    save(directory / "status.json", states)
    lock = Lock()
    cancelled = Event()

    def update(job, status):
        with lock:
            states[job_id(job)] = status
            save(directory / "status.json", states)
            if progress:
                progress(directory, job_id(job), states.copy())

    def worker(job):
        if not cancelled.is_set():
            update(job, "running")
        result = simulate(directory, config, schema, job, cancelled)
        update(job, result["status"])
        return result

    with ThreadPoolExecutor(max_workers=config["concurrency"]) as pool:
        try:
            futures = [pool.submit(worker, job) for job in jobs]
            results = [f.result() for f in futures]
        except KeyboardInterrupt:
            cancelled.set()
            raise
    return directory, results
