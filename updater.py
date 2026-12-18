"""Tavernlight updater.

Started by the app (from a copy in the temp folder) after the player clicks
Update. It waits for Tavernlight to close, downloads the newest version from
GitHub, swaps it in, installs any new Python packages and reopens the app.
If anything fails, the previous version is put back and reopened. Saves, the
vault and settings live outside the app folder and are never touched.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
REQUIRED = ("version.json", "launcher.pyw", "updater.py", "requirements.txt",
            "backend/dndllm26/main.py", "frontend/dist/index.html")
MAX_DOWNLOAD = 200 * 1024 * 1024


def message(text: str, error: bool = False) -> None:
    logging.info("MESSAGE: %s", text)
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, text, "Tavernlight update",
                                             0x10 if error else 0x40)
        except Exception:
            pass


def wait_for_exit(pid: int, port: int, timeout: float = 90) -> None:
    deadline = time.monotonic() + timeout
    if sys.platform == "win32" and pid:
        import ctypes

        SYNCHRONIZE = 0x00100000
        handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if handle:
            ctypes.windll.kernel32.WaitForSingleObject(handle, int(timeout * 1000))
            ctypes.windll.kernel32.CloseHandle(handle)
    while time.monotonic() < deadline:
        with socket.socket() as probe:
            probe.settimeout(0.5)
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                break
        time.sleep(0.5)
    time.sleep(1.5)  # let Windows release file handles


def download(repo: str, branch: str) -> bytes:
    url = os.environ.get("TAVERNLIGHT_UPDATE_ZIP_URL") or (
        f"https://codeload.github.com/{repo}/zip/refs/heads/{branch}")
    logging.info("Downloading %s", url)
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise RuntimeError("The download was larger than expected.")
    return data


def extract(data: bytes, into: Path) -> Path:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for member in archive.namelist():
            target = (into / member).resolve()
            if into.resolve() not in target.parents and target != into.resolve():
                raise RuntimeError(f"Unsafe path in download: {member}")
        archive.extractall(into)
    roots = [p for p in into.iterdir() if p.is_dir()]
    if len(roots) != 1:
        raise RuntimeError("The download did not have the expected layout.")
    root = roots[0]
    missing = [item for item in REQUIRED if not (root / item).exists()]
    if missing:
        raise RuntimeError("The download is missing: " + ", ".join(missing))
    json.loads((root / "version.json").read_text(encoding="utf-8"))
    return root


def venv_python(home: Path, windowless: bool) -> Path:
    if sys.platform == "win32":
        return home / "venv" / "Scripts" / ("pythonw.exe" if windowless else "python.exe")
    return home / "venv" / "bin" / "python"


def install_requirements(home: Path, app: Path) -> None:
    python = venv_python(home, windowless=False)
    if not python.exists():
        logging.warning("No venv at %s; skipping package install", python)
        return
    result = subprocess.run(
        [str(python), "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
         "-r", str(app / "requirements.txt")],
        capture_output=True, text=True, creationflags=NO_WINDOW, timeout=900,
    )
    logging.info("pip output:\n%s\n%s", result.stdout[-4000:], result.stderr[-4000:])
    if result.returncode != 0:
        raise RuntimeError("Installing the new version's packages failed.")
    voice = app / "requirements-voice.txt"
    if voice.exists():
        # Optional add-on: the game works without it, so a failure here never blocks the update.
        extra = subprocess.run(
            [str(python), "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
             "-r", str(voice)],
            capture_output=True, text=True, creationflags=NO_WINDOW, timeout=900,
        )
        logging.info("voice add-on install exit %s\n%s", extra.returncode, extra.stderr[-2000:])


def relaunch(home: Path, app: Path) -> None:
    python = venv_python(home, windowless=True)
    if not python.exists():
        python = Path(sys.executable)
    subprocess.Popen([str(python), str(app / "launcher.pyw")], cwd=str(app),
                     creationflags=NO_WINDOW, close_fds=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--app", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--branch", default="main")
    parser.add_argument("--wait-pid", type=int, default=0)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-relaunch", action="store_true")
    args = parser.parse_args()

    app = Path(args.app).resolve()
    home = app.parent
    logs = home / "data" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=logs / "updater.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")

    wait_for_exit(args.wait_pid, args.port)
    backup = home / f"app.old-{int(time.time())}"
    swapped = False
    staging: Path | None = None
    try:
        data = download(args.repo, args.branch)
        staging = Path(tempfile.mkdtemp(prefix="tavernlight-update-", dir=home))
        new_root = extract(data, staging)
        old_version = json.loads((app / "version.json").read_text(encoding="utf-8"))["version"]
        new_version = json.loads((new_root / "version.json").read_text(encoding="utf-8"))["version"]
        logging.info("Updating %s -> %s", old_version, new_version)

        os.replace(app, backup)
        swapped = True
        shutil.move(str(new_root), str(app))
        shutil.rmtree(staging, ignore_errors=True)
        install_requirements(home, app)
        shutil.rmtree(backup, ignore_errors=True)
        logging.info("Update to %s finished", new_version)
    except Exception as exc:
        logging.exception("Update failed")
        if swapped:
            shutil.rmtree(app, ignore_errors=True)
            os.replace(backup, app)
            logging.info("Restored the previous version")
        message(f"The update could not be installed, so your current version was kept.\n\n{exc}",
                error=True)
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)
        for old in home.glob("tavernlight-update-*"):
            shutil.rmtree(old, ignore_errors=True)
    if not args.no_relaunch:
        relaunch(home, app)
    return 0


if __name__ == "__main__":
    sys.exit(main())
