"""Launch either local interface with the current Python environment."""

import subprocess
import sys
from pathlib import Path


WEB_PORT = 8765
WEB_URL = f"http://127.0.0.1:{WEB_PORT}/"


def launch(script):
    directory = Path(__file__).resolve().parent
    return subprocess.Popen(
        [sys.executable, str(directory / script)],
        cwd=directory,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
