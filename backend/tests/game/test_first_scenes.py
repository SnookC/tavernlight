"""Every adventure of ours begins with words of ours, and nobody has to wait for them."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from dndllm26.db.models import CampaignOpening, GameEvent, Turn, WorldState
from dndllm26.game.adventure_store import adventure_snapshot, begin_story
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.clock import TIMES, current_time
from dndllm26.game.openings import RESET, first_scene
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.stories.first_scenes import FIRST
from dndllm26.main import create_app
from tests.api.test_successor_routes import _campaign


@pytest.mark.parametrize("number", sorted(FIRST))
def test_every_first_scene(number) -> None:
    scene, story = FIRST[number], BY_NUMBER[number]
    words = len(scene.text.split())
    assert 130 <= words <= 185 and scene.time in TIMES
    assert scene.text.count("“") == scene.text.count("”") > 0 and '"' not in scene.text
    # Somebody is there, has a name from the adventure, and wants something.
    names = {word for line in story.parts[0].people for word in re.findall(r"[A-Z][a-z]{2,}", line.partition(" - ")[0])}  # fmt: skip
    assert names & set(re.findall(r"[A-Z][a-z]{2,}", scene.text)), names
    assert re.search(r"\byou\b", scene.text, re.I)
    assert not re.search(
        r"\b(?:sir|madam|lad|lass|you find yourself|palpable|the air is)\b", scene.text, re.I
    )
    assert len(scene.moves) == 3 and all(
        one.endswith((".", "?")) and len(one) < 70 for one in scene.moves
    )
    assert scene.people and len(scene.place) < 60


def test_all_of_them_have_one() -> None:
    assert set(FIRST) == set(BY_NUMBER)


def test_it_is_there_at_once(settings) -> None:
    async def nobody(*_args, **_more):
        raise AssertionError("the storyteller isn't asked")
        yield ""

    with TestClient(create_app(settings)) as client:
        cid = _campaign(client)
        models = client.app.state.resources.models
        models.stream_dm = models.chat_structured = nobody
        with Session(client.app.state.resources.engine) as session:
            begin_story(session, cid, BY_NUMBER[24], met=True)
            for turn in session.exec(
                select(Turn).where(Turn.campaign_id == cid, Turn.speaker == "DM")
            ).all():
                session.delete(turn)
            opening = session.exec(select(CampaignOpening).where(CampaignOpening.campaign_id == cid)).first() or CampaignOpening(campaign_id=cid)  # fmt: skip
            opening.status, opening.idempotency_key = "needed", None
            session.add(opening)
            session.commit()
        reply = client.post(
            f"/api/campaigns/{cid}/opening/stream", headers={"Idempotency-Key": "first-scene-24"}
        )
        assert '"status":"complete"' in reply.text, reply.text[-800:]
        detail = client.get(f"/api/campaigns/{cid}").json()
        told = [one for one in detail["turns"] if one["speaker"] == "DM"]
        assert told[-1]["content"] == FIRST[24].text
        with Session(client.app.state.resources.engine) as session:
            assert current_time(session, cid) == (1, "evening")
            state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
            assert state.current_location == FIRST[24].place and "child's hat" in state.choices_json
            assert "Edmund Tallow" in state.npcs_json
            assert adventure_snapshot(session, cid).read_aloud == "", "it has been read"
            assert build_campaign_context(session, cid, turn_limit=5).world.active_objective == BY_NUMBER[24].parts[0].goal  # fmt: skip


def test_whoever_throws_it_away_gets_another(engine) -> None:
    from tests.game.test_jobs import _town

    with Session(engine) as session:
        cid = _town(session, level=1)
        assert first_scene(session, cid) is None
        begin_story(session, cid, BY_NUMBER[2], met=True)
        assert first_scene(session, cid) is FIRST[2]
        add_event(session, cid, RESET, {})
        session.flush()
        assert session.exec(select(GameEvent).where(GameEvent.event_type == RESET)).first()
        assert first_scene(session, cid) is None
