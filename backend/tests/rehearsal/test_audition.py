"""Another storyteller tells the same scenes."""

from __future__ import annotations

import asyncio
from time import monotonic

import pytest

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.main import create_app
from dndllm26.rehearsal import night
from dndllm26.rehearsal.audition import Audition, Auditions, different_scenes, verdict
from dndllm26.rehearsal.lessons import Tally
from tests.rehearsal.test_rehearsal import MODEL, _settings, quick  # noqa: F401


def _tally(spoilt: list[int], seconds: float, words: int = 120) -> Tally:
    told = Tally()
    for one in spoilt:
        told.add("x", ["menu"] * bool(one), left=words, seconds=seconds, weights={"menu": one})
    return told


@pytest.mark.parametrize(
    ("theirs", "mine", "said"),
    [
        (_tally([0] * 20, 4), _tally([1] * 9 + [0] * 11, 9), "It makes clearly fewer mistakes, and it's 2.2 times as fast."),
        (_tally([1] * 9 + [0] * 11, 20), _tally([0] * 20, 9), "It makes clearly more mistakes, and it takes 2.2 times as long."),
        (_tally([1, 0] * 10, 9), _tally([0, 1] * 10, 9), "It makes about as many mistakes, and it's about as fast."),
        (_tally([0] * 20, 9, 50), _tally([0] * 20, 9), "It makes about as many mistakes, and it's about as fast. Its scenes are much shorter."),
        (_tally([0] * 4, 9), _tally([1] * 4, 9), "Too few scenes to say anything."),
    ],
)  # fmt: skip
def test_it_says_no_more_than_it_knows(theirs, mine, said) -> None:
    assert verdict(theirs, mine) == said


def test_the_last_audition_of_each_is_kept(tmp_path) -> None:
    file = tmp_path / "auditions.json"
    shelf = Auditions(file)
    for when in ("1", "2"):
        shelf.keep(Audition("a", "b", when, 20, 1, 2, 100, 100, 5.0, 6.0))
    shelf.keep(Audition("c", "b", "3", 20, 1, 2, 100, 100, 5.0, 6.0))
    assert [(one.model, one.when) for one in Auditions(file).all] == [("c", "3"), ("a", "2")]
    file.write_text("not json")
    assert Auditions(file).all == []


def test_both_tell_the_same_scenes(tmp_path, quick, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(night, "SCENES", 6)
    asked: list[str] = []

    async def run() -> None:
        app = create_app(_settings(tmp_path))
        async with app.router.lifespan_context(app):
            rehearsals = app.state.resources.rehearsals
            models = rehearsals._models
            with pytest.raises(ConflictError, match="already"):
                await rehearsals.start(5, MODEL)
            with pytest.raises(NotFoundError):
                await rehearsals.start(5, "nobody:1b")
            other = "qwen2.5:7b"
            tell = rehearsals._tell

            async def listening(*args, models=None, **more):
                asked.append((models or rehearsals._models).chat_model)
                return await tell(*args, models=models, **more)

            monkeypatch.setattr(rehearsals, "_tell", listening)
            await rehearsals.start(5, other)
            until = monotonic() + 60
            while rehearsals.running and monotonic() < until:
                await asyncio.sleep(0.05)
            view = rehearsals.view()
            assert view["ended"] == "The audition is over.", view
            (one,) = view["auditions"]
            assert one["model"] == other and one["beside"] == MODEL and one["scenes"] >= 5
            assert one["verdict"]
            assert asked.count(other) == asked.count(MODEL) > 5
            assert models.chat_model == MODEL  # nothing is changed
            assert any(pair.way == f"Told by {other}" for pair in rehearsals.pairs.all)

    asyncio.run(run())


def test_its_scenes_are_all_different() -> None:
    from dataclasses import replace

    from dndllm26.rehearsal.slips import Scene

    import inspect

    fields = {name: None for name in inspect.signature(Scene).parameters}
    look = Scene(**{**fields, "action": "Look around", "draft": "1"})
    scenes = [look, replace(look, draft="2"), replace(look, action="Go on", draft="3")]
    assert [one.draft for one in different_scenes(scenes)] == ["3", "2"]
