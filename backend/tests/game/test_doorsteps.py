"""Every chapter of ours has first words, and a move that leads to them."""

from __future__ import annotations

import asyncio
from dataclasses import replace
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.db.models import CampaignAdventure, CampaignOpening, Turn, WorldState
from dndllm26.game.adventure_store import (
    adventure_detail,
    adventure_snapshot,
    at_the_doorstep,
    begin_story,
    move_story_on,
)
from dndllm26.game.arrivals import first_words
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.rules import decide_roll
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.stories.doorsteps import DOORSTEPS, in_print, is_the_step, steps_in
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign
from tests.game.test_jobs import _town

CHAPTERS = [(story.number, at) for story in BY_NUMBER.values() for at, part in enumerate(story.parts) if at and part.read]  # fmt: skip


def test_every_chapter_has_one() -> None:
    assert sorted(DOORSTEPS) == sorted(CHAPTERS)
    assert len(set(DOORSTEPS.values())) > len(DOORSTEPS) - 3


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_a_step_is_an_idea_like_others(chapter) -> None:
    move, part = DOORSTEPS[chapter], BY_NUMBER[chapter[0]].parts[chapter[1]]
    assert move.endswith(".") and len(move) < 68 and move[0].isupper()
    assert steps_in(move, move, part.places, part.title) and is_the_step(move.rstrip("."), move)
    printed = in_print(part.read)
    assert printed.count("“") == printed.count("”")
    assert not printed.count(" '"), printed


def test_speech_looks_like_speech() -> None:
    assert in_print("'They aren't howling,' she says. 'They're counting.'") == "“They aren't howling,” she says. “They're counting.”"  # fmt: skip
    assert in_print("somebody's grandmother and the city's colors") == "somebody's grandmother and the city's colors"  # fmt: skip


def test_who_goes_there() -> None:
    part = BY_NUMBER[2].parts[3]  # Gull Rock
    step = DOORSTEPS[2, 3]
    assert steps_in("I take a boat and go to Gull Rock.", step, part.places, part.title)
    assert not steps_in("I go back to the inn.", step, part.places, part.title)
    assert not steps_in("I ask Marchetti about Gull Rock.", step, part.places, part.title)
    assert not steps_in("I go to Gull Rock.", "", part.places, part.title)


def test_the_first_idea_leads_there(engine) -> None:
    with Session(engine) as session:
        cid = _town(session, level=2)
        begin_story(session, cid, BY_NUMBER[2], met=True)
        session.add(Turn(campaign_id=cid, speaker="DM", content="The ship sits on the bar."))
        session.commit()
        assert adventure_snapshot(session, cid).opens_with == "", "that's the opening's"
        move_story_on(session, cid)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        ideas = json.loads(state.choices_json)
        assert ideas[0] == DOORSTEPS[2, 1] and len(ideas) <= 3
        at_the_doorstep(session, cid)
        assert json.loads(state.choices_json).count(DOORSTEPS[2, 1]) == 1
        assert adventure_detail(session, cid)["onward"] == DOORSTEPS[2, 1]
        context = build_campaign_context(session, cid, turn_limit=6)
        words = first_words(context, DOORSTEPS[2, 1])
        assert words.startswith("A hundred and twelve steps, and at the top a lamp")
        assert first_words(context, "I ask the harbormaster about the crew.") == ""
        assert first_words(replace(context, adventure=None), DOORSTEPS[2, 1]) == ""
        # Somebody who does something else for five moves isn't asked any more.
        state.choices_json = "[]"
        for at in range(5):
            session.add(Turn(campaign_id=cid, speaker="DM", content=f"Something else, {at}."))
        session.flush()
        at_the_doorstep(session, cid)
        assert json.loads(state.choices_json) == []
        # And once it's told, it's told.
        session.add(Turn(campaign_id=cid, speaker="DM", content=f"{words}\n\nA gull looks in."))
        session.flush()
        there = adventure_snapshot(session, cid)
        assert there.opens_with == there.doorstep == there.read_aloud == ""


def test_the_move_reads_it_out(settings) -> None:
    asked = []

    async def told(system, prompt, **_more):
        asked.append(prompt)
        for piece in ("A hundred and twelve steps, and at the top a lamp the size of a cart, choked with sand. ", "Somebody has left a boot on the stairs. ", "It's still wet."):  # fmt: skip
            yield piece

    async def structured(_system, _prompt, schema, **_more):
        raise __import__("dndllm26.core.errors", fromlist=["ModelResponseError"]).ModelResponseError("no")  # fmt: skip

    with TestClient(create_app(settings)) as client:
        cid = _campaign(client)
        models = client.app.state.resources.models
        models.stream_dm, models.chat_structured = told, structured
        with Session(client.app.state.resources.engine) as session:
            begin_story(session, cid, BY_NUMBER[2], met=True)
            session.add(Turn(campaign_id=cid, speaker="DM", content="The ship sits on the bar."))
            for opening in session.exec(select(CampaignOpening)).all():
                opening.status = "complete"
                session.add(opening)
            link = session.get(CampaignAdventure, cid)
            link.current_position = 1
            session.add(link)
            session.commit()
        reply = client.post(
            f"/api/campaigns/{cid}/actions/stream",
            json={"content": DOORSTEPS[2, 1]},
            headers={"Idempotency-Key": "doorstep-0001"},
        )
        assert '"status":"complete"' in reply.text, reply.text[-900:]
        assert "The scene has begun already" in asked[0]
        last = [one for one in client.get(f"/api/campaigns/{cid}").json()["turns"] if one["speaker"] == "DM"][-1]["content"]  # fmt: skip
        assert last.startswith("A hundred and twelve steps") and last.count("A hundred and twelve steps") == 1  # fmt: skip
        assert last.index("A rope hangs out of it.") < last.index("a boot on the stairs")
        first = reply.text.index("narration_delta")
        assert "A rope hangs out of it." in reply.text[first : first + 400]


def test_no_dice_on_a_doorstep(engine) -> None:
    async def nobody(*_args, **_more):
        raise AssertionError("the referee isn't asked")

    with Session(engine) as session:
        cid = _town(session, level=2)
        begin_story(session, cid, BY_NUMBER[25], met=True)
        session.add(Turn(campaign_id=cid, speaker="DM", content="The soup is carried out."))
        link = session.get(CampaignAdventure, cid)
        link.current_position = 2
        session.add(link)
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=6)
    models = SimpleNamespace(chat_structured=nobody, utility_model="u")
    found = asyncio.run(decide_roll(models, context, "slip away to the harp room"))
    assert not found.requires_roll and not found.claims_too_much and not found.encounter_enemies
