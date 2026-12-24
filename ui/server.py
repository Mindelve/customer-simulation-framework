import argparse
from base64 import b64decode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock
from urllib.parse import unquote
import webbrowser
import yaml
import jsonschema

from customer_simulation import runner, codex, claude
from customer_simulation.context import IMAGE_SUFFIXES, MAX_IMAGE, ROOT, image_name, image_type, read
from .diagnostics import exception_details
from .simulation import Simulation, archive, configuration, history, local_file


logger = logging.getLogger(__name__)
UI = Path(__file__).resolve().parent
source_lock = Lock()
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/profiles.js": ("profiles.js", "text/javascript; charset=utf-8"),
    "/simulations.js": ("simulations.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/Montserrat-variable.ttf": ("Montserrat-variable.ttf", "font/ttf"),
    "/buildings.png": ("buildings.png", "image/png"),
}


def valid_image(path):
    try:
        image_name(path.read_bytes())
    except (ValueError, OSError):
        return False
    return True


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
    images = [p.relative_to(base).as_posix() for p in sorted(base.rglob("*"))
              if p.suffix.lower() in IMAGE_SUFFIXES and local_file(p) and valid_image(p)]
    available = materials.keys() | set(images)
    presets, revisions = {}, {}
    for path in sorted(base.rglob("*.y*ml")):
        if not local_file(path) or path.suffix not in (".yaml", ".yml"):
            continue
        try:
            config = runner.plan(path)[0]
            def relative(name):
                return (path.parent / name).resolve().relative_to(base).as_posix()

            config["variants"] = {k: relative(v) if isinstance(v, str) else [relative(f) for f in v]
                                  for k, v in config["variants"].items()}
            files = {f for v in config["variants"].values() for f in ([v] if isinstance(v, str) else v)}
            if (set(config["profiles"]) <= profiles.keys() and config["scenario"] in scenarios
                    and config["protocol"] in protocols and files <= available):
                key = path.relative_to(base).as_posix()
                revisions[key] = sha256(path.read_bytes()).hexdigest()
                presets[key] = config
        except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError, jsonschema.SchemaError):
            continue
    if not presets:
        raise ValueError("Nessuna configurazione valida in experiments/")
    default = "demo/experiment.yaml" if "demo/experiment.yaml" in presets else next(iter(presets))
    return dict(profiles=profiles, scenarios=scenarios, protocols=protocols,
                customerPrefix=read(ROOT / "prompts/customer_base.md") + "\n",
                presets=presets, revisions=revisions, default=default, materials=materials, images=images,
                models={"codex": codex.MODELS, "claude": claude.MODELS})


def save_simulation(data, catalog):
    base = ROOT / "experiments"
    key = data["preset"]
    if key not in catalog["presets"] or not data.get("revision"):
        raise ValueError("Configurazione cambiata o rimossa. Ricarica la pagina prima di salvare.")
    config = configuration(data, catalog)
    name = config["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", name):
        raise ValueError("Usa da 1 a 80 lettere, numeri, trattini o underscore per il nome")
    update = data["update"] is True
    if update:
        path = base / key
        if name != catalog["presets"][key]["name"] or not local_file(path):
            raise ValueError("Per cambiare nome salva una nuova simulazione")
    else:
        if re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", name, re.I):
            raise ValueError("Scegli un altro nome per la simulazione")
        path = base / f"{name}.yaml"
        if path.exists() or path.is_symlink() or any(
                c["name"].casefold() == name.casefold() for c in catalog["presets"].values()):
            raise ValueError("Nome già in uso. Scegline un altro per la simulazione.")
    if path.parent.resolve() != path.parent:
        raise ValueError("Cartella di destinazione non valida")
    config["variants"] = {}
    for variant, item in data["variants"].items():
        source, image = item.get("source"), item.get("image")
        if not source and (not image or item.get("text", "").strip()):
            raise ValueError(f"Salva il materiale della variante {variant} prima di salvare la simulazione.")
        files = []
        for name, known in ((source, catalog["materials"]), (image, catalog["images"])):
            if not name:
                continue
            if name not in known or not local_file(base / name):
                raise ValueError(f"Materiale della variante {variant} non disponibile. Ricarica la pagina.")
            if not (base / name).is_relative_to(path.parent):
                raise ValueError("Materiale esterno alla cartella della simulazione. Cambia nome per salvare una copia.")
            files.append((base / name).relative_to(path.parent).as_posix())
        config["variants"][variant] = files[0] if len(files) == 1 else files
    if (update and config["profiles"] == catalog["presets"][key]["profiles"]
            and yaml.safe_load(read(path))["profiles"] == "all"):
        config["profiles"] = "all"
    # Validate exactly the relative paths the CLI will see, before publishing the YAML.
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as f:
            tmp = Path(f.name)
            f.write(yaml.safe_dump(config, allow_unicode=True, sort_keys=False).encode("utf-8"))
        runner.plan(tmp)
        if update:
            if sha256(path.read_bytes()).hexdigest() != data["revision"]:
                raise ValueError("Configurazione cambiata. Ricarica la pagina prima di salvare.")
            tmp.replace(path)
        else:
            path.hardlink_to(tmp)  # Atomic create without replacing an existing file.
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    return path.relative_to(base).as_posix()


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
    publish(path, text.encode("utf-8"))


def save_image(data):
    """Add an image to an experiment folder. Existing files are never replaced."""
    name = data["name"]
    if not isinstance(name, str) or not re.fullmatch(r"([a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]{1,80}\.(png|jpe?g)", name):
        raise ValueError("Usa solo lettere, numeri, trattini e underscore nel nome dell'immagine")
    path = ROOT / "experiments" / name
    if re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]", path.stem, re.I):
        raise ValueError("Scegli un altro nome per l'immagine")
    if not path.parent.is_dir() or path.parent.resolve() != path.parent:
        raise ValueError("Cartella di destinazione non valida")
    content = b64decode(data["data"], validate=True)
    image_name(content)
    if path.exists() or path.is_symlink():
        if local_file(path) and path.read_bytes() == content:
            return
        raise ValueError("Esiste già un'altra immagine con questo nome. Rinomina il file e riprova.")
    publish(path, content)


def publish(path, content):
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
    def image(self, base, name):
        path = base / name
        # An absolute name or a ".." changes the resolved path or leaves the base folder.
        if path.suffix.lower() in IMAGE_SUFFIXES and path.is_relative_to(base) and local_file(path):
            return path.read_bytes()

    def send_image(self):
        kind, _, name = unquote(self.path.removeprefix("/api/images/")).partition("/")
        data = None
        if kind == "library":
            data = self.image(ROOT / "experiments", name)
        elif kind == "plan":
            data = self.server.simulation.images.get(name)
        elif kind == "results" and re.fullmatch(r"[a-zA-Z0-9_-]+/[0-9a-f]{64}\.(png|jpeg)", name):
            directory, file = name.split("/")
            data = self.image(ROOT / "results" / directory / "inputs", file)
        try:
            return self.send(data, "image/" + image_type(data)) if data else self.send_error(404)
        except ValueError:
            return self.send_error(404)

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
        if self.path.startswith("/api/images/"):
            return self.send_image()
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
            uploading = self.path == "/api/images"
            if not 0 < length <= (MAX_IMAGE * 4 // 3 + 1000 if uploading else 1_000_000):
                self.close_connection = True
                raise ValueError("Immagine troppo grande. Il limite è 3 MB." if uploading
                                 else "Dimensione della richiesta non valida")
            data = json.loads(self.rfile.read(length))
            simulation = self.server.simulation
            if uploading:
                with source_lock:
                    save_image(data)
                return self.respond({"name": data["name"]})
            if self.path in ("/api/preview", "/api/save", "/api/simulations"):
                # Check the previous text and build all variants against a consistent catalog.
                with source_lock:
                    if self.path == "/api/preview":
                        result = simulation.preview(data, catalog())
                    elif self.path == "/api/simulations":
                        result = {"preset": save_simulation(data, catalog())}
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
