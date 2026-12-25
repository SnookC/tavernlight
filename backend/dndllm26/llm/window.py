"""How much room to ask Ollama for.

The room (its context window) is set aside in the graphics card's memory whether it is used or not.
Ask for more than fits beside everything else on the screen and Windows moves part of it into ordinary
memory: measured on a 16 GB card, the same prompt was written at 25 words a second with 8,192 tokens of
room and at 8 with 12,288. So the room starts small, and grows only when a prompt really needs it.
Every change makes Ollama load the model again, so it doesn't go up and down, and it is remembered.

A bigger room can turn out to be the one that doesn't fit: the same card wrote 24 words a second with
8,192 and 7 with 10,240. So the speed is watched as well. When more room made it crawl, it goes back,
and answers get a little less room to end in before it's tried again.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

START, STEP = 8192, 2048
SPARE = 192  # for the marks around each message
TOKENS_A_LETTER = 0.25  # until the model has counted some of our own prompts


LONG_ENOUGH = 40  # tokens written, to say anything about speed
CRAWLS = 0.6


class Window:
    def __init__(self, most: int, store: Path | None = None) -> None:
        self.most = most
        self.size = min(START, most)
        self.good = most  # the most that has not been seen to crawl
        self.rate = TOKENS_A_LETTER
        self.speeds: dict[int, float] = {}
        self._store = store
        if store is None:
            return
        try:
            kept = json.loads(store.read_text(encoding="utf-8"))
            self.good = min(most, max(self.size, int(kept["good"])))
            self.size = min(self.good, max(self.size, int(kept["size"])))
            self.rate = min(0.6, max(0.15, float(kept["rate"])))
        except (OSError, ValueError, TypeError, KeyError):
            pass  # nothing remembered yet, or from before it watched the speed

    def room_for(self, letters: int, answer: int, least: int | None = None) -> tuple[int, int]:
        """The window for a prompt of so many letters and an answer of so many tokens, and how long
        the answer may be: rather a bit shorter, down to `least`, than a bigger window."""
        least = min(answer, answer if least is None else least)
        read = letters * self.rate + SPARE
        if read + least > self.size:
            self._grow(read + least)
        if self.size > self.good and read + least <= self.good:
            self.size = self.good  # it was only for that one long prompt
        return self.size, int(min(answer, max(least, self.size - read)))

    def learn(self, letters: int, data: dict[str, Any]) -> None:
        """What Ollama counted, once it is done."""
        try:
            read, written, nanos = (
                int(data.get("prompt_eval_count") or 0),
                int(data.get("eval_count") or 0),
                int(data.get("eval_duration") or 0),
            )
        except (TypeError, ValueError):
            return
        if letters < 2000 or read < 200:
            return
        if read + written >= self.size - 16:  # it was cut short, or very nearly
            self._grow(self.size + 1)
        # Up at once, down slowly: a prompt that doesn't fit loses its beginning.
        rate = read / letters
        self.rate = rate if rate > self.rate else self.rate + (rate - self.rate) / 8
        # A short prompt only touches the beginning of the room, and says nothing of the rest.
        if written >= LONG_ENOUGH and nanos > 0 and read * 2 > self.size:
            self._watch(written / (nanos / 1e9))

    def _watch(self, speed: float) -> None:
        before = self.speeds.get(self.size)
        self.speeds[self.size] = speed if before is None else (before + speed) / 2
        smaller = [one for one in self.speeds if one < self.size]
        if before is None or not smaller:
            return  # one slow answer may be the fault of another program
        last = max(smaller)
        if max(before, speed) < CRAWLS * self.speeds[last]:
            logger.info("%s tokens of room made the model crawl; back to %s", self.size, last)
            self.good = self.size = last
            self._remember()

    def _grow(self, need: float) -> None:
        before = self.size
        while self.size < need and self.size < self.most:
            self.size = min(self.most, self.size + STEP)
        if self.size == before:
            return
        logger.info("The model gets %s tokens of room (it had %s)", self.size, before)
        self._remember()

    def _remember(self) -> None:
        if self._store is None:
            return
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            self._store.write_text(
                json.dumps(
                    {
                        "size": min(self.size, self.good),
                        "good": self.good,
                        "rate": round(self.rate, 4),
                    }
                ),
                encoding="utf-8",
            )
        except OSError:
            logger.info("Could not remember the model's room")
