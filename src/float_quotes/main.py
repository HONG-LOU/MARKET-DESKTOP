import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from float_quotes.config import load_config
from float_quotes.ui import FloatQuotesWidget


_DETACHED_ENV_KEY = "FLOAT_QUOTES_DETACHED"


def _try_relaunch_detached() -> bool:
    if sys.platform != "win32":
        return False
    if os.environ.get(_DETACHED_ENV_KEY) == "1":
        return False

    executable = Path(sys.executable)
    if executable.name.lower() != "python.exe":
        return False

    pythonw = executable.with_name("pythonw.exe")
    if not pythonw.exists():
        return False

    env = dict(os.environ)
    env[_DETACHED_ENV_KEY] = "1"
    subprocess.Popen(
        [str(pythonw), "-m", "float_quotes"],
        cwd=str(Path.cwd()),
        env=env,
        close_fds=True,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
    )
    return True


def main() -> None:
    if _try_relaunch_detached():
        return

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    config = load_config()
    widget = FloatQuotesWidget(config)
    widget.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
