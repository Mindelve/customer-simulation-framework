from base64 import b64encode
import json
import os
from pathlib import Path
from shutil import which
import subprocess
import sys
from tempfile import TemporaryDirectory

from .cli_paths import vscode_executable
from .context import image_type

MODELS = ("claude-sonnet-5-6", "claude-haiku-5-5")
MISSING_CLI = "CLI Claude non trovata. Installa la CLI o imposta CLAUDE_EXE con il percorso di claude.exe."


def executable():
    configured = os.environ.get("CLAUDE_EXE")
    if configured:
        return configured
    installed = which("claude.exe" if sys.platform == "win32" else "claude")
    if not installed and sys.platform == "win32":
        installed = vscode_executable("anthropic.claude-code-*-win32-*/resources/native-binary/claude.exe")
    if not installed:
        raise RuntimeError(MISSING_CLI)
    return installed


def call(flags, work, prompt="", timeout=120):
    command = [executable(), "--restricted", "--safe-mode", "--strict-mcp-config", *flags]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_"))}
    try:
        result = subprocess.run(command, env=env, input=prompt, cwd=work, capture_output=True,
                                encoding="utf-8", timeout=timeout, check=True)
    except FileNotFoundError as exc:
        raise RuntimeError(MISSING_CLI) from exc
    return result.stdout


def check_login():
    with TemporaryDirectory() as work:
        status = json.loads(call(["auth", "status"], work, timeout=20))
    if not (status.get("loggedIn") and status.get("authMethod") == "claude.ai"
            and status.get("apiProvider") == "firstParty" and status.get("subscriptionType")):
        raise RuntimeError("Verificare claude auth status. Richiesto abbonamento Claude.")


def stream_message(prompt, images):
    content = []
    for image in images:
        data = image.read_bytes()
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/" + image_type(data),
                                                    "data": b64encode(data).decode("ascii")}})
    content.append({"type": "text", "text": prompt})
    return json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"


def execute(prompt, model, effort, instructions, schema=None, images=()):
    with TemporaryDirectory() as work:
        role = Path(work) / "role.md"
        role.write_text(instructions, encoding="utf-8")
        flags = ["-p", "--model", model, "--effort", effort, "--tools", "",
                 "--no-session-persistence", "--system-prompt-snapshot", "off",
                 "--system-prompt-file", str(role)]
        # The CLI accepts images only as streamed messages.
        if images:
            flags.extend(["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"])
            prompt = stream_message(prompt, images)
        else:
            flags.extend(["--output-format", "json"])
        if schema is not None:
            flags.extend(["--json-schema", json.dumps(schema)])
        output = call(flags, work, prompt)
    if images:
        events = [json.loads(line) for line in output.splitlines() if line.strip()]
        data = next((e for e in reversed(events) if e.get("type") == "result"), {})
    else:
        data = json.loads(output)
    if data.get("is_error") or data.get("subtype") != "success":
        raise RuntimeError("Turno Claude incompleto")
    if set(data.get("modelUsage", {})) != {model}:
        raise RuntimeError("Modello Claude effettivo diverso da quello richiesto")
    if not data.get("session_id") or not isinstance(data.get("result"), str):
        raise RuntimeError("Risposta Claude incompleta")
    return data["session_id"], data["result"]
