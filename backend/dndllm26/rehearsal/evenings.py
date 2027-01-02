"""The evenings that the bot has played, to read. The stage is thrown away, and its stories used to go with it."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

SHELF = 12  # evenings: the newest ones
WHO = {"DM": "gm", "Player": "player", "Roll": "roll", "System": "note"}


@dataclass(slots=True)
class Evening:
    number: int
    title: str
    hero: str
    by: str  # what kind of player it was
    moves: int
    lines: list[dict[str, str]] = field(default_factory=list)  # who, and what
    end: str = ""  # what the hero had and was at the end


class Evenings:
    def __init__(self, file: Path | None) -> None:
        self._file = file
        self.all: list[Evening] = []
        if file is not None and file.is_file():
            try:
                told = json.loads(file.read_text(encoding="utf-8"))
                self.all = [
                    Evening(**{key: one[key] for key in Evening.__slots__ if key in one})
                    for one in told
                ]
            except (OSError, ValueError, TypeError, KeyError):
                logger.warning("The evenings can't be read, so the shelf is empty")

    def add(
        self, title: str, hero: str, by: str, turns: Iterable[dict[str, Any]], end: str = ""
    ) -> None:
        """What was said at the table, in order. An evening without a single move isn't one."""
        lines = [
            {"who": WHO[str(turn["speaker"])], "text": str(turn["content"]).strip()}
            for turn in turns
            if str(turn.get("speaker")) in WHO
            and str(turn.get("content") or "").strip()
            and not str(turn["content"]).startswith("Campaign created.")
        ]
        moves = sum(one["who"] == "player" for one in lines)
        if not moves:
            return
        number = max((one.number for one in self.all), default=0) + 1
        self.all = [*self.all, Evening(number, title, hero, by, moves, lines, end)][-SHELF:]
        if self._file is None:
            return
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            told = json.dumps([asdict(one) for one in self.all], ensure_ascii=False)
            self._file.write_text(told, encoding="utf-8")
        except OSError:
            logger.warning("The evening couldn't be kept", exc_info=True)

    @staticmethod
    def how_they_are(detail: dict[str, Any]) -> str:
        """ "Level 1, 7 of 9 HP. In the pack: dagger, 15 gp." """
        hero = next(
            (one for one in detail.get("characters") or [] if one.get("role") == "protagonist"),
            None,
        )
        if hero is None:
            return ""
        states = ", ".join(map(str, json.loads(hero.get("conditions_json") or "[]")))
        pack = ", ".join(map(str, json.loads(hero.get("inventory_json") or "[]"))) or "nothing"
        return f"Level {hero.get('level')}, {hero.get('current_hp')} of {hero.get('max_hp')} HP{f' ({states})' if states else ''}. In the pack: {pack}."

    def shelf(self) -> list[dict[str, Any]]:
        return [
            {"number": one.number, "title": one.title, "hero": one.hero, "by": one.by, "moves": one.moves}
            for one in reversed(self.all)
        ]  # fmt: skip

    def read(self, number: int) -> dict[str, Any] | None:
        return next((asdict(one) for one in self.all if one.number == number), None)
