"""Tavernlight desktop helpers.

* Serves the built interface from the API port, so the installed app is one
  Python process with no Node or Bun.
* Tracks request activity so the launcher can close the app after it has been
  idle (the window was closed) for a while.
* Lets the launcher's "Stop" shortcut ask the running app to exit.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

APP_NAME = "Tavernlight"
UPDATE_REPO = os.environ.get("TAVERNLIGHT_UPDATE_REPO", "SnookC/tavernlight")
UPDATE_BRANCH = "main"
APP_DIR = Path(__file__).resolve().parents[2]


def app_version() -> str:
    try:
        return json.loads((APP_DIR / "version.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "0.0.0"


def _version_tuple(value: str) -> tuple[int, ...]:
    parts = []
    for piece in value.strip().lstrip("v").split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def is_newer(remote: str, local: str) -> bool:
    return _version_tuple(remote) > _version_tuple(local)


_update_cache: dict[str, object] = {}
_pending_update = False


def check_for_update(force: bool = False) -> dict[str, object]:
    """Read version.json from the GitHub repo. Cached for an hour."""
    now = time.monotonic()
    if not force and _update_cache and now - float(_update_cache["at"]) < 3600:  # type: ignore[arg-type]
        return dict(_update_cache["result"])  # type: ignore[arg-type]
    local = app_version()
    url = os.environ.get("TAVERNLIGHT_UPDATE_VERSION_URL") or (
        f"https://raw.githubusercontent.com/{UPDATE_REPO}/{UPDATE_BRANCH}/version.json"
    )
    result: dict[str, object] = {"current": local, "available": False, "latest": local}
    try:
        with urllib.request.urlopen(url + f"?t={int(time.time())}", timeout=6) as response:
            remote = json.loads(response.read(64_000).decode("utf-8"))
        latest = str(remote.get("version", "0.0.0"))
        result.update(
            latest=latest,
            available=is_newer(latest, local),
            notes=str(remote.get("notes", ""))[:500],
        )
    except Exception as exc:  # offline, repo not set up yet, etc.
        result["error"] = f"Could not check for updates ({type(exc).__name__})."
    _update_cache.update(at=now, result=result)
    return dict(result)


UPDATE_BLOCKED = (
    "The update couldn't start. Your antivirus may have blocked Tavernlight's updater. "
    "Your game is unchanged; you can also update by running the newest TavernlightSetup."
)


def _windowless_python() -> Path:
    pythonw = Path(sys.executable)
    if pythonw.name.lower() == "python.exe" and (pythonw.parent / "pythonw.exe").exists():
        pythonw = pythonw.parent / "pythonw.exe"
    return pythonw


def _update_error_file() -> Path:
    return APP_DIR.parent / "data" / "update-error.txt"


def take_update_error() -> str | None:
    """The last update failure, shown to the player once."""
    path = _update_error_file()
    try:
        message = path.read_text(encoding="utf-8").strip()
        path.unlink()
    except OSError:
        return None
    return message or None


def run_pending_update() -> None:
    """Called by the launcher after the server stops. Starts the updater and returns.

    The updater runs from Tavernlight's own folder (never Windows' Temp folder, which
    antivirus treats as suspicious), outside the app folder it replaces. If it can't
    start, Tavernlight reopens unchanged and tells the player why.
    """
    if not _pending_update:
        return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    home = APP_DIR.parent
    try:
        runner = home / "updater" / "tavernlight_updater.py"
        runner.parent.mkdir(parents=True, exist_ok=True)
        runner.write_bytes((APP_DIR / "updater.py").read_bytes())
        subprocess.Popen(
            [
                str(_windowless_python()),
                str(runner),
                "--app",
                str(APP_DIR),
                "--repo",
                UPDATE_REPO,
                "--branch",
                UPDATE_BRANCH,
                "--wait-pid",
                str(os.getpid()),
            ],
            creationflags=flags,
            close_fds=True,
            cwd=str(home),  # never hold the app folder open while it is replaced
        )
    except OSError:
        try:
            _update_error_file().parent.mkdir(parents=True, exist_ok=True)
            _update_error_file().write_text(UPDATE_BLOCKED, encoding="utf-8")
        except OSError:
            pass
        subprocess.Popen(
            [str(_windowless_python()), str(APP_DIR / "launcher.pyw")],
            creationflags=flags,
            close_fds=True,
            cwd=str(APP_DIR),
        )


class ActivityTracker:
    """Thread-safe count of in-flight requests and time of the last one."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active = 0
        self._last = time.monotonic()
        self.played_at = -1e9  # when the player last did something, and not a rehearsal

    def begin(self) -> None:
        with self._lock:
            self._active += 1
            self._last = time.monotonic()

    def end(self) -> None:
        with self._lock:
            self._active = max(0, self._active - 1)
            self._last = time.monotonic()

    def idle_seconds(self) -> float:
        """Seconds since the last request finished; 0 while any request is open."""
        with self._lock:
            if self._active:
                return 0.0
            return time.monotonic() - self._last


activity = ActivityTracker()
_shutdown_callback: Callable[[], None] | None = None


def set_shutdown_callback(callback: Callable[[], None] | None) -> None:
    global _shutdown_callback
    _shutdown_callback = callback


class ActivityMiddleware:
    """Pure ASGI so streamed narration counts as active until it ends."""

    def __init__(self, app) -> None:  # type: ignore[no-untyped-def]
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        plays = scope["method"] not in {"GET", "HEAD", "OPTIONS"} and not scope["path"].startswith(
            "/api/rehearsal"
        )
        if getattr(getattr(scope.get("app"), "state", None), "on_stage", False):
            plays = False
        if plays:
            activity.played_at = time.monotonic()
        activity.begin()
        try:
            await self.app(scope, receive, send)
        finally:
            activity.end()
            if plays:
                activity.played_at = time.monotonic()


router = APIRouter(tags=["desktop"])


@router.get("/desktop/alive")
async def alive(request: Request) -> JSONResponse:
    settings = request.app.state.settings
    vault = settings.resolved_vault_dir
    return JSONResponse(
        {
            "app": APP_NAME,
            "version": app_version(),
            "vault_dir": str(vault) if vault else None,
            "can_quit": bool(_shutdown_callback),
            "update_error": take_update_error(),
        }
    )


@router.get("/desktop/update")
async def update_status(force: bool = False) -> JSONResponse:
    import asyncio

    return JSONResponse(await asyncio.to_thread(check_for_update, force))


@router.post("/desktop/update")
async def install_update() -> JSONResponse:
    global _pending_update
    if _shutdown_callback is None:
        raise HTTPException(status_code=409, detail="Updates install from the desktop app only.")
    import asyncio

    status = await asyncio.to_thread(check_for_update, True)
    if not status.get("available"):
        raise HTTPException(status_code=409, detail="You already have the latest version.")
    _pending_update = True
    _shutdown_callback()
    return JSONResponse({"status": "updating", "version": status["latest"]})


@router.post("/desktop/shutdown")
async def shutdown() -> JSONResponse:
    if _shutdown_callback is None:
        raise HTTPException(
            status_code=409, detail="This copy was not started by the desktop launcher."
        )
    _shutdown_callback()
    return JSONResponse({"status": "stopping"})


def mount_interface(app: FastAPI, dist: Path) -> bool:
    """Serve the built single-page interface if it exists. Call after API routes."""
    index = dist / "index.html"
    if not index.is_file():
        return False
    dist = dist.resolve()
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get("/{full_path:path}", include_in_schema=False)
    async def interface(full_path: str = "") -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found.")
        if full_path:
            candidate = (dist / full_path).resolve()
            if candidate.is_file() and dist in candidate.parents:
                return FileResponse(candidate)
        return FileResponse(index)

    return True
