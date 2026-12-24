"""Concentration: a caster holds one lasting spell at a time, and a hard hit can break it."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.spells import SPELLS
from dndllm26.game.combat import (
    begin_concentration,
    concentration_check,
)


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(cid: int, name: str, side: str = "party", hp: int = 20) -> Combatant:
    return Combatant(
        id=cid,
        encounter_id=1,
        name=name,
        side=side,
        initiative=1,
        max_hp=hp,
        current_hp=hp,
        armor_class=12,
    )


def test_lasting_spells_need_concentration() -> None:
    held = {key for key, spell in SPELLS.items() if spell.focus}
    assert {"bless", "hex", "hunters_mark", "web", "faerie_fire", "confusion", "sleep"} <= held
    assert not {"shield", "mage_armor", "divine_favor", "blindness"} & held  # 2024 rules


def test_a_new_lasting_spell_ends_the_old_one() -> None:
    cleric, friend, orc = _c(1, "Ana"), _c(2, "Bo"), _c(3, "Orc", "enemy")
    everyone = [cleric, friend, orc]
    events: list[str] = []
    for who in (cleric, friend):
        who.conditions_json = json.dumps(["blessed"])
    begin_concentration(cleric, "Bless", "blessed", [cleric, friend], everyone, events)
    orc.conditions_json = json.dumps(["restrained"])
    begin_concentration(cleric, "Web", "restrained", [orc], everyone, events)
    assert "blessed" not in json.loads(friend.conditions_json)
    assert "blessed" not in json.loads(cleric.conditions_json)
    assert "restrained" in json.loads(orc.conditions_json)
    assert any("Bless ends" in e for e in events)


def test_a_hard_hit_can_break_concentration() -> None:
    cleric, orc = _c(1, "Ana"), _c(3, "Orc", "enemy")
    everyone = [cleric, orc]
    orc.conditions_json = json.dumps(["restrained"])
    events: list[str] = []
    begin_concentration(cleric, "Web", "restrained", [orc], everyone, events)
    # 24 damage → DC 12. Con +1: a 15 holds, a 4 fails.
    assert concentration_check(cleric, 24, 1, everyone, events, dice=Rolls(15)) is True
    assert "restrained" in json.loads(orc.conditions_json)
    assert concentration_check(cleric, 24, 1, everyone, events, dice=Rolls(4)) is False
    assert "restrained" not in json.loads(orc.conditions_json)
    assert any("loses concentration" in e for e in events)
    # nothing left to lose
    assert concentration_check(cleric, 24, 1, everyone, events, dice=Rolls(1)) is True


def test_dropping_to_zero_always_ends_concentration() -> None:
    cleric, orc = _c(1, "Ana"), _c(3, "Orc", "enemy")
    orc.conditions_json = json.dumps(["marked"])
    events: list[str] = []
    begin_concentration(cleric, "Hex", "marked", [orc], [cleric, orc], events)
    cleric.current_hp = 0
    assert concentration_check(cleric, 3, 5, [cleric, orc], events, dice=Rolls(20)) is False
    assert "marked" not in json.loads(orc.conditions_json)


def test_casting_bless_in_a_fight_holds_concentration(engine) -> None:
    from sqlmodel import Session, select

    from tests.game.test_barbarian_paladin import _fight, _resolve

    with Session(engine) as session:
        encounter, _me = _fight(session, "Cleric")
        events = _resolve(session, encounter, "bless", None)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        held = json.loads(me.resources_json).get("concentrating")
        assert (held and held["label"] == "Bless") or any(
            "loses concentration" in e for e in events
        )


def test_concentration_ends_with_the_fight(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character, Encounter
    from dndllm26.game.combat import _clear_encounter_conditions
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, me = _fight(session, "Cleric")
        mine = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        mine.resources_json = json.dumps(
            {"concentrating": {"label": "Bless", "condition": "blessed", "targets": []}}
        )
        me.resources_json = mine.resources_json
        session.add(mine)
        session.add(me)
        _clear_encounter_conditions(session, session.get(Encounter, encounter.id))
        assert "concentrating" not in json.loads(session.get(Character, me.id).resources_json)


def test_the_save_never_needs_more_than_30() -> None:
    """2024 rules: DC 10 or half the damage, up to 30. A 70-damage blow needs 30, not 35."""
    caster, ally = _c(1, "Wren"), _c(2, "Ash")
    events: list[str] = []
    begin_concentration(caster, "Bless", "blessed", [ally], [caster, ally], events)
    caster.current_hp = 200
    caster.max_hp = 200
    assert concentration_check(caster, 70, 10, [caster, ally], events, dice=Rolls(20))
