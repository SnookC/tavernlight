"""Spell scrolls: found as loot, read in a fight by a spellcaster to cast once without a slot."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Character, DiceRoll
from dndllm26.game.catalog import normalise_resources
from dndllm26.game.combat import apply_combat_roll, encounter_detail, prepare_combat_action
from dndllm26.game.loot import roll_loot
from dndllm26.game.magic_items import describe_item
from dndllm26.game.scrolls import (
    SCROLLS,
    can_read,
    scroll_action,
    scroll_name,
    scrolls_in_pack,
)
from tests.game.test_barbarian_paladin import _fight


class Fixed:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, low: int, high: int) -> int:
        return max(low, min(high, self.value))


def _character(klass: str, level: int, pack: list[str]) -> Character:
    return Character(
        campaign_id=1,
        name="Reader",
        ancestry="Human",
        character_class=klass,
        level=level,
        inventory_json=json.dumps(pack),
    )


def test_scroll_names_and_action_ids_round_trip() -> None:
    assert scroll_name("fireball") == "scroll of fireball"
    assert scroll_action("scroll_fireball") == "fireball"
    assert scroll_action("fireball") is None
    assert scroll_action("scroll_nonsense") is None
    assert {"magic_missile", "cure_wounds", "fireball"} <= set(SCROLLS)


def test_the_gm_may_spell_a_scroll_a_few_ways() -> None:
    from dndllm26.game.scrolls import spell_of_item

    for name in ("Scroll of Fireball", "spell scroll of fireball", "Spell Scroll (Fireball)"):
        assert spell_of_item(name) == "fireball"
    assert spell_of_item("scroll of wish") is None
    assert spell_of_item("old scroll") is None


def test_only_casters_who_can_cast_that_level_can_read_a_scroll() -> None:
    assert can_read(_character("Wizard", 5, []), "fireball")
    assert not can_read(_character("Wizard", 4, []), "fireball")  # no 3rd-level slots yet
    assert can_read(_character("Cleric", 1, []), "magic_missile")  # any spell, if the level fits
    assert not can_read(_character("Fighter", 10, []), "magic_missile")
    assert can_read(_character("Ranger", 1, []), "magic_missile")  # 2024: rangers cast from level 1


def test_the_pack_lists_readable_scrolls_with_counts() -> None:
    reader = _character("Wizard", 5, ["Scroll of Fireball", "scroll of magic missile (2)", "rope"])
    assert scrolls_in_pack(reader) == {
        "fireball": ("scroll of fireball", 1),
        "magic_missile": ("scroll of magic missile", 2),
    }


def test_a_scroll_says_what_it_does() -> None:
    note = describe_item("scroll of fireball")
    assert "Fireball" in note and "level 3" in note


def test_casters_drop_scrolls_sometimes() -> None:
    found = roll_loot(["mage"], dice=Fixed(6))
    assert any(item.startswith("scroll of ") for item in found)
    assert not any(item.startswith("scroll of ") for item in roll_loot(["wolf"], dice=Fixed(6)))


def test_reading_a_scroll_in_a_fight_casts_without_a_slot_and_uses_it_up(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Wizard", level=5)
        me.inventory_json = json.dumps(["scroll of magic missile"])
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        legal = {item["id"]: item for item in detail["legal_actions"]}
        assert "scroll_magic_missile" in legal
        assert legal["scroll_magic_missile"]["label"] == "Read Scroll of Magic Missile"
        assert legal["scroll_magic_missile"]["resource"] == "1 in your pack"
        slots_before = normalise_resources("Wizard", 5, json.loads(me.resources_json))[
            "spell_slots"
        ]
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="scroll",
            action_id="scroll_magic_missile",
            target_id=foe["id"],
            destination_lane=None,
        )
        session.refresh(me)
        assert json.loads(me.inventory_json) == []
        assert json.loads(me.resources_json)["spell_slots"] == slots_before
        roll = DiceRoll(
            campaign_id=encounter.campaign_id,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[3, 3, 3]",
            modifier=3,
            total=12,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
    assert any("Scroll of Magic Missile" in e and "crumbles" in e for e in events)


def test_a_fighter_never_sees_scroll_actions(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter", level=5)
        me.inventory_json = json.dumps(["scroll of magic missile"])
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
    assert not any(str(item["id"]).startswith("scroll_") for item in detail["legal_actions"])


def test_a_healing_scroll_can_patch_someone_up_after_a_fight(engine) -> None:
    from sqlmodel import select

    from dndllm26.game.field_healing import field_heal, heal_options
    from tests.game.party import make_party

    with Session(engine) as session:
        cid = make_party(session, companions=1)
        party = session.exec(select(Character).where(Character.campaign_id == cid)).all()
        hero = next(c for c in party if c.role == "protagonist")  # a Fighter
        cleric = next(c for c in party if c.role != "protagonist")
        hero.inventory_json = json.dumps(["scroll of cure wounds"])
        cleric.inventory_json = json.dumps(["scroll of cure wounds"])
        cleric.resources_json = json.dumps({})
        hero.current_hp = 1
        session.add_all([hero, cleric])
        session.commit()
        options = heal_options(session, cid)
        readers = {o["healer"] for o in options if o["method"] == "scroll_cure_wounds"}
        assert readers == {cleric.name}  # the fighter can't read it
        message = field_heal(session, cid, cleric.id, "scroll_cure_wounds", hero.id, dice=Fixed(4))
        session.refresh(cleric)
        assert "Scroll of Cure Wounds" in message
        assert json.loads(cleric.inventory_json) == []
