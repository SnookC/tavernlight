"""Sneak Attack as in the rules: your weapon plus the sneak dice, only with advantage or an ally
beside the foe."""

from __future__ import annotations

import pytest

import json

from sqlmodel import Session

from dndllm26.db.models import Combatant
from dndllm26.game.combat import attack_damage_formula, encounter_detail, sneak_attack_ready
from tests.game.test_barbarian_paladin import _fight, _resolve


@pytest.fixture(autouse=True)
def _hero_goes_first(monkeypatch) -> None:
    """These look at a companion's first turn, so nobody acts before the hero."""
    from dndllm26.game import combat

    monkeypatch.setattr(combat, "hero_initiative", lambda *a, **k: 99)


def _c(name: str, side: str, lane: str = "front", conditions: tuple[str, ...] = ()) -> Combatant:
    return Combatant(
        encounter_id=1, name=name, side=side, initiative=1, max_hp=10, current_hp=10,
        armor_class=12, lane=lane, conditions_json=json.dumps(list(conditions)),
    )  # fmt: skip


def test_sneak_dice_ride_on_the_weapon() -> None:
    assert attack_damage_formula("sneak_attack", "1d6+3", 1) == "2d6+3"
    assert attack_damage_formula("sneak_attack", "1d8+4", 5) == "1d8+3d6+4"


def test_it_needs_advantage_or_an_ally_beside_the_foe() -> None:
    rogue, foe = _c("Mira", "party", lane="back"), _c("Guard", "enemy")
    assert not sneak_attack_ready(rogue, foe, [rogue, foe])
    assert sneak_attack_ready(_c("Mira", "party", conditions=("hidden",)), foe, [rogue, foe])
    assert sneak_attack_ready(_c("Mira", "party", conditions=("vexing",)), foe, [rogue, foe])
    assert sneak_attack_ready(rogue, _c("Guard", "enemy", conditions=("prone",)), [rogue, foe])
    ally = _c("Bram", "party", lane="front")
    assert sneak_attack_ready(rogue, foe, [rogue, foe, ally])
    ally.current_hp = 0
    assert not sneak_attack_ready(rogue, foe, [rogue, foe, ally])


def test_a_lone_rogue_only_sees_sneak_attack_when_it_has_an_edge(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Rogue", level=1)
        me.inventory_json = json.dumps(["shortsword"])
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        assert "sneak_attack" not in {a["id"] for a in detail["legal_actions"]}
        hero = session.get(Combatant, detail["protagonist_combatant_id"])
        hero.conditions_json = json.dumps(["vexing"])
        session.add(hero)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        sneak = next(a for a in detail["legal_actions"] if a["id"] == "sneak_attack")
        assert "1d6" in sneak["description"] and "+ 1d6 sneak" in sneak["description"]
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        events = _resolve(session, encounter, "sneak_attack", foe["id"], rolls=(18,), total=25)
    assert any("hits" in e for e in events)


def test_a_plain_attack_is_a_sneak_attack_when_it_can_be(engine) -> None:
    """The extra dice cost nothing, so a beginner who picks Weapon Attack gets them too."""
    from dndllm26.game.combat import prepare_combat_action

    with Session(engine) as session:
        for edge, wanted in (((), "weapon_attack"), (("vexing",), "sneak_attack")):
            encounter, me = _fight(session, "Rogue", level=5)
            me.inventory_json = json.dumps(["shortsword"])
            session.add(me)
            session.commit()
            detail = encounter_detail(session, encounter.campaign_id)
            hero = session.get(Combatant, detail["protagonist_combatant_id"])
            hero.conditions_json = json.dumps(list(edge))
            session.add(hero)
            session.commit()
            foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
            pending, _ = prepare_combat_action(
                session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
                idempotency_key=f"k-{wanted}", action_id="weapon_attack", target_id=foe["id"],
                destination_lane=None,
            )  # fmt: skip
            assert json.loads(pending.context_json)["action_id"] == wanted


def test_mixed_dice_roll_each_group() -> None:
    from dndllm26.game.dice import roll_formula

    class Fours:
        def randint(self, _low: int, _high: int) -> int:
            return 4

    result = roll_formula("1d8+3d6+4", random_source=Fours())
    assert result.rolls == [4, 4, 4, 4] and result.total == 20


def test_a_companion_rogue_sneak_attacks_when_the_hero_stands_beside_the_foe(
    engine, monkeypatch
) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Character
    from dndllm26.game import combat
    from tests.game.party import make_party

    class High:
        def randint(self, _low: int, high: int) -> int:
            return high

    real = combat.roll_formula
    monkeypatch.setattr(combat, "roll_formula", lambda f, *a, **k: real(f, random_source=High()))
    with Session(engine) as session:
        cid = make_party(session, companions=1)  # the hero is a Fighter in the front line
        for member in session.exec(select(Character).where(Character.campaign_id == cid)).all():
            member.max_hp = member.current_hp = 300
            if member.role != "protagonist":
                member.character_class = "Rogue"
            session.add(member)
        session.commit()
        encounter = combat.start_encounter(session, cid, ["orc"])
        foe = next(c for c in combat._combatants(session, encounter.id) if c.side == "enemy")
        foe.max_hp = foe.current_hp = 200
        session.add(foe)
        session.flush()
        events: list[str] = []
        combat._run_automatic_turns(session, encounter, events)
    assert any("Sneak Attack" in e for e in events)
