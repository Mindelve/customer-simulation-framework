from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError(f"File vuoto: {path}")
    return text


def compose(profile, scenario, stimulus, protocol):
    instructions = read(ROOT / "prompts/customer_base.md") + "\n" + read(profile)
    prompt = (f"Scenario\n{read(scenario)}\nProtocollo\n{read(protocol)}"
              f"\nMateriale\n{read(stimulus)}")
    return instructions, prompt
