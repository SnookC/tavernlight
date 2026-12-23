"""Casting a spell with a higher slot makes it stronger, as in the rules."""

from __future__ import annotations

from dndllm26.game.upcast import UPCAST, merge_dice, upcast_formula


def test_dice_merge_by_size_and_constants_add_up() -> None:
    assert merge_dice("3d4+3", "1d4+1") == "4d4+4"
    assert merge_dice("8d6", "2d6") == "10d6"
    assert merge_dice("1d8+3", "1d8") == "2d8+3"
    assert merge_dice("2d6", "1d8") == "2d6+1d8"


def test_each_extra_slot_level_adds_the_spells_bonus() -> None:
    assert upcast_formula("3d4+3", "magic_missile", 1) == "4d4+4"
    assert upcast_formula("8d6", "fireball", 2) == "10d6"
    assert upcast_formula("1d8+3", "cure_wounds", 3) == "4d8+3"
    assert upcast_formula("6d6", "scorching_ray", 1) == "8d6"
    assert upcast_formula("1d8+3", "cure_wounds", 0) == "1d8+3"
    assert upcast_formula("1d8+2", "weapon_attack", 2) == "1d8+2"
    assert {"magic_missile", "cure_wounds", "fireball", "healing_word"} <= set(UPCAST)


def test_a_wizard_out_of_first_level_slots_casts_a_stronger_magic_missile(engine) -> None:
    import json

    from sqlmodel import Session

    from dndllm26.game.catalog import normalise_resources
    from dndllm26.game.combat import encounter_detail, prepare_combat_action
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, me = _fight(session, "Wizard", level=3)
        resources = normalise_resources("Wizard", 3, json.loads(me.resources_json))
        resources["spell_slots"]["1"] = 0
        me.resources_json = json.dumps(resources)
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        missile = next(a for a in detail["legal_actions"] if a["id"] == "magic_missile")
        assert "stronger at level 2" in missile["resource"]
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="upcast-mm",
            action_id="magic_missile",
            target_id=foe["id"],
            destination_lane=None,
        )
    assert pending.formula == "4d4+4"


def test_patch_up_with_a_higher_slot_heals_more(engine) -> None:
    import json

    from sqlmodel import Session, select

    from dndllm26.db.models import Character
    from dndllm26.game.catalog import normalise_resources
    from dndllm26.game.field_healing import field_heal
    from tests.game.party import make_party

    class Fixed:
        def randint(self, _low: int, _high: int) -> int:
            return 4

    with Session(engine) as session:
        cid = make_party(session, companions=1)
        party = session.exec(select(Character).where(Character.campaign_id == cid)).all()
        hero = next(c for c in party if c.role == "protagonist")
        cleric = next(c for c in party if c.role != "protagonist")
        cleric.level = 3
        slots = normalise_resources("Cleric", 3, {})
        slots["spell_slots"]["1"] = 0
        cleric.resources_json = json.dumps(slots)
        hero.max_hp, hero.current_hp = 60, 1
        session.add_all([hero, cleric])
        session.commit()
        message = field_heal(session, cid, cleric.id, "cure_wounds", hero.id, dice=Fixed())
    assert "+8 HP" in message or "+11 HP" in message  # 2d8 at 4s (+ the cleric's bonus, if any)


def test_the_player_can_choose_to_cast_with_a_higher_slot(engine) -> None:
    import json

    import pytest
    from sqlmodel import Session

    from dndllm26.core.errors import ValidationError
    from dndllm26.game.combat import encounter_detail, prepare_combat_action
    from tests.game.test_barbarian_paladin import _fight

    with Session(engine) as session:
        encounter, me = _fight(session, "Wizard", level=5)
        detail = encounter_detail(session, encounter.campaign_id)
        missile = next(a for a in detail["legal_actions"] if a["id"] == "magic_missile")
        assert missile["slot_levels"] == [1, 2, 3]
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")

        def cast(key: str, level: int | None):
            return prepare_combat_action(
                session,
                campaign_id=encounter.campaign_id,
                encounter_id=encounter.id,
                idempotency_key=key,
                action_id="magic_missile",
                target_id=foe["id"],
                destination_lane=None,
                slot_level=level,
            )

        with pytest.raises(ValidationError):
            cast("too-high-slot", 4)
        pending, _ = cast("chosen-slot", 3)
        assert pending.formula == "5d4+5"
        session.refresh(me)
        slots = json.loads(me.resources_json)["spell_slots"]
        assert slots["3"] == 1 and slots["1"] == 4
