"""An audition. Another storyteller tells the very same scenes, and what can be counted is counted: the mistakes, the words
and the seconds. What can't be, the player reads and decides, without being told which is which."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
import json
import logging
from pathlib import Path
from typing import Any

from dndllm26.rehearsal.lessons import Tally, paired_by_luck
from dndllm26.rehearsal.slips import KIND, Scene

logger = logging.getLogger(__name__)

SCENES = 20  # that both of them tell
ENOUGH = 10  # fewer say nothing
EVENINGS = 5  # at most, until there are so many
TO_READ = 4  # pairs for the player
KEPT = 8  # auditions, one for each storyteller
SURE = 0.1


@dataclass(slots=True)
class Audition:
    model: str
    beside: str  # who tells the stories now
    when: str
    scenes: int
    bad: int  # scenes with something wrong in them
    bad_beside: int
    words: int  # in a scene, when the game has mended it
    words_beside: int
    seconds: float  # for a scene
    seconds_beside: float
    verdict: str = ""
    wrong: list[tuple[str, int, int]] = field(
        default_factory=list
    )  # the mistake, theirs, and the other's


class Auditions:
    def __init__(self, file: Path | None) -> None:
        self._file = file
        self.all: list[Audition] = []
        if file is not None and file.is_file():
            try:
                told = json.loads(file.read_text(encoding="utf-8"))
                self.all = [Audition(**{key: one[key] for key in Audition.__slots__ if key in one}) for one in told]  # fmt: skip
            except (OSError, ValueError, TypeError, KeyError):
                logger.warning("The auditions can't be read, so there are none")

    def keep(self, one: Audition) -> None:
        self.all = [one, *(old for old in self.all if old.model != one.model)][:KEPT]
        if self._file is None:
            return
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            self._file.write_text(json.dumps(self.told(), ensure_ascii=False), encoding="utf-8")
        except OSError:
            logger.warning("The audition couldn't be kept", exc_info=True)

    def told(self) -> list[dict[str, Any]]:
        return [asdict(one) for one in self.all]


def different_scenes(scenes: Sequence[Scene], most: int = SCENES) -> list[Scene]:
    """The newest ones, one for each move."""
    found: dict[str, Scene] = {}
    for scene in reversed(scenes):
        found.setdefault(scene.action.casefold(), scene)
    return list(found.values())[:most]


def verdict(theirs: Tally, mine: Tally) -> str:
    """In one plain sentence, and no more sure of itself than it may be."""
    if min(theirs.scenes, mine.scenes) < ENOUGH:
        return "Too few scenes to say anything."
    gains = [was - now for was, now in zip(mine.spoilt, theirs.spoilt, strict=False)]
    if paired_by_luck(gains) <= SURE:
        quality = "It makes clearly fewer mistakes"
    elif paired_by_luck([-one for one in gains]) <= SURE:
        quality = "It makes clearly more mistakes"
    else:
        quality = "It makes about as many mistakes"
    pace = (mine.seconds / mine.scenes) / max(0.1, theirs.seconds / theirs.scenes)
    speed = (
        f"and it's {pace:.1f} times as fast" if pace >= 1.25
        else f"and it takes {1 / pace:.1f} times as long" if pace <= 0.8
        else "and it's about as fast"
    )  # fmt: skip
    short = (
        ". Its scenes are much shorter" if theirs.length < 0.7 * mine.length
        else ". Its scenes are much longer" if theirs.length > 1.4 * mine.length else ""
    )  # fmt: skip
    return f"{quality}, {speed}{short}."


def outcome(model: str, beside: str, when: str, theirs: Tally, mine: Tally) -> Audition:
    of = max(1, theirs.scenes)
    both = Counter(theirs.wrong) + Counter(mine.wrong)
    return Audition(
        model, beside, when, theirs.scenes, theirs.bad, mine.bad, round(theirs.length), round(mine.length),
        round(theirs.seconds / of, 1), round(mine.seconds / max(1, mine.scenes), 1), verdict(theirs, mine),
        [(KIND[key].name, theirs.wrong[key], mine.wrong[key]) for key, _ in both.most_common(6) if key in KIND],
    )  # fmt: skip
