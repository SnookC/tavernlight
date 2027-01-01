"""Tavernlight's setup, run by the Python that comes with it. Safe to run again.

It gives the game an environment of its own beside the app, and puts its packages there. Saves, settings and the
storyteller aren't touched. The storyteller itself (the AI) is brought by the game, where there's a picture of it."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TRIES = 3


class Setup:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.app = home / "app"
        self.venv = home / "venv"
        windows = sys.platform == "win32"
        self.python = self.venv / ("Scripts/python.exe" if windows else "bin/python")
        logs = home / "data" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.log = open(logs / "setup.log", "a", encoding="utf-8")
        self.log.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M')}, Python {sys.version}\n")

    def say(self, text: str) -> None:
        print(text, flush=True)
        self.log.write(text + "\n")
        self.log.flush()

    def run(self, *command: str | Path, timeout: float = 1800) -> int:
        """Everything it says goes into the log, and only that it's still at it goes on the screen."""
        surroundings = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
        try:
            done = subprocess.run(
                [str(part) for part in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                encoding="utf-8", errors="replace", env=surroundings, creationflags=NO_WINDOW, timeout=timeout,
                stdin=subprocess.DEVNULL,
            )  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as problem:
            self.log.write(f"{command[0]}: {problem}\n")
            return 1
        self.log.write(done.stdout + "\n")
        self.log.flush()
        return done.returncode

    def environment(self) -> bool:
        works = (
            "import sys, pip; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 14))"
        )
        if self.python.exists() and self.run(self.python, "-c", works, timeout=120) == 0:
            return True
        if self.venv.exists():
            self.say("  The old environment doesn't work any more, so there's a new one.")
            shutil.rmtree(self.venv, ignore_errors=True)
        return self.run(sys.executable, "-m", "venv", self.venv) == 0 and self.python.exists()

    def packages(self, name: str) -> bool:
        for turn in range(1, TRIES + 1):
            if self.run(
                self.python, "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
                "--retries", "5", "-r", self.app / name,
            ) == 0:  # fmt: skip
                return True
            if turn < TRIES:
                self.say("  That didn't work. Once more.")
                time.sleep(3)
        return False


def main() -> int:
    setup = Setup(Path(sys.argv[1]).resolve())
    setup.say("1 of 3: a place for the game's own packages")
    if not setup.environment():
        setup.say("That couldn't be made. An antivirus program may be holding it back.")
        return 1
    setup.say("2 of 3: the packages (a minute or two the first time)")
    if not setup.packages("requirements.txt"):
        setup.say("They couldn't be fetched. Is the internet there? Then run the setup again.")
        return 2
    if setup.run(setup.python, "-c", "import fastapi, uvicorn, sqlmodel, pypdf, pydantic_settings") != 0:
        setup.say("They're here, but they don't load.")
        return 3
    setup.say("3 of 3: the Game Master's voice")
    if not setup.packages("requirements-voice.txt"):
        setup.say("  It couldn't be fetched. The game works without it, and you can try again in the game.")
    setup.say("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
