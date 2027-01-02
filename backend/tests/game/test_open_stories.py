"""Ten stories that are open to anything: with a beginning, something behind them, and a clock of their own."""

from __future__ import annotations

from pathlib import Path
import re

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Campaign, CampaignOpening, Quest, Turn, WorldState
from dndllm26.game.behind import (
    EVERY,
    NOT_YET,
    ask_the_question,
    behind,
    not_to_be_told,
    story_behind,
    under_way,
)
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.clock import TIMES, current_time
from dndllm26.game.fresh_names import POOLS, WORN
from dndllm26.game.jobs import _board
from dndllm26.game.mysteries import CLUE, mysteries, without_answer
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.stories.open_stories import OPEN, open_story
from dndllm26.main import create_app
from tests.game.test_jobs import _town

IDEAS = Path(__file__).parents[3] / "frontend" / "src" / "lib" / "settingIdeas.ts"


@pytest.mark.parametrize("story", OPEN, ids=lambda one: one.title)
def test_every_open_story(story) -> None:
    scene = story.first
    assert 130 <= len(scene.text.split()) <= 185 and scene.time in TIMES and len(scene.place) < 60
    everything = " ".join([scene.text, story.truth, story.goal, story.ends, *story.people, *story.places, *story.happens])  # fmt: skip
    for text in (scene.text, *story.people):
        assert text.count("“") == text.count("”"), text
    assert '"' not in everything and "  " not in everything
    assert not re.search(r"\b(?:sir|madam|lad|lass|you find yourself|palpable|the air is)\b", scene.text, re.I)  # fmt: skip
    assert len(scene.moves) == 3 and all(one[-1] in ".?”" and len(one) < 70 for one in scene.moves)
    assert len(story.people) == 4 and len(story.places) == 4 and len(story.happens) == 5
    for one in story.people:
        assert re.match(r"^[A-Z][^()]+ \((?:a man|a woman|neither man nor woman)\) - .+; talks like this: “.+”$", one), one  # fmt: skip
    it = story.riddle
    assert len(it.clues) == 3 and all(
        one.endswith(".") and len(one.split()) >= 8 for one in it.clues
    )
    assert it.who.split()[-1] not in " ".join(it.clues[:2]), "that would be too easy"
    assert any(it.who in one.partition(" (")[0] for one in story.people) or it.who in story.truth
    worn = {name for pool in POOLS.values() for name in pool} | set(WORN)
    assert not set(re.findall(r"[A-Z][a-z]{2,}", everything)) & worn


def test_they_are_the_ones_that_the_game_proposes() -> None:
    ideas = IDEAS.read_text(encoding="utf-8")
    for story in OPEN:
        assert f'title: "{story.title}"' in ideas and f'setting: "{story.setting}"' in ideas


def _begun(session: Session, story=OPEN[0]) -> int:
    cid = _town(session, level=1)
    campaign = session.get(Campaign, cid)
    campaign.setting = story.setting
    session.add(campaign)
    for turn in session.exec(select(Turn).where(Turn.campaign_id == cid, Turn.speaker == "DM")).all():  # fmt: skip
        session.delete(turn)
    session.flush()
    return cid


def _tell(session: Session, cid: int, scenes: int) -> None:
    for at in range(scenes):
        session.add(
            Turn(campaign_id=cid, speaker="DM", content=f"Snow falls, for the {at}th time.")
        )
    session.flush()


def test_things_happen_by_themselves(engine) -> None:
    story = OPEN[0]
    with Session(engine) as session:
        cid = _begun(session)
        assert story_behind(session, cid) is story and under_way(session, cid)
        told = behind(session, cid)
        assert NOT_YET in told and "in this very scene" not in told and story.happens[0] in told
        assert story.truth not in told and not_to_be_told(told) == [NOT_YET, story.happens[0]]
        _tell(session, cid, EVERY)
        told = behind(session, cid)
        assert (
            f"they see it or hear of it: {story.happens[0]}" in told
            and "happened already" not in told
        )
        _tell(session, cid, 1)
        told = behind(session, cid)
        assert f"happened already: {story.happens[0]}" in told and "in this very scene" not in told
        assert f"don't tell it yet: {story.happens[1]}" in told
        _tell(session, cid, 5 * EVERY)
        told = behind(session, cid)
        assert story.happens[4] in told and "don't tell it yet" not in told
        assert not under_way(session, cid), "after that there's other work again"
        assert story.truth in told and not_to_be_told(told) == [story.truth]


def test_nobody_lets_slip_what_they_do_not_know(engine) -> None:
    story = OPEN[0]
    with Session(engine) as session:
        cid = _begun(session)
        ask_the_question(session, cid)
        session.flush()
        assert story.truth not in behind(session, cid)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        was = state.current_location
        state.current_location = story.riddle.where
        session.add(state)
        session.flush()
        assert story.truth in behind(session, cid), "at the very place"
        state.current_location = was
        state.npcs_json = f'["{story.riddle.who}"]'
        session.flush()
        assert story.truth in behind(session, cid), "face to face"
        state.npcs_json = "[]"
        for number in range(2):
            add_event(session, cid, CLUE, {"title": story.riddle.quest, "clue": number})
        session.flush()
        assert story.truth in behind(session, cid), "two clues of three"


def test_the_storyteller_knows_and_says_each_line_once(engine) -> None:
    with Session(engine) as session:
        cid = _begun(session)
        context = build_campaign_context(session, cid, turn_limit=6)
        assert context.world.on_a_story
        _system, prompt = build_dm_prompt(context, "I knock at number seven.", [], "balanced")
        assert (
            "Kettle Kate" not in prompt
            and "she'd rather" not in prompt
            and "You finished the turnips." in prompt
        )
        session.add(Turn(campaign_id=cid, speaker="DM", content="“You finished the turnips. Bad people push the turnips about,” says the cook."))  # fmt: skip
        session.flush()
        assert "You finished the turnips" not in behind(session, cid)
        who = {one["who"] for ago in range(4) for one in _board(session, cid, ago)}
        assert not any({"Ashe", "Drill", "Pask", "Lyle"} & set(one.split()) for one in who)


def test_another_setting_is_nobody_s_story(engine) -> None:
    assert open_story("  a FISHING village whose harbor empties once a year down to the doors of an older village, and this year the doors are open. ")  # fmt: skip
    assert open_story("A fishing village.") is None
    with Session(engine) as session:
        cid = _town(session, level=1)
        assert behind(session, cid) == "" and not under_way(session, cid)


def test_it_begins_at_once_and_at_its_hour(settings) -> None:
    async def nobody(*_args, **_more):
        raise AssertionError("the storyteller isn't asked")
        yield ""

    story = open_story(OPEN[3].setting)
    with TestClient(create_app(settings)) as client:
        models = client.app.state.resources.models
        models.stream_dm = models.chat_structured = nobody
        hero = client.post("/api/heroes", json={"name": "Ash", "ancestry": "Human", "character_class": "Fighter"}).json()["id"]  # fmt: skip
        made = client.post("/api/campaigns", json={"title": story.title, "setting": story.setting, "tone": "salty", "protagonist_id": hero, "companion_ids": [], "lore_document_ids": []})  # fmt: skip
        cid = made.json()["id"]
        reply = client.post(f"/api/campaigns/{cid}/opening/stream", headers={"Idempotency-Key": "open-story-0001"})  # fmt: skip
        assert '"status":"complete"' in reply.text, reply.text[-800:]
        told = [one for one in client.get(f"/api/campaigns/{cid}").json()["turns"] if one["speaker"] == "DM"]  # fmt: skip
        assert [one["content"] for one in told] == [story.first.text]
        with Session(client.app.state.resources.engine) as session:
            assert current_time(session, cid) == (1, "dawn")
            state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
            assert (
                state.active_objective == story.goal and state.current_location == story.first.place
            )
            assert session.exec(select(CampaignOpening.status)).first() == "complete"
            quest = session.exec(select(Quest).where(Quest.title == story.riddle.quest)).one()
            assert quest.objective == story.goal and quest.status == "active"
            known = mysteries(session, cid)[story.riddle.quest]
            assert known.who == "Tamsin Penrose" and len(known.clues) == 3
            session.add(
                Quest(
                    campaign_id=cid, title="Find Davy Coombe", objective="Find out where he went."
                )
            )
            session.flush()
            assert without_answer(session, cid) is None
            quest.status = "complete"
            session.add(quest)
            session.flush()
            assert behind(session, cid) == "" and not under_way(session, cid), "it's over"
