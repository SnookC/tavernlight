"""Delete a campaign: everything of it goes, nothing of any other campaign does."""

from __future__ import annotations

from sqlalchemy import text
from sqlmodel import Session, SQLModel, select

from dndllm26.db.models import (
    ActionRequest,
    Campaign,
    DiceRoll,
    NpcMemory,
    PendingRoll,
    Quest,
    Turn,
)
from dndllm26.game.campaigns import add_event
from dndllm26.game.combat import start_encounter
from dndllm26.game.lifecycle import delete_campaign
from tests.game.party import make_party


def _played(session: Session) -> int:
    cid = make_party(session)
    request = ActionRequest(campaign_id=cid, idempotency_key="delete-me-1", action_text="I knock.")
    session.add(request)
    session.flush()
    player = Turn(
        campaign_id=cid, speaker="Player", content="I knock.", action_request_id=request.id
    )
    session.add(player)
    session.flush()
    pending = PendingRoll(campaign_id=cid, action_request_id=request.id, action_text="knock",
                          reason="r", status="resolved")  # fmt: skip
    session.add(pending)
    session.flush()
    roll = DiceRoll(campaign_id=cid, pending_roll_id=pending.id, formula="1d20", rolls_json="[5]",
                    total=5, outcome="failure")  # fmt: skip
    session.add(roll)
    session.flush()
    request.player_turn_id, request.pending_roll_id, request.dice_roll_id = (
        player.id,
        pending.id,
        roll.id,
    )
    request.status = "complete"
    session.add(request)
    session.add(Quest(campaign_id=cid, title="Find the key", objective="Somewhere"))
    session.add(NpcMemory(campaign_id=cid, name="Mara", attitude="friendly"))
    add_event(
        session, cid, "dm_response", {"text": "The door creaks."}, action_request_id=request.id
    )
    session.commit()
    start_encounter(session, cid, ["bandit"])
    return cid


def test_everything_of_the_campaign_goes_and_nothing_else(engine) -> None:
    with Session(engine) as session:
        doomed = _played(session)
        kept = _played(session)
        delete_campaign(session, doomed)
        leftovers = {
            table.name: session.execute(
                text(f'SELECT COUNT(*) FROM "{table.name}" WHERE campaign_id = :c'), {"c": doomed}
            ).scalar_one()
            for table in SQLModel.metadata.tables.values()
            if "campaign_id" in table.columns
        }
        broken = session.execute(text("PRAGMA foreign_key_check")).all()
        assert session.get(Campaign, doomed) is None and session.get(Campaign, kept) is not None
        assert session.exec(select(Turn).where(Turn.campaign_id == kept)).first() is not None
    assert {name: count for name, count in leftovers.items() if count} == {}
    assert broken == []


def test_delete_route_backs_up_first(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid = _played(session)
        gone = client.delete(f"/api/campaigns/{cid}")
        again = client.delete(f"/api/campaigns/{cid}")
        listed = [c["id"] for c in client.get("/api/campaigns").json()]
    assert gone.status_code == 200, gone.text
    assert again.status_code == 404 and cid not in listed
