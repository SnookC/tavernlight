"""A fight that began under older rules shows and deals the hero's real weapon damage."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.combat import encounter_detail, hero_fight_damage
from tests.game.test_barbarian_paladin import _fight


def test_old_fight_catches_up_with_the_bow(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Rogue")
        me.inventory_json = json.dumps(["shortbow", "lockpicks"])
        session.add(me)
        mine = session.exec(select(Combatant).where(Combatant.character_id == me.id)).one()
        mine.damage_formula = "1d8+2"  # recorded under the old rules
        session.add(mine)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        session.refresh(mine)
        expected = hero_fight_damage(session.get(Character, me.id))
    assert expected.startswith("1d6")
    assert mine.damage_formula == expected
    attack = next(a for a in detail["legal_actions"] if a["id"] == "weapon_attack")
    assert "1d6" in json.dumps(attack)
