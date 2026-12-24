import json
import os
from pathlib import Path
from shutil import copyfile, which
import subprocess
import sys
from tempfile import TemporaryDirectory

from .cli_paths import vscode_executable


MODELS = ("gpt-6-luna", "gpt-6.2-sol")
MISSING_CLI = "CLI Codex non trovata. Installa Codex e aggiungilo al PATH."


def executable():
    installed = which("codex.exe" if sys.platform == "win32" else "codex")
    if not installed and sys.platform == "win32":
        installed = vscode_executable("openai.chatgpt-*-win32-*/bin/windows-*/codex.exe")
    if not installed:
        raise RuntimeError(MISSING_CLI)
    return installed


def environment():
    env = os.environ.copy()
    for key in ("CODEX_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"):
        env.pop(key, None)
    profile = env.get("USERPROFILE")
    if sys.platform == "win32" and profile and "CODEX_HOME" not in env and not env.get("HOME"):
        codex_home = Path(profile) / ".codex"
        if codex_home.is_dir():
            env["CODEX_HOME"] = str(codex_home)
    return env


def check_login():
    try:
        result = subprocess.run([executable(), "login", "status"], env=environment(),
                                capture_output=True, encoding="utf-8", timeout=20)
    except FileNotFoundError as exc:
        raise RuntimeError(MISSING_CLI) from exc
    output = result.stderr + result.stdout
    if "Could not find home directory" in output and result.returncode:
        raise RuntimeError("Codex non trova la configurazione utente. Imposta CODEX_HOME con il percorso della cartella .codex.")
    if result.returncode or "Logged in using ChatGPT" not in output:
        raise RuntimeError("Verificare codex login status. Richiesto accesso ChatGPT.")


def execute(prompt, model, effort, instructions, schema=None, images=()):
    env = environment()
    with TemporaryDirectory() as work:
        role = Path(work) / "role.md"
        role.write_text(instructions, encoding="utf-8")
        command = [
            executable(), "exec", "--model", model, "--effort", effort,
            "-c", f"model_instructions_file={json.dumps(str(role))}",
            "--ephemeral", "--ignore-user-config", "--no-read-memories",
            "--no-subagents", "--web-search", "disabled", "--sandbox", "read-only",
            "--skip-git-repo-check", "--disable", "shell_tool", "--disable", "apps",
            "--disable", "plugins", "--disable", "hooks", "-c", "forced_login_method=chatgpt",
            "-c", "project_doc_max_bytes=0", "--json", "-o", "final.txt", "-",
        ]
        for i, image in enumerate(images, 1):
            # A neutral local name keeps the experiment path away from the model.
            name = f"image_{i}{image.suffix}"
            copyfile(image, Path(work) / name)
            command.insert(1 + i, f"--image={name}")
        if schema is not None:
            (Path(work) / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
            command[-1:-1] = ["--output-schema", "schema.json"]
        result = subprocess.run(command, input=prompt, cwd=work, env=env, capture_output=True,
                                encoding="utf-8", timeout=120, check=True)
        events = [json.loads(line) for line in result.stdout.splitlines()]
        if (not events or events[-1].get("type") != "turn.completed"
                or not events[0].get("thread_id")):
            raise RuntimeError("Turno Codex incompleto")
        return events[0]["thread_id"], (Path(work) / "final.txt").read_text(encoding="utf-8")
