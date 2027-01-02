"""What's written in our adventures says what it says, whoever tells the story."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Campaign, CampaignAdventure, CampaignOpening, Turn, WorldState
from dndllm26.game.adventure_store import adventure_snapshot, begin_story
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.on_paper import (
    FIRST_OPEN,
    LOOK_FOR_IT,
    _idea,
    guide_line,
    in_its_own_words,
    now_read,
    worth_reading,
)
from dndllm26.game.papers import papers, written_in
from dndllm26.game.rules import decide_roll
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.stories.handouts import HANDOUTS, OURS
from dndllm26.game.stories.open_stories import OPEN
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign
from tests.game.test_jobs import _town

LAMP_ROOM = "The lamp room smells of oil and wet sand. A logbook sticks out from under the tray."


def _at(session: Session, story: int, part: int, *scenes: str) -> int:
    cid = _town(session, level=2)
    begin_story(session, cid, BY_NUMBER[story], met=True)
    for scene in scenes:
        session.add(Turn(campaign_id=cid, speaker="DM", content=scene))
    link = session.get(CampaignAdventure, cid)
    link.current_position = part
    session.add(link)
    session.commit()
    return cid


def test_every_adventure_has_some() -> None:
    open_ones = {FIRST_OPEN + at for at in range(len(OPEN))}
    assert {one.story for one in HANDOUTS} == set(BY_NUMBER) | open_ones
    assert len(HANDOUTS) == len(OURS) >= 100
    assert all(one.story in open_ones and one.part == 0 or one.part < len(BY_NUMBER[one.story].parts) for one in HANDOUTS)  # fmt: skip


@pytest.mark.parametrize("one", HANDOUTS, ids=lambda one: f"{one.story}-{one.part}-{one.title}")
def test_it_is_shown_as_what_it_is(one) -> None:
    shown = one.words("Cora Vale")
    [paper] = written_in(shown)
    assert (paper.title, paper.kind, paper.signed) == (one.title, one.kind, one.signed)
    assert paper.text == one.text.replace("{hero}", "Cora Vale")
    assert "{" not in shown and "“" not in one.text and '"' not in one.text
    assert one.lead[0].isupper() and one.lead[-1] in ":"


def test_whoever_reads_it_sees_it(engine) -> None:
    with Session(engine) as session:
        cid = _at(session, 2, 1, LAMP_ROOM)
        context = build_campaign_context(session, cid, turn_limit=6)
    lately = [LAMP_ROOM]
    words = now_read(context, "I read the logbook.", "Cora", lately)
    assert "I have put sand in my own lamp tonight" in words
    assert now_read(context, "Read Josune's logbook.", "Cora", ["A gull."]) == words
    assert now_read(context, "I search the lamp room.", "Cora", ["A gull."]) == words
    assert now_read(context, "I burn the logbook.", "Cora", lately) == ""
    assert now_read(context, "I read the logbook.", "Cora", ["The inn is loud."]) == ""
    assert now_read(context, "I ask Tobiah what he wants here.", "Cora", lately) == ""


def test_what_the_storyteller_made_up_gives_way(engine) -> None:
    with Session(engine) as session:
        cid = _at(session, 2, 1, LAMP_ROOM)
        context = build_campaign_context(session, cid, turn_limit=6)
    told = (
        "You open the logbook in the lamp room. It reads: “The ship came at nine.” Tobiah coughs."
    )
    mended = in_its_own_words(told, context, "Cora")
    assert "The ship came at nine" not in mended and mended.endswith("Tobiah coughs.")
    assert "I will ask Perpetua to her face.”" in mended
    other = "A sign on the stairs of the lamp room reads: “Mind your head.”"
    assert in_its_own_words(other, context, "Cora") == other


def test_what_was_read_is_read(engine) -> None:
    with Session(engine) as session:
        cid = _at(session, 2, 1, LAMP_ROOM)
        [log] = adventure_snapshot(session, cid).papers
        assert "Josune's logbook" in guide_line([log]) and guide_line([]) == ""
        session.add(Turn(campaign_id=cid, speaker="DM", content=f"{log.words('Cora')}\n\nA gull."))
        session.commit()
        assert adventure_snapshot(session, cid).papers == ()
        assert [one["title"] for one in papers(session, cid)] == ["Josune's logbook"]


def test_it_is_one_of_the_ideas(engine) -> None:
    with Session(engine) as session:
        cid = _at(session, 2, 1, LAMP_ROOM)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.choices_json = json.dumps(["Climb down.", "Call out.", "Wait."])
        worth_reading(session, cid)
        worth_reading(session, cid)
        assert json.loads(state.choices_json) == ["Read Josune's logbook.", "Climb down.", "Call out."]  # fmt: skip
        session.add(Turn(campaign_id=cid, speaker="DM", content="Stairs, and more stairs."))
        state.current_location, state.choices_json = "the lamp room", "[]"
        worth_reading(session, cid)
        assert json.loads(state.choices_json) == [LOOK_FOR_IT]
        state.current_location, state.choices_json = "the fish quay", "[]"
        worth_reading(session, cid)
        assert json.loads(state.choices_json) == []


@pytest.mark.parametrize("one", HANDOUTS, ids=lambda one: f"{one.story}-{one.part}-{one.title}")
def test_the_idea_leads_to_it(one) -> None:
    there = SimpleNamespace(papers=(one,))
    context = SimpleNamespace(
        adventure=there, world=SimpleNamespace(delve="", current_location="somewhere")
    )
    assert now_read(context, _idea(one), "Cora", []) == one.words("Cora")
    assert len(_idea(one)) < 68


def test_no_dice_for_reading(engine) -> None:
    async def nobody(*_args, **_more):
        raise AssertionError("the referee isn't asked")

    with Session(engine) as session:
        cid = _at(session, 2, 1, LAMP_ROOM)
        context = build_campaign_context(session, cid, turn_limit=6)
    models = SimpleNamespace(chat_structured=nobody, utility_model="u")
    assert not asyncio.run(decide_roll(models, context, "I read the logbook")).requires_roll


def test_the_scene_goes_on_from_it(settings) -> None:
    asked = []

    async def told(system, prompt, **_more):
        asked.append(prompt)
        for piece in ("Behind you somebody has stopped breathing on the stairs. ", "He's young, he's holding a torch, and he's very sorry about it."):  # fmt: skip
            yield piece

    async def structured(_system, _prompt, schema, **_more):
        raise __import__("dndllm26.core.errors", fromlist=["ModelResponseError"]).ModelResponseError("no")  # fmt: skip

    with TestClient(create_app(settings)) as client:
        cid = _campaign(client)
        models = client.app.state.resources.models
        models.stream_dm, models.chat_structured = told, structured
        with Session(client.app.state.resources.engine) as session:
            begin_story(session, cid, BY_NUMBER[2], met=True)
            session.add(Turn(campaign_id=cid, speaker="DM", content=LAMP_ROOM))
            for opening in session.exec(select(CampaignOpening)).all():
                opening.status = "complete"
                session.add(opening)
            link = session.get(CampaignAdventure, cid)
            link.current_position = 1
            session.add(link)
            session.commit()
        reply = client.post(
            f"/api/campaigns/{cid}/actions/stream",
            json={"content": "I read the logbook."},
            headers={"Idempotency-Key": "handout-0001"},
        )
        assert '"status":"complete"' in reply.text, reply.text[-900:]
        assert "It has been shown whole" in asked[0]
        found = client.get(f"/api/campaigns/{cid}").json()
        last = [one for one in found["turns"] if one["speaker"] == "DM"][-1]["content"]
        assert last.startswith("It smells of fish oil.") and "holding a torch" in last
        assert last.count("I will ask Perpetua to her face.") == 1
        assert found["papers"][0]["title"] == "Josune's logbook"
        assert found["papers"][0]["raw"] in last


def test_an_open_story_has_its_own(engine) -> None:
    story = OPEN[3]
    with Session(engine) as session:
        cid = _town(session)
        campaign = session.get(Campaign, cid)
        campaign.setting = story.setting
        session.add(campaign)
        scene = "The reeve's hearth is cold, and a half-burned contract sticks out of the ash."
        session.add(Turn(campaign_id=cid, speaker="DM", content=scene))
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=6)
        assert "The half-burned contract" in context.world.behind
        words = now_read(context, "I read the contract.", "Cora", [scene])
        assert "send down one to keep the lamps" in words
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.choices_json = "[]"
        worth_reading(session, cid)
        assert json.loads(state.choices_json) == ["Read the half-burned contract."]
        session.add(Turn(campaign_id=cid, speaker="DM", content=words))
        session.commit()
        titles = [one.title for one in build_campaign_context(session, cid, turn_limit=6).world.on_paper]  # fmt: skip
        assert titles == ["The writing over the chapel door"]


def test_a_poster_stays_on_its_chimney(engine) -> None:
    """She picked up a scrap beside a dead centipede, and read the poster from the inn that she had left three scenes before."""
    from dataclasses import replace

    inn, market = (
        "A paper hangs on the chimney of the Sheep's Head.",
        "The centipede lies still on the market's wet stones. A small paper lies beside it.",
    )
    with Session(engine) as session:
        cid = _at(session, 29, 0, inn, market)
        context = build_campaign_context(session, cid, turn_limit=6)
    context = replace(context, world=replace(context.world, current_location="The Market"))
    assert (
        now_read(
            context,
            "I pick up the small paper near the giant centipede's corpse.",
            "Sable",
            [market, inn],
        )
        == ""
    )
    assert "FIFTY GOLD" in now_read(context, "I read the paper on the chimney.", "Sable", [inn])
