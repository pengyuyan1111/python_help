import os
import subprocess
import sys
from pathlib import Path


PREFERRED_PYTHON = Path(r"D:\a3\envs\ENVS\myenv\python.exe")
RELAUNCH_FLAG = "HELP_OLD_MAN_RELAUNCHED"
BACKEND_DIR = Path(__file__).resolve().parent


def _ensure_preferred_python() -> None:
    current_python = Path(sys.executable).resolve()
    if current_python == PREFERRED_PYTHON.resolve():
        return

    if os.environ.get(RELAUNCH_FLAG) == "1":
        return

    if not PREFERRED_PYTHON.exists():
        raise RuntimeError(
            f"Preferred interpreter was not found at {PREFERRED_PYTHON}."
        )

    env = os.environ.copy()
    env[RELAUNCH_FLAG] = "1"
    subprocess.run([str(PREFERRED_PYTHON), __file__], check=True, env=env)
    raise SystemExit(0)


_ensure_preferred_python()

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
