"""Aura of Courage (paladin 10): the party can't be frightened while the paladin stands.
Empowered Strikes (monk 6): unarmed blows count as magical against stony hides."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.game.harm import apply_harm
from tests.game.test_harm import _party, _update


def test_a_high_level_paladin_keeps_fear_away(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero = _party(session)
        hero.character_class, hero.level = "Paladin", 10
        session.add(hero)
        session.commit()
        apply_harm(session, campaign_id, _update(conditions_gained=("Ash: frightened",)))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == []
        hero.level = 9
        session.add(hero)
        session.commit()
        apply_harm(session, campaign_id, _update(conditions_gained=("Ash: frightened",)))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == ["frightened"]


def test_a_level_six_monk_strikes_with_magic(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Character, Combatant
    from dndllm26.game.combat import _has_magic_weapon
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, me = _fight(session, "Monk", level=5)
        combatant = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert _has_magic_weapon(session, combatant) is False
        session.get(Character, me.id).level = 6
        assert _has_magic_weapon(session, combatant) is True
