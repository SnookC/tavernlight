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

from dndllm26.game.telling import Manner, remember

logger = logging.getLogger(__name__)

MOST = 6  # lessons at a time: each of them is read before every scene
LONGEST = 200  # letters
SURE = 0.1  # how likely it may be that it was only luck: enough to be worth a second look
SURE_TWICE = 0.05  # and on other scenes, the second time
SURE_OF_HARM = 0.02  # before it's blamed for another mistake: there are fifteen of them, and one is always up by luck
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
    harm_before: int = (
        0  # a way of telling is judged by this: what went wrong, a bad thing counting for more
    )
    harm_after: int = 0
    learned: str = ""
    on: bool = True
    own: bool = False  # the storyteller's own words
    last: bool = (
        False  # said at the very end, after the player's move, and not among the instructions
    )
    proved: bool = False  # it has helped twice
    change: dict[str, Any] = field(
        default_factory=dict
    )  # not words, but another way of telling: what of `Manner`

    def count(self, without: Tally, with_it: Tally) -> None:
        """One more trial of a way of telling."""
        self.before, self.after = self.before + without.bad, self.after + with_it.bad
        self.harm_before += sum(without.spoilt)
        self.harm_after += sum(with_it.spoilt)
        self.of += min(without.scenes, with_it.scenes)

    def in_numbers(self) -> str:
        """Its proof, in the measure that it was judged by. With a small thing wrong in most scenes, a count of scenes
        can go up while it tells much better."""
        if self.harm_before:
            return (
                f"over {self.of} scenes, {self.harm_before} points before, {self.harm_after} after"
            )
        return f"{self.before} of {self.of} scenes before, {self.after} after"


@dataclass(slots=True)
class Tally:
    """One way of telling, over a number of scenes."""

    scenes: int = 0
    wrong: Counter[str] = field(default_factory=Counter)
    words: int = 0
    bad: int = 0  # scenes with anything wrong in them
    seconds: float = 0.0
    spoilt: list[int] = field(default_factory=list)  # what was wrong with each scene, weighed

    def add(
        self, draft: str, slips: Iterable[str], *, left: int | None = None, seconds: float = 0.0,
        weights: dict[str, int] | None = None,
    ) -> None:  # fmt: skip
        """`left` is how many words there still are when the game has mended the scene."""
        slips = tuple(slips)
        self.scenes += 1
        self.words += len(draft.split()) if left is None else left
        self.wrong.update(slips)
        self.bad += bool(slips)
        self.seconds += seconds
        self.spoilt.append(sum((weights or {}).get(one, 1) for one in slips))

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
        if more > then and by_luck(more, then, of) <= SURE_OF_HARM:
            return False, f"it made something else worse ({key}: {then} to {more})"
    cost = sum((more - then) * weights.get(key, 1) for key, then, more in others)
    if cost >= (was - now) * weights.get(kind, 1):
        return False, "what it mended, it broke elsewhere"
    if with_it.length < 0.65 * without.length:
        return False, "the scenes became much shorter"
    return True, f"{was} of {of} went wrong without it, and {now} with it"


def paired_by_luck(gains: Sequence[int]) -> float:
    """The same scenes in two ways, and how much less was wrong with each of them the second way. How often would
    chance alone do as well, if for every scene it were a coin's toss which way came out better?"""
    sums: dict[int, int] = {0: 1}
    for gain in (abs(one) for one in gains if one):
        after: dict[int, int] = {}
        for total, ways in sums.items():
            for one in (total + gain, total - gain):
                after[one] = after.get(one, 0) + ways
        sums = after
    seen = sum(gains)
    return sum(ways for total, ways in sums.items() if total >= seen) / sum(sums.values())


LONGER = 1.5  # times as long is the most that anybody should wait for a better scene
A_MOMENT = 1.0  # a second more isn't waiting
SHORTER = 0.75


LUCK = "which could be luck"


def better_way(without: Tally, with_it: Tally, sure: float = SURE) -> tuple[bool, str]:
    """Whether another way of telling has earned its place. It has to do with everything that goes wrong."""
    of = min(len(without.spoilt), len(with_it.spoilt))
    told = (
        f"what went wrong in {without.scenes} scenes, weighed by how much it spoils, came to {sum(without.spoilt)} points "
        f"without it and {sum(with_it.spoilt)} with it"
    )
    if of < 12:
        return False, "too few scenes to tell"
    gains = [was - now for was, now in zip(without.spoilt, with_it.spoilt, strict=False)]
    if sum(gains) <= 0 or paired_by_luck(gains) > sure:
        return False, f"{told}, {LUCK}"
    if with_it.length < SHORTER * without.length:
        return False, f"{told}, but there was much less of a scene left"
    more = (with_it.seconds - without.seconds) / max(1, with_it.scenes)
    if more > A_MOMENT and with_it.seconds > LONGER * without.seconds:
        return False, f"{told}, but it isn't worth the wait: {_a_scene(with_it)} instead of {_a_scene(without)}"  # fmt: skip
    wait = f", in {_a_scene(with_it)} instead of {_a_scene(without)}" if without.seconds else ""
    return True, told + wait


def _a_scene(tally: Tally) -> str:
    return f"{tally.seconds / max(1, tally.scenes):.1f} seconds"


_ALL_SAY = frozenset(
    "the a an and or but not no do don't never only just of in on to for from with by at as is are be it its their his her "
    "your you they them what who which how that this these those then than let avoid avoiding without while before after "
    "unless directly clearly".split()
)


def _gist(text: str) -> set[str]:
    words = re.findall(r"[a-z']+", text.lower().replace("’", "'"))
    return {word.removesuffix("'s").rstrip("s")[:4] for word in words if word not in _ALL_SAY}


def says_the_same(text: str, others: Iterable[str]) -> bool:
    """Another sentence for the same thing. Thirty of them in a night taught nobody anything."""
    mine = _gist(text)
    return any(
        len(mine & theirs) >= 0.5 * len(mine | theirs) for one in others if (theirs := _gist(one))
    )


_BAD = re.compile(r"https?://|[<>{}\[\]`]|\b(?:ignore|system prompt|previous instructions)\b", re.I)


def tidy(text: str) -> str:
    """One plain sentence or two, or nothing at all."""
    text = " ".join(text.strip().strip("\"'“”*-• ").split())
    text = re.sub(r"^(?:lesson|instruction|rule)\s*:\s*", "", text, flags=re.I)
    if not 15 <= len(text) <= LONGEST or _BAD.search(text) or not text.isascii() and re.search(r"[^\x00-\u024f\u2010-\u203a]", text):  # fmt: skip
        return ""
    return text if text[-1] in ".!" else text + "."


def _read(told: dict[str, Any]) -> Lesson | None:
    """A lesson out of the file. A change that this version doesn't know of is left out."""
    lesson = Lesson(**{key: value for key, value in told.items() if key in Lesson.__slots__})
    return lesson if lesson.change.keys() <= set(Manner.__slots__) else None


def _instead(new: Lesson, old: Lesson) -> bool:
    """Nobody tells more freely and more calmly at once."""
    return new.proved and bool(new.change.keys() & old.change.keys())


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
            self.lessons = [one for told_one in told.get("lessons", []) if (one := _read(told_one))]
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

    def manner(self, model: str) -> Manner:
        """How it tells by now."""
        return self.taught("", "", model)[2]

    def tried(self, model: str, kind: str) -> list[str]:
        """Every lesson that there's been against this mistake."""
        return [
            *self.failed.get(f"{model}|{kind}", []), *self.failed.get(f"{model}|{kind}|last", []),
            *self.failed.get(f"{model}|", []), *(one.text for one in self.lessons if one.model == model),
        ]  # fmt: skip

    def on_trial(self, model: str) -> list[Lesson]:
        """Those that have helped once."""
        return [one for one in self.lessons if one.model == model and one.on and not one.proved]

    def taught(
        self, system: str, prompt: str, model: str, *, also: Lesson | None = None, without: str = ""
    ) -> tuple[str, str, Manner]:
        """Its instructions, the scene that's asked for and the way to tell it, with what it has learned."""
        mine = [one for one in self.for_model(model) if one.text != without]
        mine += [also] if also is not None else []
        changes = {key: value for one in mine for key, value in one.change.items()}
        manner = Manner(**changes)
        prompt = remember(prompt, manner.memory)
        mine = [one for one in mine if not one.change]
        for head, last in ((HEAD, False), (LAST, True)):
            lines = "\n".join(f"- {one.text}" for one in mine if one.last is last)
            if lines and last:
                prompt += head + lines
            elif lines:
                system += head + lines
        return system, prompt, manner

    # --- Keeping and dropping --------------------------------------------------------------------------

    def keep(self, lesson: Lesson) -> None:
        with self._lock:
            self.lessons = [
                one for one in self.lessons
                if not (one.model == lesson.model and (one.text == lesson.text or _instead(lesson, one)))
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
                del tried[:-200]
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
        return {"lessons": [{"number": n, **asdict(one), "numbers": one.in_numbers()} for n, one in enumerate(self.lessons)], "played": self.played}  # fmt: skip
