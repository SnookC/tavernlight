"""Sneak Attack as in the rules: your weapon plus the sneak dice, only with advantage or an ally
beside the foe."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Combatant
from dndllm26.game.combat import attack_damage_formula, encounter_detail, sneak_attack_ready
from tests.game.test_barbarian_paladin import _fight, _resolve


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


def test_mixed_dice_roll_each_group() -> None:
    from dndllm26.game.dice import roll_formula

    class Fours:
        def randint(self, _low: int, _high: int) -> int:
            return 4

    result = roll_formula("1d8+3d6+4", random_source=Fours())
    assert result.rolls == [4, 4, 4, 4] and result.total == 20
