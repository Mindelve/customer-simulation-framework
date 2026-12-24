from collections import Counter
from datetime import datetime
import json
from statistics import mean

import yaml

from .context import ROOT, read
from .runner import attachments, provider, save


SCORES = ("comprehension", "message_interest", "product_interest", "relevance",
          "trust", "propensity_to_explore")


def summarize(rows):
    valid = [r["structured"] for r in rows if r["status"] == "completed"]
    attention = [r["attention"] for r in valid if isinstance(r.get("attention"), bool)]
    scores = {}
    for key in SCORES:
        values = [r[key] for r in valid if r.get(key) is not None]
        scores[key] = {"n": len(values), "mean": mean(values) if values else None}
    return {
        "completed": len(valid), "failed": len(rows) - len(valid),
        "attention": {"n": len(attention), "yes": sum(attention),
                      "rate": mean(attention) if attention else None},
        "scores": scores,
        "next_action": dict(Counter(r["next_action"] for r in valid if r.get("next_action"))),
    }


def report(directory, rows, metrics, output):
    config = yaml.safe_load(read(directory / "experiment.yaml"))
    settings = config | config.get("analysis", {})
    cli = provider(settings)
    model, effort = settings["model"], settings["effort"]
    valid = [r for r in rows if r["status"] == "completed"]
    if not valid:
        raise ValueError("Nessuna risposta valida per l'analista")
    cli.check_login()
    context = {
        "experiment": config["name"],
        "stimuli": {r["variant"]: r["prompt"] for r in valid},
        "metrics": metrics,
        "responses": [{k: r[k] for k in ("customer", "variant", "repetition", "structured")}
                      for r in valid],
    }
    names = {r["variant"]: r["attachment"] for r in valid if r.get("attachment")}
    images = sorted(set(names.values()))
    if images:
        context["images"] = {variant: images.index(name) + 1 for variant, name in names.items()}
    instructions = read(ROOT / "prompts/analyst.md")
    thread, text = cli.execute(json.dumps(context, ensure_ascii=False), model, effort, instructions,
                               images=attachments(directory, images))
    if not text.strip():
        raise ValueError("Report vuoto")
    path = output / datetime.now().strftime("report_%Y%m%d_%H%M%S_%f.md")
    path.write_text(f"# Simulazione sintetica · {config['name']}\n\n" + text, encoding="utf-8")
    save(path.with_suffix(".json"), dict(synthetic=True, instructions=instructions,
         provider=settings["provider"], model=model, effort=effort, thread_id=thread, **context))


def calculate_metrics(rows):
    return {
        "synthetic": True, **summarize(rows),
        "by_variant": {
            key: summarize([r for r in rows if r["variant"] == key])
            for key in sorted({r["variant"] for r in rows})
        },
    }


def analyze(directory, qualitative=False):
    status = directory / "status.json"
    paths = sorted((directory / "responses").glob("*.json"))
    if status.exists():
        states = json.loads(read(status))
        if set(states.values()) - {"completed", "failed"}:
            raise ValueError("Simulazioni ancora in corso")
        if set(states) != {p.stem for p in paths}:
            raise ValueError("Risposte mancanti o inattese rispetto a status.json")
    rows = [json.loads(read(path)) for path in paths]
    if not rows:
        raise ValueError("Nessuna risposta salvata")
    metrics = calculate_metrics(rows)
    output = directory / "analysis"
    output.mkdir(exist_ok=True)
    save(output / "metrics.json", metrics)
    if qualitative:
        report(directory, rows, metrics, output)
    return metrics
