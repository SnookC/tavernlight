"""What this PC has got: the graphics card and its memory, and how much room there is on the disk."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import sys

GB = 1_000_000_000
GIB = 1024**3
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True, slots=True)
class Card:
    name: str
    memory: int  # bytes

    @property
    def maker(self) -> str:
        """ "nvidia", "amd", "intel", or nothing that's known."""
        name = self.name.casefold()
        if any(word in name for word in ("nvidia", "geforce", "quadro", "rtx", "gtx")):
            return "nvidia"
        if any(word in name for word in ("amd", "radeon", "ati ")):
            return "amd"
        return "intel" if "intel" in name or "arc" in name.split() else ""

    @property
    def gigabytes(self) -> int:
        """As it says on the box."""
        return round(self.memory / GIB)


def _from_registry() -> list[Card]:
    """Every display driver writes its card's real memory down here. (The usual way to ask Windows
    stops counting at 4 GB.)"""
    import winreg

    found = []
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    for number in range(24):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{base}\{number:04d}") as key:  # type: ignore[attr-defined]
                name = str(winreg.QueryValueEx(key, "DriverDesc")[0])  # type: ignore[attr-defined]
                memory = 0
                for value in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                    try:
                        told = winreg.QueryValueEx(key, value)[0]  # type: ignore[attr-defined]
                    except OSError:
                        continue
                    memory = (
                        int.from_bytes(told, "little") if isinstance(told, bytes) else int(told)
                    )
                    if memory > 0:
                        break
                found.append(Card(name, memory))
        except (OSError, ValueError, TypeError):
            continue
    return found


def _from_nvidia() -> list[Card]:
    try:
        told = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8, creationflags=NO_WINDOW,
        ).stdout  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for line in told.splitlines():
        name, _, memory = line.rpartition(",")
        if name.strip() and memory.strip().isdigit():
            found.append(Card(name.strip(), int(memory) * 1024**2))
    return found


def best_card() -> Card | None:
    """The card with the most memory, which is the one that the storyteller will use."""
    found = []
    if sys.platform == "win32":
        try:
            found = _from_registry()
        except Exception:
            found = []
    found = found or _from_nvidia()
    found = [card for card in found if card.memory > 0]
    return max(found, key=lambda card: card.memory, default=None)


def free_space(where: Path) -> int:
    """Bytes left on the disk that `where` is, or will be, on."""
    while not where.exists() and where.parent != where:
        where = where.parent
    try:
        return shutil.disk_usage(where).free
    except OSError:
        return 0
