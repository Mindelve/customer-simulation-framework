import argparse
import json
from pathlib import Path
import subprocess

import jsonschema
import yaml

from . import analysis, runner


def progress(directory, name, states):
    done = sum(s in ("completed", "failed") for s in states.values())
    print(f"[{done}/{len(states)}] {name} {states[name]}  {directory.name}", flush=True)


def main():
    parser = argparse.ArgumentParser(prog="customer-sim")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("experiment", type=Path)
    run.add_argument("--model")
    run.add_argument("--provider")
    run.add_argument("--dry-run", action="store_true")
    analyze = commands.add_parser("analyze")
    analyze.add_argument("directory", type=Path)
    analyze.add_argument("--report", action="store_true", help="Una sessione AI aggiuntiva")
    show = commands.add_parser("show")
    show.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "show":
            paths = sorted((args.directory / "responses").glob("*.json"))
            if not paths:
                raise ValueError("Nessuna risposta salvata")
            print("Risposte sintetiche")
            for path in paths:
                row = json.loads(runner.read(path))
                print(path.stem, row["status"], row["error"] or row["raw"])
            return 0
        if args.command == "analyze":
            print(json.dumps(analysis.analyze(args.directory, args.report), indent=2))
            return 0
        config, schema, jobs, images = runner.plan(args.experiment, provider=args.provider, model=args.model)
        print(f"Simulazioni sintetiche: {len(jobs)}, {config['provider']} {config['model']} "
              f"({config['effort']}), concorrenza {config['concurrency']}", flush=True)
        if config.get("analysis", {}).get("enabled"):
            print("+ 1 sessione di analisi dopo il completamento del panel", flush=True)
        if args.dry_run:
            print(*(runner.job_id(job) for job in jobs), sep="\n")
            return 0
        directory, results = runner.run(config, schema, jobs, images, progress)
        print(directory)
        for result in results:
            if result["error"]:
                print(runner.job_id(result), result["error"])
        failed = any(r["status"] == "failed" for r in results)
        if config.get("analysis", {}).get("enabled") and not failed:
            analysis.analyze(directory, qualitative=True)
        return int(failed)
    except KeyboardInterrupt:
        print("Esecuzione interrotta")
        return 130
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, yaml.YAMLError,
            jsonschema.SchemaError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
