import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


MODELS = ("gpt-6-luna", "gpt-6.2-sol")


def environment():
    env = os.environ.copy()
    for key in ("CODEX_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"):
        env.pop(key, None)
    return env


def check_login():
    result = subprocess.run(["codex", "login", "status"], env=environment(),
                            capture_output=True, encoding="utf-8", timeout=20)
    if result.returncode or "Logged in using ChatGPT" not in result.stderr + result.stdout:
        raise RuntimeError("Verificare codex login status. Richiesto accesso ChatGPT.")


def execute(prompt, model, effort, instructions, schema=None):
    env = environment()
    with TemporaryDirectory() as work:
        role = Path(work) / "role.md"
        role.write_text(instructions, encoding="utf-8")
        command = [
            "codex", "exec", "--model", model, "--effort", effort,
            "-c", f"model_instructions_file={json.dumps(str(role))}",
            "--ephemeral", "--ignore-user-config", "--no-read-memories",
            "--no-subagents", "--web-search", "disabled", "--sandbox", "read-only",
            "--skip-git-repo-check", "--disable", "shell_tool", "--disable", "apps",
            "--disable", "plugins", "--disable", "hooks", "-c", "forced_login_method=chatgpt",
            "-c", "project_doc_max_bytes=0", "--json", "-o", "final.txt", "-",
        ]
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
