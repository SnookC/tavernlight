"""A badly hurt companion drinks a healing potion from their pack (a bonus action) and still fights."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game import combat
from tests.game.party import make_party


def test_a_hurt_companion_drinks_and_the_potion_is_gone(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        ally = session.exec(
            select(Character).where(Character.campaign_id == cid, Character.role != "protagonist")
        ).one()
        ally.character_class = "Fighter"
        ally.max_hp, ally.current_hp = 40, 40  # hurt only once the fight has begun, so
        ally.inventory_json = json.dumps(["longsword"])  # no turn before ours drinks first
        session.add(ally)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["goblin"])
        fighter = next(
            c for c in combat._combatants(session, encounter.id) if c.character_id == ally.id
        )
        ally.current_hp = fighter.current_hp = 6
        ally.inventory_json = json.dumps(["longsword", "healing potion (2)"])
        session.add_all([ally, fighter])
        session.commit()
        events: list[str] = []
        assert combat.companion_potion(session, fighter, events) is True
        assert fighter.current_hp > 6 and any("drinks a healing potion" in e for e in events)
        session.flush()
        session.refresh(ally)
        assert json.loads(ally.inventory_json) == ["longsword", "healing potion"]
        fighter.current_hp = 39
        assert combat.companion_potion(session, fighter, []) is False  # not hurt enough
