"""Bows belong in the back line: archers start there, and shooting with a foe in your face is
at disadvantage."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant
from dndllm26.game.combat import encounter_detail, prepare_combat_action, start_encounter
from dndllm26.game.weapons import is_ranged
from tests.game.party import make_party


def _hero(pack: list[str]) -> Character:
    return Character(campaign_id=1, name="H", ancestry="Human", character_class="Rogue", level=1,
                     inventory_json=json.dumps(pack))  # fmt: skip


def test_bows_and_crossbows_are_ranged() -> None:
    assert is_ranged(_hero(["shortbow", "shortsword"]))
    assert is_ranged(_hero(["light crossbow"]))
    assert not is_ranged(_hero(["shortsword", "shortbow"]))
    assert not is_ranged(_hero([]))


def test_an_archer_starts_in_the_back_and_shooting_up_close_has_disadvantage(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.character_class, hero.inventory_json = "Rogue", json.dumps(["shortbow"])
        session.add(hero)
        session.commit()
        encounter = start_encounter(session, cid, ["bandit"])
        me = next(
            c
            for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id))
            if c.side == "party"
        )
        assert me.lane == "back"
        me.lane = "front"  # stepped up into the melee
        me.initiative = 99  # and it's their turn
        encounter.turn_index = 0
        session.add_all([me, encounter])
        session.commit()
        detail = encounter_detail(session, cid)
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        assert detail["current_combatant_id"] == detail["protagonist_combatant_id"]
        pending, _ = prepare_combat_action(
            session,
            campaign_id=cid,
            encounter_id=encounter.id,
            idempotency_key="point-blank",
            action_id="weapon_attack",
            target_id=foe["id"],
            destination_lane=None,
        )
        assert json.loads(pending.context_json).get("hindered_by") == "Shooting in melee"


def test_the_attack_button_says_what_tilts_the_roll(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.character_class, hero.inventory_json = "Rogue", json.dumps(["shortbow"])
        session.add(hero)
        session.commit()
        encounter = start_encounter(session, cid, ["bandit"])
        me = next(
            c
            for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id))
            if c.side == "party"
        )
        me.lane, me.initiative = "front", 99
        encounter.turn_index = 0
        session.add_all([me, encounter])
        session.commit()
        attack = next(
            a for a in encounter_detail(session, cid)["legal_actions"] if a["id"] == "weapon_attack"
        )
        assert attack["edge"] == "Disadvantage: Shooting in melee"
        me.conditions_json = json.dumps(["vexing"])
        session.add(me)
        session.commit()
        attack = next(
            a for a in encounter_detail(session, cid)["legal_actions"] if a["id"] == "weapon_attack"
        )
        assert attack["edge"] == ("Advantage (Vex) and disadvantage (Shooting in melee) cancel out")
