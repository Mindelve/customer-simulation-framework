"""Integrazione manuale, consuma due sessioni Codex."""
from pathlib import Path

from customer_simulation.codex import check_login, execute

check_login()
threads = set()
for name, expected in [("ruolo_a", "Ada DALIA-73"), ("ruolo_b", "Ugo CARTA-21")]:
    role = Path(__file__).with_name("fixtures") / f"{name}.md"
    thread, answer = execute("Chi sei?", "gpt-6-luna", "low", role.read_text(encoding="utf-8"))
    print(thread, repr(answer))
    assert answer.strip() == expected and thread not in threads
    threads.add(thread)
