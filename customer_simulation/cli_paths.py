from pathlib import Path


def vscode_executable(pattern):
    extensions = Path.home() / ".vscode" / "extensions"
    binaries = (path for path in extensions.glob(pattern) if path.is_file())
    newest = max(binaries, key=lambda path: path.stat().st_mtime_ns, default=None)
    return str(newest) if newest else None
