"""The program that runs the storyteller: Ollama (MIT License), in the game's own folder and on the game's own
port, so that nobody has to install it. A player who has Ollama already keeps using theirs."""

from __future__ import annotations

import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from dndllm26.storyteller.pc import Card

logger = logging.getLogger(__name__)

VERSION = "0.40.26"
RELEASE = f"https://github.com/ollama/ollama/releases/download/v{VERSION}/"
SUMS = RELEASE + "sha256sum.txt"
PORT = 11535
OWN = f"http://127.0.0.1:{PORT}"
NAME = "ollama.exe" if sys.platform == "win32" else "ollama"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Part:
    """One file to bring."""

    def __init__(self, name: str, size: int) -> None:
        self.name, self.size, self.url = name, size, RELEASE + name


MAIN = Part("ollama-windows-amd64.zip", 1_690_000_000)
FOR_AMD = Part("ollama-windows-amd64-rocm.zip", 329_000_000)
UNPACKED = 3  # times as big as what's brought, at most


def parts(card: Card | None) -> list[Part]:
    return [MAIN, FOR_AMD] if card is not None and card.maker == "amd" else [MAIN]


def _not_for(card: Card | None, member: str) -> bool:
    """Gigabytes for another maker's card stay in the box."""
    folders = member.casefold().split("/")
    return (
        card is not None
        and card.maker in {"amd", "intel"}
        and any(one.startswith(("cuda", "mlx_cuda")) for one in folders)
    )


def unpack(files: list[Path], into: Path, card: Card | None) -> None:
    """Next to where it goes first, and then in one move, so that half an engine never looks like a whole one."""
    beside = into.with_name(into.name + ".new")
    shutil.rmtree(beside, ignore_errors=True)
    beside.mkdir(parents=True)
    for file in files:
        with zipfile.ZipFile(file) as box:
            for member in box.infolist():
                target = (beside / member.filename).resolve()
                if beside.resolve() not in target.parents and target != beside.resolve():
                    raise ValueError(f"An unsafe path in {file.name}: {member.filename}")
                if not _not_for(card, member.filename):
                    box.extract(member, beside)
    if not (beside / NAME).is_file():
        raise ValueError(f"There's no {NAME} in {files[0].name}.")
    shutil.rmtree(into, ignore_errors=True)
    beside.rename(into)


def installed_elsewhere() -> Path | None:
    """The player's own Ollama, if there is one."""
    found = shutil.which("ollama")
    if found:
        return Path(found)
    local = os.environ.get("LOCALAPPDATA")
    usual = Path(local) / "Programs" / "Ollama" / "ollama.exe" if local else None
    return usual if usual is not None and usual.is_file() else None


class Engine:
    """The running program. It ends with the game, whatever happens to the game."""

    def __init__(self, home: Path) -> None:
        self.home = home
        self.folder = home / "engine"
        self._process: subprocess.Popen[bytes] | None = None
        self._leash: object | None = None

    @property
    def program(self) -> Path:
        return self.folder / NAME

    @property
    def models(self) -> Path:
        """Our own shelf, unless the player has one with storytellers on it already: nobody needs the same nine
        gigabytes twice."""
        theirs = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models")
        return theirs if (theirs / "manifests").is_dir() else self.home / "models"

    @property
    def here(self) -> bool:
        return self.program.is_file()

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self, program: Path | None = None, *, url: str = OWN) -> None:
        """Our own, or the player's, which then keeps its own models and its own address."""
        if self.running:
            return
        own = program is None
        surroundings = {**os.environ, "OLLAMA_HOST": url.removeprefix("http://")}
        if own:
            shelf = self.models
            shelf.mkdir(parents=True, exist_ok=True)
            surroundings |= {"OLLAMA_MODELS": str(shelf), "OLLAMA_NO_CLOUD": "1", "OLLAMA_NOPRUNE": "1"}  # fmt: skip
        self.home.mkdir(parents=True, exist_ok=True)
        with open(self.home / "engine.log", "ab" if self._small_log() else "wb") as log:
            self._process = subprocess.Popen(
                [str(program or self.program), "serve"],
                env=surroundings, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                creationflags=NO_WINDOW, cwd=str(self.home),
            )  # fmt: skip
        self._leash = _leash(self._process)
        logger.info("Started the storyteller's engine (%s)", "own" if own else "the player's")

    def _small_log(self) -> bool:
        try:
            return (self.home / "engine.log").stat().st_size < 2_000_000
        except OSError:
            return False

    def stop(self) -> None:
        process, self._process = self._process, None
        if process is None or process.poll() is not None:
            self._leash = None
            return
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        _let_go(self._leash)
        self._leash = None


def _leash(process: subprocess.Popen[bytes]) -> object | None:
    """Windows ends everything in a "job" when the last handle on it closes, also when the game crashes, and
    whatever the engine has started itself ends with it. Nobody finds nine gigabytes of storyteller on
    their graphics card in the morning."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD),
            ]  # fmt: skip

        class Extended(ctypes.Structure):
            _fields_ = [
                ("Basic", Basic), ("IoInfo", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]  # fmt: skip

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        job = kernel.CreateJobObjectW(None, None)
        limits = Extended()
        limits.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if (
            not job
            or not kernel.SetInformationJobObject(
                job, 9, ctypes.byref(limits), ctypes.sizeof(limits)
            )
            or not kernel.AssignProcessToJobObject(job, int(process._handle))  # type: ignore[attr-defined]
        ):
            return None
        return job
    except Exception:
        logger.warning("Could not tie the engine to the game", exc_info=True)
        return None


def _let_go(job: object | None) -> None:
    if job is None or sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32")
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle(job)
