"""Tavernlight desktop launcher.

Started by the desktop icon with pythonw.exe, so no console window appears.

* If Tavernlight is already running, it just opens another window.
* Otherwise it starts the game server inside this process, opens the game in
  its own app window (Microsoft Edge app mode, or the default browser), and
  closes itself after the window has been closed for a while.

Run with --stop to close a running copy.
"""

from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

APP_DIR = Path(__file__).resolve().parent
HOME = APP_DIR.parent  # %LOCALAPPDATA%\Tavernlight
DATA_DIR = Path(os.environ.get("TAVERNLIGHT_DATA", HOME / "data"))
PORT = int(os.environ.get("TAVERNLIGHT_PORT", "8765"))
URL = f"http://127.0.0.1:{PORT}"
IDLE_MINUTES = float(os.environ.get("TAVERNLIGHT_IDLE_MINUTES", "10"))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def documents_dir() -> Path:
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            buffer = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            # CSIDL_PERSONAL = 5 (Documents, follows OneDrive redirection)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0:
                return Path(buffer.value)
        except Exception:
            pass
    return Path.home() / "Documents"


def load_user_settings() -> None:
    """data\\settings.env holds the player's own overrides (KEY=value lines)."""
    path = DATA_DIR / "settings.env"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "# Tavernlight settings. One KEY=value per line. Restart Tavernlight after editing.\n"
            "# Examples:\n"
            "# OLLAMA_CHAT_MODEL=qwen2.5:14b\n"
            "# VAULT_DIR=C:\\Users\\you\\Documents\\My Other Vault\n",
            encoding="utf-8",
        )
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def configure_environment() -> None:
    load_user_settings()
    defaults = {
        "API_HOST": "127.0.0.1",
        "API_PORT": str(PORT),
        "API_RELOAD": "false",
        "DATABASE_URL": f"sqlite:///{(DATA_DIR / 'tavernlight.db').as_posix()}",
        "UPLOAD_DIR": str(DATA_DIR / "uploads"),
        "LORE_INDEX_DIR": str(DATA_DIR / "lore"),
        "VOICE_DIR": str(DATA_DIR / "voice"),
        "STORYTELLER_DIR": str(HOME / "storyteller"),
        "REHEARSAL_DIR": str(DATA_DIR / "rehearsal"),
        "FRONTEND_DIST": str(APP_DIR / "frontend" / "dist"),
        "VAULT_DIR": str(documents_dir() / "Tavernlight Vault"),
        "OLLAMA_CHAT_MODEL": "qwen2.5:14b",
        "OLLAMA_UTILITY_MODEL": "qwen2.5:14b",
        "OLLAMA_EMBED_MODEL": "nomic-embed-text",
        "LLM_TIMEOUT_SECONDS": "240",
    }
    for key, value in defaults.items():
        os.environ.setdefault(key, value)
    sys.path.insert(0, str(APP_DIR / "backend"))


def setup_logging() -> logging.Logger:
    logs = DATA_DIR / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    stream = open(logs / "tavernlight-console.log", "a", encoding="utf-8", buffering=1)
    # pythonw has no console: send stray prints to a file instead of nowhere.
    if sys.stdout is None or not sys.stdout.isatty():
        sys.stdout = stream
    if sys.stderr is None or not sys.stderr.isatty():
        sys.stderr = stream
    handler = RotatingFileHandler(logs / "launcher.log", maxBytes=1_000_000, backupCount=2,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log = logging.getLogger("tavernlight.launcher")
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return log


def already_running() -> bool:
    try:
        with urllib.request.urlopen(f"{URL}/api/desktop/alive", timeout=2) as response:
            return json.load(response).get("app") == "Tavernlight"
    except Exception:
        return False


def find_edge() -> str | None:
    candidates = [shutil.which("msedge")]
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.environ.get("LOCALAPPDATA")):
        if base:
            candidates.append(str(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"))
    return next((c for c in candidates if c and Path(c).exists()), None)


def open_window() -> None:
    edge = find_edge()
    if edge:
        profile = DATA_DIR / "window"
        subprocess.Popen(
            [edge, f"--app={URL}", "--start-maximized", f"--user-data-dir={profile}",
             "--no-first-run", "--disable-features=Translate"],
            creationflags=NO_WINDOW,
        )
    else:
        webbrowser.open(URL)


def stop_running_copy() -> None:
    request = urllib.request.Request(f"{URL}/api/desktop/shutdown", method="POST", data=b"")
    try:
        urllib.request.urlopen(request, timeout=5).read()
    except Exception:
        pass


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    log = setup_logging()
    if "--stop" in sys.argv:
        stop_running_copy()
        return 0
    if already_running():
        open_window()
        return 0

    configure_environment()
    import uvicorn

    from dndllm26 import desktop
    from dndllm26.main import create_app

    app = create_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_config=None,
                            proxy_headers=False, server_header=False, ws="none",
                            limit_concurrency=32, timeout_graceful_shutdown=5)
    server = uvicorn.Server(config)

    def request_stop() -> None:
        log.info("Stop requested")
        server.should_exit = True

    desktop.set_shutdown_callback(request_stop)

    def open_when_ready() -> None:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and not server.should_exit:
            if server.started:
                open_window()
                return
            time.sleep(0.2)
        log.error("Server did not start within 60 seconds")

    def idle_watch() -> None:
        while not server.should_exit:
            time.sleep(15)
            if IDLE_MINUTES > 0 and desktop.activity.idle_seconds() > IDLE_MINUTES * 60:
                log.info("No open window for %s minutes; closing", IDLE_MINUTES)
                server.should_exit = True

    threading.Thread(target=open_when_ready, daemon=True).start()
    threading.Thread(target=idle_watch, daemon=True).start()
    log.info("Starting Tavernlight %s on %s", desktop.app_version(), URL)
    try:
        server.run()
    except Exception:
        log.exception("Tavernlight stopped with an error")
        return 1
    log.info("Tavernlight stopped")
    desktop.run_pending_update()
    return 0


if __name__ == "__main__":
    sys.exit(main())
