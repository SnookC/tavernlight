"""The same scene told in two ways, for the player to say which is better. The count of mistakes can't say that: it only
knows the mistakes that it looks for. Nobody is told which is which until they've chosen."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import logging
from pathlib import Path
import random
from typing import Any, Literal

logger = logging.getLogger(__name__)

WAITING = 12  # at most, for somebody to read them
Choice = Literal["a", "b", "same"]


@dataclass(slots=True)
class Pair:
    number: int
    way: str  # what was different
    model: str
    action: str  # what the player did
    plain: str
    changed: str
    swapped: bool  # whether the changed one is A
    taken: list[str] = field(default_factory=list)  # the sentences that were taken back
    said: str = ""  # "changed", "plain" or "same"


class Pairs:
    def __init__(self, file: Path | None, chance: random.Random | None = None) -> None:
        self._file = file
        self._chance = chance or random.Random()
        self.all: list[Pair] = []
        if file is not None and file.is_file():
            try:
                told = json.loads(file.read_text(encoding="utf-8"))
                self.all = [Pair(**{key: one[key] for key in Pair.__slots__ if key in one}) for one in told]  # fmt: skip
            except (OSError, ValueError, TypeError, AttributeError):
                logger.warning("The pairs of scenes can't be read, so there are none")

    def add(
        self, way: str, model: str, action: str, plain: str, changed: str, taken: list[str]
    ) -> None:
        plain, changed = plain.strip(), changed.strip()
        if not plain or not changed or plain == changed:
            return
        number = max((one.number for one in self.all), default=0) + 1
        self.all.append(
            Pair(number, way, model, action, plain, changed, self._chance.random() < 0.5, taken[:6])
        )
        waiting = [one for one in self.all if not one.said]
        for one in waiting[:-WAITING]:  # the newest ones are about how it tells now
            self.all.remove(one)
        self._write()

    def waiting(self, model: str) -> list[dict[str, Any]]:
        """Without a word about which is which."""
        return [
            {"number": one.number, "action": one.action,
             "a": one.changed if one.swapped else one.plain, "b": one.plain if one.swapped else one.changed}
            for one in reversed(self.all) if not one.said and one.model == model
        ]  # fmt: skip

    def judge(self, number: int, choice: Choice) -> dict[str, Any] | None:
        pair = next((one for one in self.all if one.number == number), None)
        if pair is None:
            return None
        changed = "a" if pair.swapped else "b"
        pair.said = "same" if choice == "same" else "changed" if choice == changed else "plain"
        self._write()
        return {"number": number, "changed": changed, "way": pair.way, "taken": pair.taken}

    def verdict(self, model: str) -> list[dict[str, Any]]:
        """How often each way was liked better."""
        found: dict[str, dict[str, Any]] = {}
        for one in self.all:
            if one.said and one.model == model:
                mine = found.setdefault(one.way, {"way": one.way, "changed": 0, "plain": 0, "same": 0})  # fmt: skip
                mine[one.said] += 1
        return list(found.values())

    def _write(self) -> None:
        if self._file is None:
            return
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            self._file.write_text(
                json.dumps([asdict(one) for one in self.all], ensure_ascii=False), encoding="utf-8"
            )
        except OSError:
            logger.warning("The pairs of scenes couldn't be kept", exc_info=True)
