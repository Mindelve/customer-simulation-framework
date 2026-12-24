import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock
import webbrowser
import yaml
import jsonschema

from customer_simulation import runner, codex, claude
from customer_simulation.context import ROOT, read
from .diagnostics import exception_details
from .simulation import Simulation, archive, history, local_file


logger = logging.getLogger(__name__)
UI = Path(__file__).resolve().parent
source_lock = Lock()
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/profiles.js": ("profiles.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/Montserrat-variable.ttf": ("Montserrat-variable.ttf", "font/ttf"),
    "/buildings.png": ("buildings.png", "image/png"),
}


def catalog():
    def sources(folder):
        return {p.stem: read(p) for p in sorted((ROOT / folder).glob("*.md"))
                if local_file(p) and re.fullmatch(r"[a-zA-Z0-9_-]+", p.stem)
                and (folder != "protocols" or local_file(p.with_suffix(".json")))}

    profiles = sources("profiles")
    scenarios = sources("scenarios")
    protocols = sources("protocols")
    base = ROOT / "experiments"
    materials = {p.relative_to(base).as_posix(): read(p)
                 for p in sorted(base.rglob("*")) if p.suffix in (".md", ".txt")
                 and local_file(p) and p.stat().st_size}
    presets = {}
    for path in sorted(base.rglob("*.y*ml")):
        if not local_file(path) or path.suffix not in (".yaml", ".yml"):
            continue
        try:
            config, _, _ = runner.plan(path)
            config["variants"] = {k: (path.parent / v).resolve().relative_to(base).as_posix()
                                  for k, v in config["variants"].items()}
            if (set(config["profiles"]) <= profiles.keys() and config["scenario"] in scenarios
                    and config["protocol"] in protocols and set(config["variants"].values()) <= materials.keys()):
                presets[path.relative_to(base).as_posix()] = config
        except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError, jsonschema.SchemaError):
            continue
    if not presets:
        raise ValueError("Nessuna configurazione valida in experiments/")
    default = "demo/experiment.yaml" if "demo/experiment.yaml" in presets else next(iter(presets))
    return dict(profiles=profiles, scenarios=scenarios, protocols=protocols,
                customerPrefix=read(ROOT / "prompts/customer_base.md") + "\n",
                presets=presets, default=default, materials=materials,
                models={"codex": codex.MODELS, "claude": claude.MODELS})


def save_source(data, catalog):
    kind, name, text, previous = data["kind"], data["name"], data["text"], data["previous"]
    if kind not in ("scenarios", "materials", "profiles"):
        raise ValueError("Tipo di contenuto non modificabile")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Scrivi un testo prima di salvare")
    if kind != "materials" and (not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", name)):
        raise ValueError("Usa solo lettere, numeri, trattini e underscore nell’identificativo")
    path = ROOT / "experiments" / name if kind == "materials" else ROOT / kind / f"{name}.md"
    if previous is None:
        if kind == "profiles":
            if len(name) > 80 or re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", name, re.I):
                raise ValueError("Scegli un altro identificativo per il profilo")
            if any(key.casefold() == name.casefold() for key in catalog[kind]):
                raise ValueError("Identificativo già in uso. Scegline un altro.")
        if kind == "materials" and not re.fullmatch(r"([a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.md", name):
            raise ValueError("Usa solo lettere, numeri, trattini e underscore nel nome del file")
        if not path.parent.is_dir() or path.parent.resolve() != path.parent:
            raise ValueError("Cartella di destinazione non valida")
        if path.exists() or path.is_symlink():
            raise ValueError("Esiste già un file con questo nome. Scegline un altro.")
    elif catalog[kind].get(name) != previous:
        raise ValueError("Il file è cambiato dopo l'apertura. Copia il tuo testo e ricarica la pagina.")
    content = text.encode("utf-8")
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as f:
            tmp = Path(f.name)
            f.write(content)
        tmp.replace(path)
    except OSError as exc:
        if tmp:
            tmp.unlink(missing_ok=True)
        raise ValueError("File non salvato. Controlla i permessi e lo spazio su disco.") from exc


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        if code != 200 or self.path != "/api/current":
            super().log_request(code, size)

    def send(self, body, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def respond(self, data, status=200):
        self.send(json.dumps(data).encode(), "application/json", status)

    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        if self.path == "/api/catalog":
            try:
                return self.respond(catalog())
            except (OSError, ValueError) as exc:
                logger.warning("Catalogo non disponibile · %s", exception_details(exc))
                return self.respond({"error": "Controlla i profili e le configurazioni in experiments/."}, 400)
        if self.path == "/api/current":
            return self.respond(self.server.simulation.snapshot())
        if self.path == "/api/history":
            return self.respond(history())
        if self.path.startswith("/api/history/"):
            try:
                return self.respond(archive(self.path.removeprefix("/api/history/")))
            except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
                logger.warning("Risultati non disponibili · %s", exception_details(exc))
                return self.respond({"error": "Risultati mancanti o non leggibili."}, 404)
        if self.path in STATIC:
            name, mime = STATIC[self.path]
            path = UI / name
            if path.is_file() and path.resolve().parent == UI:
                return self.send(path.read_bytes(), mime)
        self.send_error(404)

    def do_POST(self):
        if not self.local() or self.headers.get("Origin") != "http://" + self.headers["Host"]:
            return self.respond({"error": "Origine non valida"}, 403)
        if self.headers.get_content_type() != "application/json":
            return self.respond({"error": "Formato JSON richiesto"}, 415)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 1_000_000:
                raise ValueError("Dimensione della richiesta non valida")
            data = json.loads(self.rfile.read(length))
            simulation = self.server.simulation
            if self.path in ("/api/preview", "/api/save"):
                # Check the previous text and build all variants against a consistent catalog.
                with source_lock:
                    if self.path == "/api/preview":
                        result = simulation.preview(data, catalog())
                    else:
                        save_source(data, catalog())
                        result = {"name": data["name"]}
                return self.respond(result)
            if self.path == "/api/start":
                return self.respond(simulation.start(data["ticket"]), 202)
            self.send_error(404)
        except ValueError as exc:
            logger.warning("Richiesta rifiutata · %s", exception_details(exc))
            self.respond({"error": str(exc)}, 400)
        except (TypeError, KeyError, AttributeError, OSError, yaml.YAMLError, jsonschema.SchemaError) as exc:
            logger.warning("Configurazione non valida · %s", exception_details(exc))
            self.respond({"error": "Configurazione non valida. Ricarica e verifica i file."}, 400)


def main():
    parser = argparse.ArgumentParser(description="Simula · interfaccia locale")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.simulation = Simulation()
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Simula · {url} · Ctrl+C per uscire", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            logger.info("Simula arrestato")
