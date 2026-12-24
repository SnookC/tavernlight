"""How much room to ask Ollama for.

The room (its context window) is set aside in the graphics card's memory whether it is used or not.
Ask for more than fits beside everything else on the screen and Windows moves part of it into ordinary
memory: measured on a 16 GB card, the same prompt was written at 25 words a second with 8,192 tokens of
room and at 8 with 12,288. So the room starts small, and grows only when a prompt really needs it.
Every change makes Ollama load the model again, so it never shrinks, and it is remembered.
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


class Window:
    def __init__(self, most: int, store: Path | None = None) -> None:
        self.most = most
        self.size = min(START, most)
        self.rate = TOKENS_A_LETTER
        self._store = store
        if store is None:
            return
        try:
            kept = json.loads(store.read_text(encoding="utf-8"))
            self.size = min(most, max(self.size, int(kept["size"])))
            self.rate = min(0.6, max(0.15, float(kept["rate"])))
        except (OSError, ValueError, TypeError, KeyError):
            pass  # nothing remembered yet

    def room_for(self, letters: int, answer: int) -> int:
        """The window for a prompt of so many letters and an answer of so many tokens."""
        need = letters * self.rate + answer + SPARE
        self._grow(need)
        return self.size

    def learn(self, letters: int, data: dict[str, Any]) -> None:
        """What Ollama counted, once it is done."""
        try:
            read, written = (
                int(data.get("prompt_eval_count") or 0),
                int(data.get("eval_count") or 0),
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

    def _grow(self, need: float) -> None:
        before = self.size
        while self.size < need and self.size < self.most:
            self.size = min(self.most, self.size + STEP)
        if self.size == before:
            return
        logger.info("The model gets %s tokens of room (it had %s)", self.size, before)
        if self._store is not None:
            try:
                self._store.parent.mkdir(parents=True, exist_ok=True)
                self._store.write_text(
                    json.dumps({"size": self.size, "rate": round(self.rate, 4)}), encoding="utf-8"
                )
            except OSError:
                logger.info("Could not remember the model's room")
