"""Before the first move, the player can ask for a different opening scene."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import CampaignOpening, Turn, WorldState
from dndllm26.game.openings import complete_opening, reset_opening
from dndllm26.game.types import WorldUpdate
from tests.game.party import make_party
from tests.game.test_gm_quests import _turn


def _opened(session: Session) -> int:
    cid = make_party(session, companions=0)
    opening = session.exec(select(CampaignOpening).where(CampaignOpening.campaign_id == cid)).one()
    complete_opening(
        session,
        opening_id=opening.id,
        narration="Rain falls on the Lantern Gate.",
        world_update=WorldUpdate(
            location="Lantern Gate",
            objective="Get in",
            summary="Rain.",
            choices=("Knock.",),
            facts=("The gate is shut",),
        ),  # fmt: skip
    )
    return cid


def test_a_fresh_opening_clears_the_first_scene(engine) -> None:
    with Session(engine) as session:
        cid = _opened(session)
        reset_opening(session, cid)
        opening = session.exec(
            select(CampaignOpening).where(CampaignOpening.campaign_id == cid)
        ).one()
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        speakers = session.exec(select(Turn.speaker).where(Turn.campaign_id == cid)).all()
    assert opening.status == "needed" and opening.idempotency_key is None
    assert state.current_location == "Campaign opening" and json.loads(state.facts_json) == []
    assert "DM" not in speakers


def test_not_once_the_story_has_begun(engine) -> None:
    with Session(engine) as session:
        cid = _opened(session)
        _turn(session, cid, "first-move")
        with pytest.raises(ConflictError):
            reset_opening(session, cid)


def test_opening_reset_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid = _opened(session)
        assert client.post(f"/api/campaigns/{cid}/opening/reset").status_code == 200
        assert client.post(f"/api/campaigns/{cid}/opening/reset").status_code == 409
