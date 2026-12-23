"""Orders for companions: go all out (the default) or hold their magic for later."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Character
from dndllm26.game import combat
from dndllm26.game.companion_orders import orders_of, set_orders
from tests.game.party import make_party


def _cleric(session: Session) -> tuple[int, Character]:
    cid = make_party(session, companions=1)
    ally = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role != "protagonist")
    ).one()
    ally.character_class = "Cleric"
    session.add(ally)
    session.commit()
    return cid, ally


def test_orders_are_set_kept_and_checked(engine) -> None:
    with Session(engine) as session:
        cid, ally = _cleric(session)
        assert orders_of(ally) == "all_out"
        set_orders(session, cid, ally.id, "hold_magic")
        assert orders_of(session.get(Character, ally.id)) == "hold_magic"
        with pytest.raises(ValidationError):
            set_orders(session, cid, ally.id, "dance")


def test_a_companion_holding_magic_heals_only_the_dying(engine) -> None:
    with Session(engine) as session:
        cid, ally = _cleric(session)
        set_orders(session, cid, ally.id, "hold_magic")
        hero = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
        ).one()
        encounter = combat.start_encounter(session, cid, ["goblin"])
        everyone = combat._combatants(session, encounter.id)
        healer = next(c for c in everyone if c.character_id == ally.id)
        me = next(c for c in everyone if c.character_id == hero.id)
        party = [c for c in everyone if c.side == "party"]
        me.current_hp = 2  # hurt, but on their feet
        assert combat.companion_heals(session, healer, party, []) is False
        me.current_hp = 0  # dying: now the slot is worth it
        events: list[str] = []
        assert combat.companion_heals(session, healer, party, events) is True
        slots = json.loads(session.get(Character, ally.id).resources_json)["spell_slots"]
    assert sum(slots.values()) >= 0 and events


def test_orders_survive_a_long_rest(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        cid, ally = _cleric(session)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "The Stonehill Inn"
        session.add(state)
        set_orders(session, cid, ally.id, "hold_magic")
        rest_party(session, cid, "long", 0)
        assert orders_of(session.get(Character, ally.id)) == "hold_magic"


def test_orders_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        resources = client.app.state.resources
        with Session(resources.engine) as session:
            cid, ally = _cleric(session)
            ally_id = ally.id
        ok = client.post(
            f"/api/campaigns/{cid}/characters/{ally_id}/orders", json={"orders": "hold_magic"}
        )
        bad = client.post(
            f"/api/campaigns/{cid}/characters/{ally_id}/orders", json={"orders": "nap"}
        )
    assert ok.status_code == 200 and bad.status_code == 422
