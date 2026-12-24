from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = (".md", ".txt")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
MAX_IMAGE = 3_000_000


def read(path):
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError(f"File vuoto: {path}")
    return text


def image_type(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    raise ValueError("Immagine non valida. Usa un file PNG o JPEG.")


def image_name(data):
    """Validate an image and name it by content, so its file name never reaches the customer."""
    if len(data) > MAX_IMAGE:
        raise ValueError("Immagine troppo grande. Il limite è 3 MB.")
    return f"{sha256(data).hexdigest()}.{image_type(data)}"


def compose(profile, scenario, text, protocol, image=False):
    instructions = read(ROOT / "prompts/customer_base.md") + "\n" + read(profile)
    material = "\n\n".join(filter(None, [text, "[Immagine allegata]" if image else ""]))
    prompt = (f"Scenario\n{read(scenario)}\nProtocollo\n{read(protocol)}"
              f"\nMateriale\n{material}")
    return instructions, prompt
