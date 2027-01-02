"""Somebody takes a job and sees it through, and somebody else reads the books."""

from __future__ import annotations

import asyncio
import json
import random
from time import monotonic

import pytest

from dndllm26.main import create_app
from dndllm26.rehearsal import night, stage as stage_
from dndllm26.rehearsal.books import Books, purse, told_of
from dndllm26.rehearsal.player import PERSONAS
from dndllm26.rehearsal.regular import Regular
from dndllm26.rehearsal.stage import Stage
from tests.rehearsal.test_rehearsal import _settings, quick  # noqa: F401


def _seen(pack=("15 gp",), hp=9, place="Market Square", **jobs) -> dict:
    hero = {"role": "protagonist", "current_hp": hp, "max_hp": 9, "inventory_json": json.dumps(pack)}  # fmt: skip
    return {"characters": [hero], "jobs": {"in_town": True, "offers": [], "taken": [], "owed": [], **jobs}}  # fmt: skip


@pytest.mark.parametrize(
    ("scene", "gold"),
    [
        ("Elara counts ten gold pieces into your hand.", 10),
        ("He hands you a pouch with 25 gold. “For your trouble,” he says.", 25),
        ("You pocket the twelve gold pieces.", 12),
        ("“I’ll hand you ten gold pieces when it’s done,” she says.", 0),
        ("He counts ten gold pieces and puts them away.", 0),
        (
            "With the jar in hand, you feel the weight of the task and take in the promise of twenty gold pieces.",
            0,
        ),
        ("She hands you a lantern. The sign says ten gold a night.", 0),
    ],
)
def test_what_the_story_pays(scene, gold) -> None:
    assert told_of(scene) == gold


def test_the_story_and_the_purse_have_to_agree() -> None:
    before, scene = _seen(), ["Elara counts ten gold pieces into your hand."]
    assert purse(before) == 1500
    books = Books()
    assert books.look(before, _seen(("25 gp",)), scene) == []
    ((what, how),) = books.look(before, _seen(), scene)
    assert what == "Gold in the story that never got into the purse"
    assert "from 15 to 15 gp" in how
    assert books.look(before, _seen(), scene) == []  # once an evening is enough
    assert books.look(before, _seen(hp=12), [])[0][1] == "12 of 9"
    notes = ["Lorcan Blythe pays when it's done: the 40 gp stay here until then."]
    assert Books().look(before, _seen(), ["He hands you 40 gold and a key."], notes) == []


def test_a_job_is_followed_to_the_money() -> None:
    job = {"title": "The Highest Kite", "who": "Wat Pickering", "pay": 15, "spot": "the Old Finger", "key": "kite"}  # fmt: skip
    one = Regular(None, random.Random(1))  # type: ignore[arg-type]
    assert one.button(_seen(offers=[job])) == ("jobs/take", {"job": "kite"})
    taken = _seen(taken=[job])
    assert one.button(taken) is None
    assert one.errand(taken, "Market Square") == "I go to the Old Finger."
    assert one.errand(taken, "The Old Finger") == ""
    snake = "A venomous snake slithers along the wall."
    said = [one.errand(taken, "The Old Finger", snake) for _ in range(3)]
    assert said == ["", "", "I attack the venomous snake!"]
    owed = _seen(owed=[job])
    assert (
        one.errand(owed, "The Old Finger")
        == "I go back to Wat Pickering and tell them that it's done."
    )
    books = Books()
    for seen, there in ((taken, False), (taken, True), (owed, False), (_seen(), False)):
        books.jobs(seen, there=there)
    assert books.done == [("The Highest Kite", 3)]
    assert books.there == {"The Highest Kite": 1}
    lost = Books()
    lost.jobs(taken, there=False)
    lost.jobs(
        {**_seen(), "quests": [{"title": "The Highest Kite", "status": "failed"}]}, there=False
    )
    assert lost.failed == ["The Highest Kite"] and not lost.done
    assert one.button(_seen(hp=3))[0] == "rest"
    assert one.button(_seen(hp=3)) is None  # not again right away


class Steady(random.Random):
    """Luck that's always the same: no ready-made adventure, and the last of whatever there is."""

    def random(self) -> float:
        return 0.9


def test_every_fourth_evening_is_a_long_one(tmp_path, quick, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(night, "LONG", 12)
    # Some jobs are at a ferry, and the made-up storyteller talks of one in every scene: then nobody has to go anywhere.
    asked = []
    monkeypatch.setattr(Regular, "is_there", lambda *_: asked.append(1) or len(asked) > 2)
    # And an evening in one of our own stories may go by without a job.
    monkeypatch.setattr(stage_, "OPEN", ())

    async def run() -> None:
        app = create_app(_settings(tmp_path))
        async with app.router.lifespan_context(app):
            rehearsals = app.state.resources.rehearsals
            rehearsals.night = night.Night(evenings=1, until=monotonic() + 600)
            rehearsals._chance = Steady()
            home = tmp_path / "stage"
            async with Stage(
                home, rehearsals._settings, rehearsals._models, rehearsals.book
            ) as stage:
                await rehearsals._evening(stage, PERSONAS[0])
            (evening,) = rehearsals.evenings.all
            said = [one["text"] for one in evening.lines if one["who"] == "player"]
            assert evening.by == "a regular"
            assert rehearsals.night.jobs_taken >= 1
            assert any(one.startswith("I go to ") for one in said), said
            assert "- Jobs: " in rehearsals.report()
            assert not [one for one in rehearsals.night.findings if "stumbled" in one.what]

    asyncio.run(run())


def test_somebody_writes_letters(monkeypatch) -> None:
    regular = Regular(None, random.Random(1))  # type: ignore[arg-type]
    post = {"people": [{"name": "Edric Voss"}], "on_the_way": [], "letters": [], "why_not": ""}
    pressed = [regular.button({"post": post}) for _ in range(12)]
    [(path, body)] = [one for one in pressed if one]
    assert path == "post" and body["to"] == "Edric Voss" and len(body["text"]) > 40
    away = {**post, "on_the_way": [{"to": "Edric Voss"}]}
    assert regular.button({"post": away}) == ("rest", {"kind": "long"})
    came = {**post, "letters": [{"id": 7, "new": True, "text": "All's well.", "mine": "And you?"}]}
    assert regular.button({"post": came}) == ("post/7/read", {})
    turn = {"id": 1, "speaker": "System", "content": "A letter has come for you, from Edric Voss."}
    night._with_the_letter([turn], {"post": came})
    assert turn["content"].endswith("You had written: And you?\nIt says: All's well.")


def test_what_lies_in_a_chest_isnt_in_the_purse_yet() -> None:
    assert (
        told_of(
            "The chest clicks open. Inside, you find a small pouch containing 80 gp. The coins glimmer."
        )
        == 0
    )
    assert told_of("Inside, you find a pouch containing 80 gp, and you tuck it away.") == 80
