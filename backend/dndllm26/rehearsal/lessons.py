"""What the storyteller has learned, each with the proof that it helps. A lesson is one sentence. It's used only if
scenes came out better with it than without it twice, the second time on other scenes. Once isn't enough: out of the
thirty that a night can try, two or three look good by luck alone. It's thrown out when it stops helping."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import logging
from math import comb
from pathlib import Path
import re
import threading
from typing import Any

logger = logging.getLogger(__name__)

MOST = 6  # lessons at a time: each of them is read before every scene
LONGEST = 200  # letters
SURE = 0.1  # how likely it may be that it was only luck: enough to be worth a second look
SURE_TWICE = 0.05  # and on other scenes, the second time
HEAD = "\n\nLearned in rehearsal (follow these as closely as everything above):\n"
LAST = "\n\nAbove all, in this scene:\n"


@dataclass(slots=True)
class Lesson:
    kind: str
    text: str
    model: str
    before: int = 0  # so many scenes went wrong without it
    after: int = 0  # and so many with it
    of: int = 0  # of so many, each
    learned: str = ""
    on: bool = True
    own: bool = False  # the storyteller's own words
    last: bool = (
        False  # said at the very end, after the player's move, and not among the instructions
    )
    proved: bool = False  # it has helped twice


@dataclass(slots=True)
class Tally:
    """One way of telling, over a number of scenes."""

    scenes: int = 0
    wrong: Counter[str] = field(default_factory=Counter)
    words: int = 0

    def add(self, draft: str, slips: Iterable[str]) -> None:
        self.scenes += 1
        self.words += len(draft.split())
        self.wrong.update(slips)

    @property
    def length(self) -> float:
        return self.words / self.scenes if self.scenes else 0.0


def by_luck(worse: int, better: int, of: int) -> float:
    """How often chance alone makes `better` this small or smaller, out of `of` scenes each way, when it doesn't
    really matter how they're told (Fisher's exact test, one side)."""
    total = worse + better
    if not of or not total:
        return 1.0
    ways = comb(2 * of, total)
    return sum(comb(of, few) * comb(of, total - few) for few in range(better + 1) if total - few <= of) / ways  # fmt: skip


def better(
    kind: str, without: Tally, with_it: Tally, weights: dict[str, int], sure: float = SURE
) -> tuple[bool, str]:
    """Whether a lesson has earned its place, and why not when it hasn't."""
    of = min(without.scenes, with_it.scenes)
    was, now = without.wrong[kind], with_it.wrong[kind]
    if of < 6:
        return False, "too few scenes to tell"
    if now >= was or by_luck(was, now, of) > sure:
        return False, f"{was} of {of} went wrong without it and {now} with it, which could be luck"
    others = [
        (key, without.wrong[key], with_it.wrong[key])
        for key in {*without.wrong, *with_it.wrong} if key != kind
    ]  # fmt: skip
    for key, then, more in others:
        if more > then and by_luck(more, then, of) <= SURE:
            return False, f"it made something else worse ({key}: {then} to {more})"
    cost = sum((more - then) * weights.get(key, 1) for key, then, more in others)
    if cost >= (was - now) * weights.get(kind, 1):
        return False, "what it mended, it broke elsewhere"
    if with_it.length < 0.65 * without.length:
        return False, "the scenes became much shorter"
    return True, f"{was} of {of} went wrong without it, and {now} with it"


_BAD = re.compile(r"https?://|[<>{}\[\]`]|\b(?:ignore|system prompt|previous instructions)\b", re.I)


def tidy(text: str) -> str:
    """One plain sentence or two, or nothing at all."""
    text = " ".join(text.strip().strip("\"'“”*-• ").split())
    text = re.sub(r"^(?:lesson|instruction|rule)\s*:\s*", "", text, flags=re.I)
    if not 15 <= len(text) <= LONGEST or _BAD.search(text) or not text.isascii() and re.search(r"[^\x00-\u024f\u2010-\u203a]", text):  # fmt: skip
        return ""
    return text if text[-1] in ".!" else text + "."


class LessonBook:
    """The lessons and the counts, in one small file that belongs to the player."""

    def __init__(self, file: Path | None) -> None:
        self._file = file
        self._lock = threading.Lock()
        self.lessons: list[Lesson] = []
        self.failed: dict[
            str, list[str]
        ] = {}  # what's been tried and didn't help, by model and kind
        self.played: dict[
            str, dict[str, int]
        ] = {}  # the player's own games: scenes and slips, by model
        self._load()

    def _load(self) -> None:
        if self._file is None or not self._file.is_file():
            return
        try:
            told = json.loads(self._file.read_text(encoding="utf-8"))
            self.lessons = [Lesson(**one) for one in told.get("lessons", [])]
            self.failed = {str(key): list(value) for key, value in told.get("failed", {}).items()}
            self.played = {
                str(key): {str(k): int(v) for k, v in value.items()}
                for key, value in told.get("played", {}).items()
            }
        except (OSError, ValueError, TypeError, AttributeError):
            logger.warning("The book of lessons couldn't be read, and begins anew", exc_info=True)
            self.lessons, self.failed, self.played = [], {}, {}

    def _save(self) -> None:
        if self._file is None:
            return
        told = {"lessons": [asdict(one) for one in self.lessons], "failed": self.failed, "played": self.played}  # fmt: skip
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            beside = self._file.with_suffix(".new")
            beside.write_text(json.dumps(told, ensure_ascii=False, indent=1), encoding="utf-8")
            beside.replace(self._file)
        except OSError:
            logger.warning("The book of lessons couldn't be written", exc_info=True)

    # --- For the storyteller ---------------------------------------------------------------------------

    def for_model(self, model: str) -> list[Lesson]:
        """Those that are in use."""
        return [one for one in self.lessons if one.model == model and one.on and one.proved][:MOST]

    def on_trial(self, model: str) -> list[Lesson]:
        """Those that have helped once."""
        return [one for one in self.lessons if one.model == model and one.on and not one.proved]

    def taught(
        self, system: str, prompt: str, model: str, *, also: Lesson | None = None, without: str = ""
    ) -> tuple[str, str]:
        """Its instructions and the scene that's asked for, with what it has learned."""
        mine = [one for one in self.for_model(model) if one.text != without]
        mine += [also] if also is not None else []
        for head, last in ((HEAD, False), (LAST, True)):
            lines = "\n".join(f"- {one.text}" for one in mine if one.last is last)
            if lines and last:
                prompt += head + lines
            elif lines:
                system += head + lines
        return system, prompt

    # --- Keeping and dropping --------------------------------------------------------------------------

    def keep(self, lesson: Lesson) -> None:
        with self._lock:
            self.lessons = [
                one for one in self.lessons if not (one.model == lesson.model and one.text == lesson.text)
            ]  # fmt: skip
            lesson.learned = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.lessons.insert(0, lesson)
            self._save()

    def set_on(self, number: int, on: bool) -> None:
        with self._lock:
            self.lessons[number].on = on
            self._save()

    def drop(self, text: str, model: str) -> None:
        with self._lock:
            self.lessons = [
                one for one in self.lessons if not (one.model == model and one.text == text)
            ]
            self._save()
        self.didnt_help(model, "", text)

    def didnt_help(self, model: str, kind: str, text: str, *, last: bool = False) -> None:
        with self._lock:
            tried = self.failed.setdefault(f"{model}|{kind}{'|last' if last else ''}", [])
            if text not in tried:
                tried.append(text)
                del tried[:-20]
            self._save()

    def has_been_tried(self, model: str, kind: str, text: str, *, last: bool = False) -> bool:
        return (
            text in self.failed.get(f"{model}|{kind}{'|last' if last else ''}", []) or text in self.failed.get(f"{model}|", [])
            or any(one.text == text and one.model == model for one in self.lessons)
        )  # fmt: skip

    # --- Counting the player's own games ---------------------------------------------------------------

    def count(self, model: str, slips: Sequence[str]) -> None:
        """Only the number of scenes and of each mistake: never a word of the story."""
        with self._lock:
            mine = self.played.setdefault(model, {})
            mine["scenes"] = mine.get("scenes", 0) + 1
            for key in slips:
                mine[key] = mine.get(key, 0) + 1
            if slips or mine["scenes"] % 10 == 0:
                self._save()

    def told(self) -> dict[str, Any]:
        return {"lessons": [{"number": n, **asdict(one)} for n, one in enumerate(self.lessons)], "played": self.played}  # fmt: skip
