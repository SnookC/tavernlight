"""Great foes fight like bosses: Legendary Resistance, and strikes between turns when alone."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.bosses import (
    legendary_resistance,
    legendary_strikes,
    sleep_takes,
    spell_save_targets,
)
from dndllm26.game.catalog import COMBAT_ACTIONS as ACTIONS
from dndllm26.game.combat import stunning_strike


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(key: str, side: str = "enemy", hp: int = 60, conditions: tuple[str, ...] = ()) -> Combatant:
    return Combatant(
        encounter_id=1,
        name=key.replace("_", " ").title(),
        side=side,
        initiative=1,
        max_hp=hp,
        current_hp=hp,
        armor_class=14,
        lane="front",
        conditions_json=json.dumps(list(conditions)),
        resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
    )


def test_dragons_shrug_off_two_spells_other_great_foes_one_and_small_foes_none() -> None:
    dragon, troll, bandit = _c("young_blue_dragon"), _c("troll"), _c("bandit")
    events: list[str] = []
    assert legendary_resistance(dragon, events) and legendary_resistance(dragon, events)
    assert not legendary_resistance(dragon, events)
    assert legendary_resistance(troll, events) and not legendary_resistance(troll, events)
    assert not legendary_resistance(bandit, events)
    assert sum("Legendary Resistance" in e for e in events) == 3


def test_a_failed_save_against_a_spell_is_turned_into_a_success_by_a_great_foe() -> None:
    dragon, goblin = _c("young_dragon", hp=150), _c("goblin")
    events: list[str] = []
    # both roll a 2 (+1) against DC 15: the goblin is caught, the dragon refuses
    caught = spell_save_targets([dragon, goblin], 15, "Hypnotic Pattern", events, dice=Rolls(2, 2))
    assert caught == [goblin]
    assert any("Young Dragon" in e and "Legendary Resistance" in e for e in events)


def test_a_made_save_does_not_spend_legendary_resistance() -> None:
    dragon = _c("young_dragon", hp=150)
    events: list[str] = []
    assert spell_save_targets([dragon], 15, "Web", events, dice=Rolls(18)) == []
    assert any("shakes off Web" in e for e in events)
    assert legendary_resistance(dragon, []) and legendary_resistance(dragon, [])


def test_sleep_only_takes_foes_its_5d8_pool_can_cover() -> None:
    # 5d8 at 4s = 20
    assert sleep_takes(_c("goblin", hp=7), dice=Rolls(4, 4, 4, 4, 4)) is True
    assert sleep_takes(_c("troll", hp=84), dice=Rolls(4, 4, 4, 4, 4)) is False


def test_web_now_allows_a_save() -> None:
    assert ACTIONS["web"].get("save") is True


def test_a_lone_great_foe_strikes_between_turns_by_party_size() -> None:
    hero, a, b = _c("Hero", side="party"), _c("A", side="party"), _c("B", side="party")
    dragon = _c("young_dragon", hp=150)
    assert legendary_strikes([dragon], [hero]) == 0
    assert legendary_strikes([dragon], [hero, a]) == 1
    assert legendary_strikes([dragon], [hero, a, b]) == 2
    assert legendary_strikes([dragon, _c("kobold")], [hero, a, b]) == 0
    assert legendary_strikes([_c("orc")], [hero, a, b]) == 0
    downed = _c("Down", side="party", hp=10)
    downed.current_hp = 0
    assert legendary_strikes([dragon], [hero, downed]) == 0
    asleep = _c("young_dragon", hp=150, conditions=("sleeping",))
    assert legendary_strikes([asleep], [hero, a, b]) == 0


def test_a_great_foe_resists_a_monks_stun() -> None:
    dragon = _c("young_white_dragon", hp=133)
    events: list[str] = []
    assert stunning_strike(5, 16, dragon, events, dice=Rolls(1)) is False
    assert "stunned" not in json.loads(dragon.conditions_json)
    assert any("Legendary Resistance" in e for e in events)


def test_a_lone_dragon_strikes_between_turns_in_a_real_round(engine, monkeypatch) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character

    from dndllm26.game import combat
    from tests.game.party import make_party

    session = Session(engine)

    monkeypatch.setattr(combat, "dragon_breath", lambda *a, **k: False)
    campaign_id = make_party(session, companions=2)
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)
    ).all():
        character.level = 15  # high enough for the fight budget to allow a dragon
        character.max_hp = character.current_hp = 300
        session.add(character)
    session.flush()
    encounter = combat.start_encounter(session, campaign_id, ["young_dragon"])
    assert [c.name for c in combat._combatants(session, encounter.id) if c.side == "enemy"] == [
        "Young Dragon"
    ]
    events: list[str] = []
    combat._run_automatic_turns(session, encounter, events)
    assert sum("legendary action" in e for e in events) == 2


def test_a_lone_dragon_facing_a_lone_hero_gets_no_extra_strikes(engine, monkeypatch) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character

    from dndllm26.game import combat
    from tests.game.party import make_party

    session = Session(engine)

    monkeypatch.setattr(combat, "dragon_breath", lambda *a, **k: False)
    campaign_id = make_party(session, companions=0)
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)
    ).all():
        character.level = 15  # high enough for the fight budget to allow a dragon
        character.max_hp = character.current_hp = 300
        session.add(character)
    session.flush()
    encounter = combat.start_encounter(session, campaign_id, ["young_dragon"])
    assert [c.name for c in combat._combatants(session, encounter.id) if c.side == "enemy"] == [
        "Young Dragon"
    ]
    events: list[str] = []
    combat._run_automatic_turns(session, encounter, events)
    assert not any("legendary action" in e for e in events)


def test_tough_monsters_save_better_than_mindless_ones() -> None:
    from dndllm26.game.bosses import foe_save_bonus

    assert foe_save_bonus(_c("young_red_dragon")) == 1  # unknown key: the old default
    assert foe_save_bonus(_c("young_blue_dragon")) == 5
    assert foe_save_bonus(_c("mage")) == 3
    assert foe_save_bonus(_c("gelatinous_cube")) == -2
    assert foe_save_bonus(_c("goblin")) == 1
    # a dragon making a 10 saves against DC 15 (10 + 5), a goblin doesn't
    events: list[str] = []
    caught = spell_save_targets(
        [_c("young_blue_dragon"), _c("goblin")], 15, "Web", events, dice=Rolls(10, 10)
    )
    assert [c.name for c in caught] == ["Goblin"]


def test_a_foe_that_misses_says_so(engine, monkeypatch) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character, Combatant

    from dndllm26.game import combat
    from dndllm26.game.dice import RollResult
    from tests.game.party import make_party

    session = Session(engine)
    campaign_id = make_party(session, companions=0)
    encounter = combat.start_encounter(session, campaign_id, ["bandit"])
    for item in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)):
        if item.side == "party":
            item.armor_class = 40  # nothing short of a natural 20 lands
        else:
            item.initiative = 99
        session.add(item)
    session.flush()
    monkeypatch.setattr(combat, "roll_formula",
                        lambda formula, **k: RollResult(formula, [5], 0, 5 + 3)
                        if formula.startswith("1d20") else RollResult(formula, [1], 0, 1))  # fmt: skip
    events: list[str] = []
    encounter.turn_index = 0
    combat._run_automatic_turns(session, encounter, events)
    hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
    assert any(e.startswith("Bandit misses") for e in events), events
    assert hero is not None
