from pathlib import Path
import subprocess
from traceback import extract_tb


def exception_details(exc):
    detail = type(exc).__name__
    if isinstance(exc, subprocess.CalledProcessError):
        detail += f" · codice di uscita CLI {exc.returncode}"
    elif isinstance(exc, subprocess.TimeoutExpired):
        detail += f" · timeout CLI dopo {exc.timeout} s"
    elif isinstance(exc, OSError) and exc.strerror:
        detail += f" · {exc.strerror}"
    elif type(exc) in (RuntimeError, ValueError) and str(exc):
        detail += f" · {str(exc).splitlines()[0]}"

    frames = extract_tb(exc.__traceback__, limit=-1)
    if frames:
        frame = frames[-1]
        detail += f" ({Path(frame.filename).name}:{frame.lineno})"
    return detail
