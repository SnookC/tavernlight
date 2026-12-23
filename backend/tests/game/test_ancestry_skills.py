"""More of what an ancestry brings: elves are trained in Perception (Keen Senses), half-orcs in
Intimidation (Menacing), and dwarves gain an extra hit point every level (Dwarven Toughness)."""

from __future__ import annotations

from dndllm26.game.ancestry import ancestry_traits
from dndllm26.game.catalog import build_hero_sheet


def test_elves_and_half_orcs_get_their_skill() -> None:
    assert "Perception" in build_hero_sheet("Elf", "Wizard")["skills"]
    assert "Intimidation" in build_hero_sheet("Half-Orc", "Wizard")["skills"]
    assert "Perception" not in build_hero_sheet("Human", "Wizard")["skills"]


def test_no_skill_is_listed_twice() -> None:
    skills = build_hero_sheet("Elf", "Fighter")["skills"]  # fighters already have Perception
    assert skills.count("Perception") == 1


def test_dwarves_start_with_one_more_hit_point() -> None:
    dwarf = build_hero_sheet(
        "Dwarf",
        "Wizard",
        {"constitution": 12}
        | {a: 10 for a in ("strength", "dexterity", "intelligence", "wisdom", "charisma")},
        apply_ancestry_bonuses=False,
    )
    human = build_hero_sheet(
        "Human",
        "Wizard",
        {"constitution": 12}
        | {a: 10 for a in ("strength", "dexterity", "intelligence", "wisdom", "charisma")},
        apply_ancestry_bonuses=False,
    )
    assert dwarf["max_hp"] == human["max_hp"] + 1


def test_the_traits_are_named_on_the_sheet() -> None:
    assert any("Keen Senses" in t for t in ancestry_traits("Elf"))
    assert any("Menacing" in t for t in ancestry_traits("Half-Orc"))
    assert any("Dwarven Toughness" in t for t in ancestry_traits("Dwarf"))


def test_dwarves_gain_the_extra_hit_point_on_level_up(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Campaign, Character
    from dndllm26.game.progression import LEVEL_THRESHOLDS, apply_levels
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)  # Ally0 is a dwarf cleric
        dwarf = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        before = dwarf.max_hp
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = LEVEL_THRESHOLDS[2]
        apply_levels(session, campaign)
        session.refresh(dwarf)
        from dndllm26.game.catalog import ability_modifier

        assert dwarf.max_hp - before == 8 // 2 + 1 + ability_modifier(dwarf.constitution) + 1
