"""The rehearsal gives the graphics card back as soon as something else needs it."""

from __future__ import annotations

import asyncio
import sys
import types
from time import monotonic

import pytest

from dndllm26 import desktop
from dndllm26.llm.pace import Pace
from dndllm26.rehearsal import card, night
from dndllm26.rehearsal.lessons import LessonBook
from dndllm26.rehearsal.night import Rehearsals
from dndllm26.rehearsal.notebook import Notebook


class Models:
    chat_model, endpoint = "m", "here"

    def __init__(self) -> None:
        self.pace, self.let_go_of = Pace(), 0

    async def let_go(self, endpoint: str) -> None:
        self.let_go_of += 1


@pytest.fixture
def rehearsals(tmp_path, monkeypatch) -> Rehearsals:
    monkeypatch.setattr(desktop.activity, "played_at", -1e9)
    monkeypatch.setattr(night, "GLANCE", 0.05)
    monkeypatch.setattr(night, "PAUSE", 0.1)
    made = Rehearsals(tmp_path, None, Models(), LessonBook(tmp_path / "l.json"), Notebook())  # type: ignore[arg-type]
    made.night.until, made.night.doing = monotonic() + 60, "Evening 3"
    return made


def test_it_waits_while_another_program_has_the_screen(rehearsals, monkeypatch) -> None:
    looks = [True, True, True, False]
    monkeypatch.setattr(night, "another_full_screen", lambda: looks.pop(0))

    async def run() -> None:
        until = rehearsals.night.until
        waiting = asyncio.create_task(rehearsals._after_you())
        await asyncio.sleep(0.02)
        assert rehearsals.night.doing == "Waiting, because another program has the whole screen"
        await waiting
        assert rehearsals.night.doing == "Evening 3"
        assert rehearsals._models.let_go_of == 1, "the graphics card was given back, and once"
        assert rehearsals.night.until - until >= 0.15, "the night is longer for it"

    asyncio.run(run())


def test_it_waits_while_the_graphics_card_is_busy(rehearsals, monkeypatch) -> None:
    monkeypatch.setattr(night, "another_full_screen", lambda: False)
    pace = rehearsals._models.pace

    def heard(speed: float) -> None:
        for _ in range(3):
            pace.heard("m", {"eval_count": 200, "eval_duration": int(200 / speed * 1e9)})

    async def run() -> None:
        heard(40)
        at = monotonic()
        await rehearsals._after_you()
        assert monotonic() - at < 0.05 and rehearsals._models.let_go_of == 0
        heard(12)
        waiting = asyncio.create_task(rehearsals._after_you())
        await asyncio.sleep(0.02)
        assert "something else is using the graphics card" in rehearsals.night.doing
        await waiting
        assert rehearsals._models.let_go_of == 1 and not pace.slow("m")
        assert rehearsals._pause == 0.2, "the next time it stays away for longer"
        heard(39)
        await rehearsals._after_you()
        assert rehearsals._pause == 0.1, "and it's all forgotten once the card is free"

    asyncio.run(run())


@pytest.mark.parametrize(
    ("state", "title", "another"),
    [(5, "Notepad", False), (1, "", False), (3, "Starfarer", True), (2, "A film", True),
     (4, "Slides", True), (2, "Tavernlight", False), (3, "Tavernlight – The Shattered Gate", False)],
)  # fmt: skip
def test_what_windows_says(monkeypatch, state, title, another) -> None:
    import ctypes

    class Foreground:
        restype = None

        def __call__(self) -> int:
            return 77

    def ask(pointer) -> int:
        pointer._obj.value = state
        return 0

    def name(window, buffer, room) -> int:
        assert window.value == 77 and room == 200
        buffer.value = title
        return len(title)

    windll = types.SimpleNamespace(
        shell32=types.SimpleNamespace(SHQueryUserNotificationState=ask),
        user32=types.SimpleNamespace(GetForegroundWindow=Foreground(), GetWindowTextW=name),
    )
    monkeypatch.setattr(ctypes, "windll", windll, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    assert card.another_full_screen() is another


def test_elsewhere_nobody_is_asked(monkeypatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    assert card.another_full_screen() is False
