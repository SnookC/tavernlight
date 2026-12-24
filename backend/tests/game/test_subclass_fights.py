"""Subclass features at work in real fights and rests."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, DiceRoll, Encounter
from dndllm26.game.combat import (
    apply_combat_roll,
    prepare_combat_action,
    start_encounter,
)
from tests.game.test_barbarian_paladin import _fight


class Fours:
    def randint(self, _low: int, high: int) -> int:
        return min(4, high)


def _fixed_dice(monkeypatch) -> None:
    from dndllm26.game import combat

    from dndllm26.game import subclasses

    real = combat.roll_formula
    fixed = lambda formula, *a, **k: real(formula, random_source=Fours())  # noqa: E731
    monkeypatch.setattr(combat, "roll_formula", fixed)
    monkeypatch.setattr(subclasses, "roll_formula", fixed)


def _with_path(session, character_class: str, level: int, path: str, foes=("bandit",)):
    """A fresh fight for a hero who already follows a path (set before the fight starts)."""
    first, me = _fight(session, character_class, level=level)
    first.status = "victory"
    session.add(first)
    hero = session.get(Character, me.id)
    resources = json.loads(hero.resources_json or "{}")
    resources["subclass"] = path
    hero.resources_json = json.dumps(resources)
    session.add(hero)
    session.commit()
    encounter = start_encounter(session, first.campaign_id, list(foes))
    session.commit()
    return encounter, hero


def _party(session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).first()


def _foe(session, encounter) -> Combatant:
    return next(
        c
        for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
        if c.side == "enemy"
    )


def _act(session, encounter, action_id, target_id=None, natural=15, key="k"):
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id=action_id,
        target_id=target_id,
        destination_lane=None,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id,
        pending_roll_id=pending.id,
        formula=pending.formula,
        rolls_json=json.dumps([natural]),
        modifier=0,
        total=natural + 10,
        dc=pending.dc,
        outcome="success",
        reason=pending.reason,
    )
    session.add(roll)
    session.flush()
    events = apply_combat_roll(session, pending.id, roll)
    pending.status = "resolved"
    session.add(pending)
    session.commit()
    return pending, events


def test_a_champion_crits_on_nineteen_but_a_battle_master_does_not(engine) -> None:
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Fighter", 3, "champion")
        _, events = _act(session, encounter, "weapon_attack", _foe(session, encounter).id, 19)
        assert "Critical hit!" in events
    with Session(engine) as session:
        encounter, _ = _with_path(session, "Fighter", 3, "battle_master")
        _, events = _act(session, encounter, "weapon_attack", _foe(session, encounter).id, 19, "b")
        assert "Critical hit!" not in events


def test_life_clerics_heal_more(engine) -> None:
    from dndllm26.game.field_healing import field_heal
    from tests.game.party import make_party, protagonist

    class Ones:
        def randint(self, _low: int, _high: int) -> int:
            return 1

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Cleric", 3
        hero.max_hp, hero.current_hp = 30, 5
        hero.resources_json = json.dumps({"subclass": "life"})
        hero.inventory_json = json.dumps(["healing potion"])
        session.add(hero)
        session.commit()
        field_heal(session, campaign_id, hero.id, "cure_wounds", hero.id, dice=Ones())
        session.refresh(hero)
        # 2d8 and Wisdom, and Disciple of Life: 2 + the slot's level
        healed = 2 + (hero.wisdom - 10) // 2 + 3
        assert hero.current_hp == 5 + healed


def test_a_fiend_warlock_drinks_from_a_kill(engine) -> None:
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Warlock", 3, "fiend", foes=("bandit", "bandit"))
        me = _party(session, encounter)
        me.current_hp = 3
        session.add(me)
        foe = _foe(session, encounter)
        foe.current_hp = 1
        session.add(foe)
        session.commit()
        _, events = _act(session, encounter, "eldritch_blast", foe.id, 15, "d1")
        assert any("Dark One's Blessing" in e for e in events)


def test_short_rests_refill_natural_recovery(engine) -> None:
    from dndllm26.game.catalog import normalise_resources
    from dndllm26.game.progression import rest_party
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Druid", 6
        resources = normalise_resources("Druid", 6, {})
        resources["spell_slots"] = {key: 0 for key in resources["spell_slots"]}
        resources["subclass"] = "land"
        hero.resources_json = json.dumps(resources)
        session.add(hero)
        session.commit()
        rest_party(session, campaign_id, "short", 0)
        session.refresh(hero)
        after = json.loads(hero.resources_json)
        assert sum(after["spell_slots"].values()) >= 1
        assert after["natural_recovery_used"] is True


def test_draconic_hit_points_grow_with_each_level(engine) -> None:
    from dndllm26.db.models import Campaign
    from dndllm26.game.progression import apply_levels
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.character_class, hero.level = "Sorcerer", 3
        hero.resources_json = json.dumps({"subclass": "draconic"})
        session.add(hero)
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 4  # level 4
        session.add(campaign)
        session.commit()
        before = hero.max_hp
        apply_levels(session, campaign)  # the caller commits; read the sheet as it now stands
        con = (hero.constitution - 10) // 2
        assert hero.max_hp == before + max(1, 4 + con) + 1


def test_companions_pick_paths_when_a_fight_starts(engine) -> None:
    from tests.game.party import make_party, protagonist

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        ally = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        ally.level = 3
        hero = protagonist(session, campaign_id)
        hero.level = 3
        session.add_all([ally, hero])
        session.commit()
        start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        session.refresh(ally)
        assert json.loads(ally.resources_json)["subclass"] == "life"
        assert Encounter  # keep the import honest


def test_the_arcane_ward_survives_the_heros_first_action(engine) -> None:
    with Session(engine) as session:
        encounter, hero = _with_path(session, "Wizard", 3, "abjuration")
        foe = _foe(session, encounter)
        foe.current_hp = foe.max_hp = 60
        session.add(foe)
        session.commit()
        prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="ward",
            action_id="fire_bolt",
            target_id=foe.id,
            destination_lane=None,
        )
        assert json.loads(_party(session, encounter).resources_json).get("ward_most", 0) > 0
