"""The last scenes as they were first written, in memory only, with what was wrong with each. They're what lessons
are tried on."""

from __future__ import annotations

from collections import Counter, deque
from collections.abc import Callable, Collection
from dataclasses import replace
import logging
import random

from dndllm26.rehearsal.slips import Scene, slips_in

logger = logging.getLogger(__name__)


class Notebook:
    def __init__(
        self, room: int = 240, heard: Callable[[tuple[str, ...]], None] | None = None
    ) -> None:
        self.scenes: deque[Scene] = deque(maxlen=room)
        self.written = 0
        self.wrong: Counter[str] = Counter()
        self._heard = heard

    def add(self, scene: Scene, draft: str) -> tuple[str, ...]:
        """Never in the way of the game: whatever goes wrong here, the scene goes on."""
        try:
            scene = replace(scene, draft=draft, slips=slips_in(draft, scene))
        except Exception:
            logger.warning("A scene couldn't be looked over", exc_info=True)
            return ()
        self.scenes.append(scene)
        self.written += 1
        self.wrong.update(scene.slips)
        if self._heard is not None:
            self._heard(scene.slips)
        return scene.slips

    def with_slip(self, kind: str, most: int, leave: Collection[int] = ()) -> list[Scene]:
        """The newest ones, no more than two with the same last move, and none of those to leave out."""
        if most <= 0:
            return []
        found, moves = [], Counter[str]()
        for scene in reversed(self.scenes):
            if kind in scene.slips and moves[scene.action] < 2 and id(scene) not in leave:
                moves[scene.action] += 1
                found.append(scene)
                if len(found) == most:
                    break
        return found

    def without_slip(
        self, kind: str, most: int, chance: random.Random, leave: Collection[int] = ()
    ) -> list[Scene]:
        fine = [one for one in self.scenes if kind not in one.slips and id(one) not in leave]
        return chance.sample(fine, min(most, len(fine)))
