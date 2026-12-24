"""Seven more monsters: gnolls, ghouls, harpies, gargoyles, minotaurs, veterans and mimics."""

from __future__ import annotations

import json

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import (
    ARCHERS,
    UNDEAD,
    _enemy_template,
    enemy_target,
    ghoul_paralysis,
    mimic_adhesive,
    minotaur_charge,
    stone_skin,
)
from dndllm26.game.loot import LOOT, PEOPLE

NEW = ("gnoll", "ghoul", "harpy", "gargoyle", "minotaur", "veteran", "mimic")


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(key: str, side: str = "enemy", hp: int = 20, **extra) -> Combatant:
    return Combatant(
        encounter_id=1,
        name=key.replace("_", " ").title(),
        side=side,
        initiative=1,
        max_hp=hp,
        current_hp=hp,
        armor_class=12,
        resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
        **extra,
    )


def test_every_new_foe_has_stats_a_guide_and_loot_rules() -> None:
    for key in NEW:
        assert key in ENEMIES and key in ENEMY_GUIDE and key in LOOT


def test_names_find_the_right_monster() -> None:
    assert _enemy_template("Ghoul") == "ghoul"
    assert _enemy_template("two ghasts") == "ghast"
    assert _enemy_template("Gnoll Pack Lord") == "gnoll"
    assert _enemy_template("the Minotaur") == "minotaur"
    assert _enemy_template("Stone Gargoyle") == "gargoyle"
    assert _enemy_template("a mimic chest") == "mimic"
    assert _enemy_template("Harpy") == "harpy"
    assert _enemy_template("veteran mercenary") == "veteran"
    assert _enemy_template("lizardfolk gladiator") == "lizardfolk"
    assert _enemy_template("a strange automaton") == "bandit"  # still unknown


def test_ghoul_claws_can_paralyse_but_not_elves() -> None:
    hero = _c("hero", side="party")
    events: list[str] = []
    assert ghoul_paralysis(_c("ghoul"), hero, "Human", 0, events, dice=Rolls(5)) is True
    assert "paralyzed" in json.loads(hero.conditions_json)
    assert any("paralyz" in e for e in events)
    other = _c("other", side="party")
    assert ghoul_paralysis(_c("ghoul"), other, "Human", 0, [], dice=Rolls(15)) is False
    elf = _c("elf", side="party")
    assert ghoul_paralysis(_c("ghoul"), elf, "Elf", 0, [], dice=Rolls(1)) is False
    assert (
        ghoul_paralysis(_c("bandit"), _c("x", side="party"), "Human", 0, [], dice=Rolls(1)) is False
    )


def test_gargoyles_shrug_off_ordinary_weapons() -> None:
    gargoyle = _c("gargoyle")
    assert stone_skin(gargoyle, 10, magical=False) == 5
    assert stone_skin(gargoyle, 10, magical=True) == 10
    assert stone_skin(_c("bandit"), 10, magical=False) == 10


def test_a_minotaur_charges_once() -> None:
    bull = _c("minotaur")
    events: list[str] = []
    assert minotaur_charge(bull, events, dice=Rolls(4, 4)) == 8
    assert minotaur_charge(bull, events, dice=Rolls(4, 4)) == 0
    assert any("charges" in e for e in events)
    assert minotaur_charge(_c("orc"), [], dice=Rolls(4, 4)) == 0


def test_a_mimic_sticks_to_whoever_it_hits() -> None:
    hero = _c("hero", side="party")
    events: list[str] = []
    mimic_adhesive(_c("mimic"), hero, events)
    assert "restrained" in json.loads(hero.conditions_json)
    mimic_adhesive(_c("orc"), _c("x", side="party"), [])


def test_harpies_swoop_past_the_front_line_and_ghouls_are_undead() -> None:
    assert "harpy" in ARCHERS
    assert "ghoul" in UNDEAD
    front = _c("front", side="party", hp=30)
    front.lane = "front"
    back = _c("back", side="party", hp=5)
    back.lane = "back"
    assert enemy_target(_c("harpy"), [front, back]) is back
    assert "veteran" in PEOPLE


class Fours:
    def randint(self, _low: int, high: int) -> int:
        return min(4, high)


def _fixed_dice(monkeypatch) -> None:
    from dndllm26.game import combat

    real = combat.roll_formula
    monkeypatch.setattr(
        combat, "roll_formula", lambda formula, *a, **k: real(formula, random_source=Fours())
    )


def test_a_plain_sword_does_half_to_a_gargoyle_but_a_magic_one_does_not(
    engine, monkeypatch
) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character
    from dndllm26.game.combat import start_encounter
    from tests.game.test_barbarian_paladin import _fight

    _fixed_dice(monkeypatch)
    with Session(engine) as session:
        first, me = _fight(session, "Fighter", level=5)  # strong enough to meet a gargoyle
        first.status = "victory"
        session.add(first)
        session.commit()
        # One blow of 1d8+3 (all 4s) = 7, halved to 3; magic: 8 in full. The Extra Attack's own
        # roll (a 4) misses the gargoyle.
        for pack, expected_hp in ((["longsword"], 52 - 3), (["+1 longsword"], 52 - 8)):
            hero = session.get(Character, me.id)
            hero.inventory_json = json.dumps(pack)
            session.add(hero)
            session.commit()
            encounter = start_encounter(session, first.campaign_id, ["gargoyle"])
            gargoyle = next(
                c
                for c in session.exec(
                    select(Combatant).where(Combatant.encounter_id == encounter.id)
                ).all()
                if c.side == "enemy"
            )
            _attack(session, encounter, gargoyle.id, key=f"g-{pack[0]}")
            session.refresh(gargoyle)
            assert gargoyle.current_hp == expected_hp
            encounter.status = "victory"
            session.add(encounter)
            session.commit()


def _attack(session, encounter, target_id: int, key: str) -> None:
    from dndllm26.db.models import DiceRoll
    from dndllm26.game.combat import apply_combat_roll, prepare_combat_action

    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id="weapon_attack",
        target_id=target_id,
        destination_lane=None,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id,
        pending_roll_id=pending.id,
        formula=pending.formula,
        rolls_json="[15]",
        modifier=0,
        total=25,
        dc=pending.dc,
        outcome="success",
        reason=pending.reason,
    )
    session.add(roll)
    session.flush()
    apply_combat_roll(session, pending.id, roll)
    pending.status = "resolved"
    session.add(pending)
    session.commit()


def test_every_monster_has_a_fate_for_the_fallen() -> None:
    from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL, fate_for

    assert set(FATE_BY_ENEMY) == set(ENEMIES) == set(PLURAL)
    assert fate_for(["gargoyle"]) == "killed"
    assert fate_for(["veteran"]) == "captured"


def test_fight_names_use_proper_plurals(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.combat import start_encounter
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        from tests.game.party import protagonist

        hero = protagonist(session, campaign_id)
        hero.level = 5  # strong enough to meet two wolves
        hero.max_hp = hero.current_hp = 500  # and to live through them
        session.add(hero)
        session.commit()
        first = start_encounter(session, campaign_id, ["wolf", "wolf"])
        assert first.name == "Battle with Wolves"
        first.status = "victory"
        session.add(first)
        session.commit()
        assert start_encounter(session, campaign_id, ["orc"]).name == "Battle with an Orc"
