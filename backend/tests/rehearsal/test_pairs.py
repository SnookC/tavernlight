"""One scene in two ways, for the player to say which is better."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import random

import httpx2 as httpx
import pytest

from dndllm26.core.settings import Settings
from dndllm26.llm.client import ModelService
from dndllm26.game.types import CampaignContext, WorldSnapshot
from dndllm26.main import create_app
from dndllm26.rehearsal.lessons import Lesson, LessonBook
from dndllm26.rehearsal.night import Rehearsals
from dndllm26.rehearsal.notebook import Notebook
from dndllm26.rehearsal.pairs import WAITING, Pairs
from dndllm26.rehearsal.slips import Scene
from dndllm26.rehearsal.ways import WAY

MODEL = "qwen2.5:14b"

WATCH = "Every sentence is looked at."


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None, database_url=f"sqlite:///{tmp_path / 'mine.db'}", upload_dir=tmp_path / "up", lore_index_dir=tmp_path / "lore",
        rehearsal_dir=tmp_path / "rehearsal", storyteller_dir=tmp_path / "teller", ollama_chat_model=MODEL, ollama_utility_model=MODEL,
    )  # fmt: skip


async def _nobody(*_args, **_more) -> list[str]:
    return []


def test_nobody_is_told_which_is_which_until_they_have_chosen(tmp_path) -> None:
    pairs = Pairs(tmp_path / "pairs.json", random.Random(3))
    for number in range(8):
        pairs.add(WATCH, "m", "I wait.", f"Plain {number}.", f"Mended {number}.", ["You wait."])
    shown = pairs.waiting("m")
    assert {tuple(one) for one in shown} == {("number", "action", "a", "b")}
    firsts = {one["a"].split()[0] for one in shown}
    assert firsts == {"Plain", "Mended"}, "the order says nothing"
    for one in shown:
        told = pairs.judge(one["number"], "a")
        assert told and one[told["changed"]].startswith("Mended")
        assert told["taken"] == ["You wait."]
    assert pairs.waiting("m") == []
    (verdict,) = pairs.verdict("m")
    assert verdict["changed"] + verdict["plain"] == 8 and verdict["changed"] and verdict["plain"]
    assert Pairs(tmp_path / "pairs.json").verdict("m") == [verdict], "it's kept"
    assert pairs.judge(99, "a") is None


def test_what_says_nothing_isnt_kept(tmp_path) -> None:
    pairs = Pairs(tmp_path / "pairs.json")
    pairs.add(WATCH, "m", "I wait.", "The same.", "The same. ", [])
    pairs.add(WATCH, "m", "I wait.", "", "Something.", [])
    assert pairs.all == []


def test_only_the_newest_wait(tmp_path) -> None:
    pairs = Pairs(tmp_path / "pairs.json")
    pairs.add(WATCH, "m", "I wait.", "A.", "B.", [])
    pairs.judge(1, "same")
    for number in range(WAITING + 5):
        pairs.add(WATCH, "m", "I wait.", f"Plain {number}.", f"Mended {number}.", [])
    assert len(pairs.waiting("m")) == WAITING and len(pairs.all) == WAITING + 1
    assert pairs.verdict("m")[0]["same"] == 1, "what has been said is never thrown away"
    assert pairs.waiting("another") == []
    numbers = [one.number for one in pairs.all]
    assert len(set(numbers)) == len(numbers)


def test_a_broken_file_is_no_file(tmp_path) -> None:
    for told in ("{", "[1]", '[{"number": 1}]', "null"):
        (tmp_path / "pairs.json").write_text(told)
        assert Pairs(tmp_path / "pairs.json").all == []


def _scene(action: str = "I look around.") -> Scene:
    world = WorldSnapshot("The ferry inn", "", "", ())
    return Scene(
        "system", "prompt", CampaignContext(1, "Rain", "A town", "quiet", (), (), world, ()), action
    )


@pytest.mark.parametrize("bad", [True, False])
def test_a_scene_is_told_both_ways(tmp_path, bad) -> None:
    """Both begin alike, and part only where the check has something to take back."""
    told = 0

    def ollama(request: httpx.Request) -> httpx.Response:
        nonlocal told
        told += 1
        so_far = json.loads(request.content)["messages"][-1]["role"] == "assistant"
        scene = f"The ferryman spits into the river for the {told}th time and watches it go."
        if bad and not so_far:
            scene += " “What does it cost?” you ask, and step closer. He shrugs."
        line = json.dumps({"message": {"content": scene}, "done": True})
        return httpx.Response(200, text=line + "\n")

    async def run() -> None:
        models = ModelService(_settings(tmp_path), transport=httpx.MockTransport(ollama))
        book = LessonBook(tmp_path / "lessons.json")
        rehearsals = Rehearsals(tmp_path, None, models, book, Notebook())
        notebook = Notebook()
        for number in range(6):
            notebook.scenes.append(_scene(f"I wait {number}."))
        await rehearsals._for_reading(notebook)
        assert told == 0, "there's nothing to compare yet"
        book.keep(Lesson(WAY, WATCH, MODEL, 12, 1, 36, "2027-01-01", proved=True, change={"watch": True}))  # fmt: skip
        await rehearsals._for_reading(notebook)
        if not bad:
            assert rehearsals.pairs.all == [] and told == 6, "the check finds nothing in these"
            return
        (pair,) = rehearsals.pairs.all
        assert "cost" not in pair.changed and "cost" in " ".join(pair.taken)
        assert pair.plain != pair.changed
        same = "The ferryman spits into the river for the 1th time and watches it go."
        assert pair.plain.startswith(same) and pair.changed.startswith(same)
        report = rehearsals.report()
        assert "told both ways" in report and pair.changed in report and pair.taken[0] in report
        await models.close()

    asyncio.run(run())


def test_the_player_says_which(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(ModelService, "list_models", _nobody)

    async def run() -> None:
        app = create_app(_settings(tmp_path))
        async with app.router.lifespan_context(app):
            pairs = app.state.resources.rehearsals.pairs
            pairs.add(WATCH, MODEL, "I wait.", "Plain.", "Mended.", ["You wait."])
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:8000/api") as web:  # fmt: skip
                (pair,) = (await web.get("/rehearsal")).json()["pairs"]
                assert "swapped" not in str(pair) and "Plain" in pair["a"] + pair["b"]
                answer = await web.post("/rehearsal/pairs/1", json={"better": "b"})
                told = answer.json()
                assert answer.status_code == 200 and told["pairs"] == []
                assert pair[told["revealed"]["changed"]] == "Mended."
                assert told["judged"][0]["way"] == WATCH
                assert (await web.post("/rehearsal/pairs/7", json={"better": "a"})).status_code == 404  # fmt: skip
                assert (await web.post("/rehearsal/pairs/1", json={"better": "c"})).status_code == 422  # fmt: skip

    asyncio.run(run())


def test_an_evening_can_be_read_over_the_wire(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(ModelService, "list_models", _nobody)

    async def run() -> None:
        app = create_app(_settings(tmp_path))
        async with app.router.lifespan_context(app):
            shelf = app.state.resources.rehearsals.evenings
            shelf.add("The Late Ferry", "Bram", "a fighter", [{"speaker": "DM", "content": "It rains."}, {"speaker": "Player", "content": "I wait."}])  # fmt: skip
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:8000/api") as web:  # fmt: skip
                (story,) = (await web.get("/rehearsal")).json()["stories"]
                assert "lines" not in story, "the view stays small"
                told = (await web.get(f"/rehearsal/evenings/{story['number']}")).json()
                assert [one["text"] for one in told["lines"]] == ["It rains.", "I wait."]
                assert (await web.get("/rehearsal/evenings/9")).status_code == 404

    asyncio.run(run())
