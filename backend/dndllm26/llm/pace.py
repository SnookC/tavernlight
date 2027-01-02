"""How quickly the storyteller writes, and how quickly it can on this PC. When another program needs the graphics card
it's a third of that, and a model that was loaded then stays slow until it's loaded anew."""

from __future__ import annotations

from collections import deque
import json
import logging
from pathlib import Path
from statistics import median
from typing import Any

logger = logging.getLogger(__name__)

FEW = 40  # tokens: shorter answers say nothing about speed
SLOW = 0.6  # of what it can do
FADES = 0.93  # the best is believed a little less each time that it isn't reached


class Pace:
    def __init__(self, file: Path | None = None) -> None:
        self._file = file
        self._recent: dict[str, deque[float]] = {}
        self.best: dict[str, float] = {}
        if file is not None and file.is_file():
            try:
                told = json.loads(file.read_text(encoding="utf-8"))
                self.best = {
                    str(key): float(value) for key, value in told.items() if float(value) > 0
                }
            except (OSError, ValueError, AttributeError, TypeError):
                logger.info("How quick the storyteller can be isn't known any more")

    def heard(self, model: str, data: dict[str, Any]) -> None:
        """From the last line of an answer (Ollama only)."""
        try:
            tokens, seconds = (
                int(data.get("eval_count") or 0),
                int(data.get("eval_duration") or 0) / 1e9,
            )
        except (TypeError, ValueError):
            return
        if tokens < FEW or seconds <= 0:
            return
        recent = self._recent.setdefault(model, deque(maxlen=3))
        recent.append(tokens / seconds)
        if len(recent) == 3 and (now := median(recent)) > self.best.get(model, 0) * 1.02:
            self.best[model] = round(now, 1)
            self._write()

    def slow(self, model: str) -> bool:
        recent = self._recent.get(model, ())
        return len(recent) == 3 and median(recent) < SLOW * self.best.get(model, 0)

    def steady(self, model: str) -> bool:
        """Three answers in a row, and not slow."""
        return len(self._recent.get(model, ())) == 3 and not self.slow(model)

    def forget(self, model: str) -> None:
        """It's loaded anew: what was so before says nothing now."""
        if self.slow(model):
            self.best[model] = round(self.best[model] * FADES, 1)
        self._recent.pop(model, None)

    def words(self, model: str) -> int:
        """A second, when nothing is in the way."""
        return round(self.best.get(model, 0) * 0.75)

    def _write(self) -> None:
        if self._file is None:
            return
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            self._file.write_text(json.dumps(self.best), encoding="utf-8")
        except OSError:
            logger.info("How quick the storyteller can be wasn't written down")
