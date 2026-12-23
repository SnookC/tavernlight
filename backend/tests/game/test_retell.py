"""Retell: ask the GM to tell the last scene again, when nothing but the telling changed."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import ActionRequest, NpcMemory, Turn, WorldState
from dndllm26.game.factions import faction_lines
from dndllm26.game.retell import retell_last
from tests.game.test_gm_quests import _ready, _turn


def _state(session: Session, cid: int) -> tuple[str, list[str]]:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    session.refresh(state)
    return state.current_location, json.loads(state.facts_json)


def test_a_purely_narrative_scene_can_be_told_again(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "t-0001", facts=("The gate is old",))
        before = _state(session, cid)
        turns_before = len(session.exec(select(Turn).where(Turn.campaign_id == cid)).all())
        _turn(
            session,
            cid,
            "t-0002",
            facts=("The gate is old", "A ghost haunts the mill"),
            npc_attitudes=("Holt: hostile - you insulted him",),
            faction_standing=("City Watch: wary - you were rude",),
        )
        result = retell_last(session, cid)
        assert result == {"action": "Act."}
        assert _state(session, cid) == before
        assert len(session.exec(select(Turn).where(Turn.campaign_id == cid)).all()) == turns_before
        assert session.exec(select(NpcMemory).where(NpcMemory.campaign_id == cid)).first() is None
        assert faction_lines(session, cid) == ()
        assert (
            session.exec(
                select(ActionRequest).where(ActionRequest.idempotency_key == "t-0002")
            ).first()
            is None
        )
        _turn(session, cid, "t-0003", facts=("The gate is old", "The mill is quiet"))
        assert _state(session, cid)[1][-1] == "The mill is quiet"


def test_items_changing_hands_cannot_be_retold(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "i-0001", items_gained=("silver key",))
        with pytest.raises(ConflictError, match="already"):
            retell_last(session, cid)


def test_a_scene_with_a_dice_roll_cannot_be_retold(engine) -> None:
    from dndllm26.game.play import create_pending_roll, prepare_action
    from dndllm26.game.schemas import RollDecisionOutput

    with Session(engine) as session:
        cid = _ready(session)
        prep = prepare_action(session, campaign_id=cid, idempotency_key="r-0001",
                              action="I climb.", prompt_history_limit=10, stale_seconds=900)  # fmt: skip
        create_pending_roll(
            session,
            request_id=prep.request_id,
            decision=RollDecisionOutput(
                requires_roll=True, ability="Strength", skill="Athletics", dc=10, reason="Climb"
            ),
        )
        session.commit()
        with pytest.raises(ConflictError, match="dice"):
            retell_last(session, cid)


def test_nothing_to_retell_at_the_start(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        with pytest.raises(ConflictError):
            retell_last(session, cid)


def test_only_the_latest_snapshot_is_kept(engine) -> None:
    from dndllm26.db.models import GameEvent

    with Session(engine) as session:
        cid = _ready(session)
        _turn(session, cid, "k-0001")
        _turn(session, cid, "k-0002")
        snapshots = session.exec(
            select(GameEvent).where(GameEvent.event_type == "turn_snapshot")
        ).all()
    assert len(snapshots) == 1


def test_retell_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            cid = _ready(session)
        assert client.post(f"/api/campaigns/{cid}/retell").status_code == 409
        with Session(resources.engine) as session:
            _turn(session, cid, "route-0001")
        response = client.post(f"/api/campaigns/{cid}/retell")
    assert response.status_code == 200 and response.json() == {"action": "Act."}


def test_a_note_for_the_retelling_reaches_the_gm_once(engine) -> None:
    from dndllm26.game.campaigns import add_event, build_campaign_context
    from dndllm26.game.prompts import build_dm_prompt
    from dndllm26.game.retell import add_retell_note
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session)
        add_retell_note(session, cid, "  Make Mara friendlier, and less gore.  ")
        context = build_campaign_context(session, cid, turn_limit=4)
        _system, user = build_dm_prompt(context, "I knock.", [])
        assert "Make Mara friendlier, and less gore." in user
        add_event(session, cid, "dm_response", {"text": "Mara smiles."})  # the retold scene
        session.commit()
        later = build_campaign_context(session, cid, turn_limit=4)
    assert later.world.retell_note == ""
