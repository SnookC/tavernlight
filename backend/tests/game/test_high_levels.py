"""Levels 11 to 20: milestones keep paying off, spell slots follow the Player's Handbook tables,
and ability increases come at 12, 16 and 19 (a fighter's at 14 too)."""

from __future__ import annotations

from dndllm26.game.catalog import spell_slots
from dndllm26.game.progression import LEVEL_THRESHOLDS, ability_increase_levels


def test_milestones_lead_all_the_way_to_twenty() -> None:
    assert sorted(LEVEL_THRESHOLDS) == list(range(1, 21))
    steps = [LEVEL_THRESHOLDS[level] for level in range(1, 21)]
    assert steps == sorted(set(steps)), steps


def _row(klass: str, level: int) -> tuple[int, ...]:
    slots = spell_slots(klass, level)
    return tuple(slots.get(str(n), 0) for n in range(1, 10) if slots.get(str(n), 0))


def test_full_casters_reach_ninth_level_slots() -> None:
    assert _row("Wizard", 11) == (4, 3, 3, 3, 2, 1)
    assert _row("Cleric", 17) == (4, 3, 3, 3, 2, 1, 1, 1, 1)
    assert _row("Sorcerer", 20) == (4, 3, 3, 3, 3, 2, 2, 1, 1)


def test_half_casters_reach_fifth_level_slots() -> None:
    assert _row("Paladin", 13) == (4, 3, 3, 1)
    assert _row("Ranger", 20) == (4, 3, 3, 3, 2)


def test_warlocks_gain_a_third_and_fourth_pact_slot() -> None:
    assert spell_slots("Warlock", 11) == {"5": 3}
    assert spell_slots("Warlock", 17) == {"5": 4}


def test_ability_increases_at_twelve_sixteen_and_nineteen() -> None:
    assert {12, 16, 19} <= ability_increase_levels("Wizard")
    assert {6, 14} <= ability_increase_levels("Fighter")


def test_cantrips_grow_again_at_eleven_and_seventeen() -> None:
    from dndllm26.game.combat import attack_damage_formula

    assert attack_damage_formula("fire_bolt", "1d10", 5) == "2d10"
    assert attack_damage_formula("fire_bolt", "1d10", 11) == "3d10"
    assert attack_damage_formula("fire_bolt", "1d10", 17) == "4d10"


def test_fighters_swing_three_and_four_times() -> None:
    from dndllm26.game.combat import extra_swings

    assert extra_swings("Fighter", 4) == 0
    assert extra_swings("Fighter", 5) == 1
    assert extra_swings("Fighter", 11) == 2
    assert extra_swings("Fighter", 20) == 3
    assert extra_swings("Paladin", 20) == 1
    assert extra_swings("Wizard", 20) == 0


def test_monks_rage_and_brutal_criticals_keep_growing() -> None:
    from dndllm26.game.combat import brutal_critical_dice, rage_damage
    from dndllm26.game.weapons import martial_arts_die

    assert martial_arts_die(17) == "1d12"
    assert rage_damage(16) == 4
    assert brutal_critical_dice("Barbarian", 13, "1d12+4") == "2d12"
    assert brutal_critical_dice("Barbarian", 17, "1d12+4") == "3d12"


def test_level_ups_past_ten_say_what_they_bring() -> None:
    from dndllm26.game.progression import new_at_level

    assert "Extra Attack (three swings)" in new_at_level("Fighter", 10, 11)
    assert "Extra Attack (four swings)" in new_at_level("Fighter", 19, 20)
    assert "6th-level spell slots" in new_at_level("Wizard", 10, 11)
    assert "9th-level spell slots" in new_at_level("Wizard", 16, 17)
    assert "stronger cantrips" in new_at_level("Sorcerer", 10, 11)
    assert "Martial Arts d12" in new_at_level("Monk", 16, 17)
    assert "Rage damage +4" in new_at_level("Barbarian", 15, 16)
    assert new_at_level("Rogue", 11, 12) == ""


def test_level_twenty_capstones_raise_abilities_past_twenty(engine) -> None:
    """Primal Champion (barbarian: Strength and Constitution +4, up to 24) and Body and Mind
    (monk: Dexterity and Wisdom +4, up to 25)."""
    from sqlmodel import Session, select

    from dndllm26.db.models import Campaign, Character
    from dndllm26.game.progression import apply_levels, new_at_level
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        hero, ally = sorted(
            session.exec(select(Character).where(Character.campaign_id == campaign_id)).all(),
            key=lambda c: c.role != "protagonist",
        )
        hero.character_class, hero.strength, hero.constitution = "Barbarian", 20, 18
        ally.character_class, ally.dexterity, ally.wisdom = "Monk", 20, 20
        session.add_all([hero, ally])
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = LEVEL_THRESHOLDS[20]
        apply_levels(session, campaign)
        session.refresh(hero)
        session.refresh(ally)
        assert (hero.strength, hero.constitution) == (24, 22)
        assert (ally.dexterity, ally.wisdom) >= (24, 24)
        assert "Primal Champion" in new_at_level("Barbarian", 19, 20)
        assert "Body and Mind" in new_at_level("Monk", 19, 20)
