import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

MODELS = ("claude-sonnet-5-6", "claude-haiku-5-5")


def call(flags, work, prompt="", timeout=120):
    command = [os.environ.get("CLAUDE_EXE", "claude"), "--restricted", "--safe-mode",
               "--strict-mcp-config", *flags]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_"))}
    result = subprocess.run(command, env=env, input=prompt, cwd=work, capture_output=True,
                            encoding="utf-8", timeout=timeout, check=True)
    return json.loads(result.stdout)


def check_login():
    with TemporaryDirectory() as work:
        status = call(["auth", "status"], work, timeout=20)
    if not (status.get("loggedIn") and status.get("authMethod") == "claude.ai"
            and status.get("apiProvider") == "firstParty" and status.get("subscriptionType")):
        raise RuntimeError("Verificare claude auth status. Richiesto abbonamento Claude.")


def execute(prompt, model, effort, instructions, schema=None):
    with TemporaryDirectory() as work:
        role = Path(work) / "role.md"
        role.write_text(instructions, encoding="utf-8")
        flags = ["-p", "--model", model, "--effort", effort, "--tools", "",
                 "--no-session-persistence", "--system-prompt-snapshot", "off",
                 "--output-format", "json", "--system-prompt-file", str(role)]
        if schema is not None:
            flags.extend(["--json-schema", json.dumps(schema)])
        data = call(flags, work, prompt)
    if data.get("is_error") or data.get("subtype") != "success":
        raise RuntimeError("Turno Claude incompleto")
    if set(data.get("modelUsage", {})) != {model}:
        raise RuntimeError("Modello Claude effettivo diverso da quello richiesto")
    if not data.get("session_id") or not isinstance(data.get("result"), str):
        raise RuntimeError("Risposta Claude incompleta")
    return data["session_id"], data["result"]
