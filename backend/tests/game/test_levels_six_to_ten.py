"""Long campaigns keep growing: levels 6 to 10 by the Player's Handbook tables."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Character
from dndllm26.game.catalog import spell_slots
from dndllm26.game.progression import LEVEL_THRESHOLDS, apply_levels
from tests.game.party import make_party


def test_levels_run_to_ten_with_two_milestones_each_after_five() -> None:
    assert {level: LEVEL_THRESHOLDS[level] for level in range(1, 11)} == {
        1: 0, 2: 1, 3: 2, 4: 4, 5: 6, 6: 8, 7: 10, 8: 12, 9: 14, 10: 16
    }  # fmt: skip


@pytest.mark.parametrize(
    ("level", "slots"),
    [
        (6, {"1": 4, "2": 3, "3": 3}),
        (7, {"1": 4, "2": 3, "3": 3, "4": 1}),
        (9, {"1": 4, "2": 3, "3": 3, "4": 3, "5": 1}),
        (10, {"1": 4, "2": 3, "3": 3, "4": 3, "5": 2}),
    ],
)
def test_full_casters_follow_the_slot_table(level: int, slots: dict[str, int]) -> None:
    assert spell_slots("Wizard", level) == slots


def test_rangers_follow_the_half_caster_table() -> None:
    assert spell_slots("Ranger", 7) == {"1": 4, "2": 3}
    assert spell_slots("Ranger", 10) == {"1": 4, "2": 3, "3": 2}


def test_a_party_can_reach_level_ten_and_choose_again_at_eight(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        campaign = session.get(Campaign, campaign_id)
        campaign.milestone_points = 16
        apply_levels(session, campaign)
        session.commit()
        party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
        hero = next(c for c in party if c.role == "protagonist")
        assert all(member.level == 10 for member in party)
        assert json.loads(hero.resources_json)["ability_increase_pending"] == 6  # Fighter: 4, 6, 8
        assert hero.max_hp > 60


def test_new_spell_slots_arrive_with_the_level(engine) -> None:
    from dndllm26.db.models import Hero
    from dndllm26.game.campaigns import create_campaign
    from dndllm26.game.catalog import ABILITIES, build_hero_sheet

    with Session(engine) as session:
        sheet = build_hero_sheet("Human", "Wizard")
        hero = Hero(
            name="Iris",
            ancestry="Human",
            character_class="Wizard",
            backstory="Curious.",
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
        )
        session.add(hero)
        session.flush()
        campaign = create_campaign(
            session,
            title="Slots",
            setting="A tower",
            tone="heroic",
            protagonist_id=hero.id or 0,
            companion_ids=[],
            lore_document_ids=[],
        )
        iris = session.exec(select(Character).where(Character.campaign_id == campaign.id)).one()
        iris.resources_json = json.dumps({"spell_slots": {"1": 0}})  # spent her two 1st-level slots
        session.add(iris)
        campaign.milestone_points = 2  # level 3: four 1st-level slots and two 2nd-level slots
        apply_levels(session, campaign)
        session.commit()
        session.refresh(iris)
        assert json.loads(iris.resources_json)["spell_slots"] == {"1": 2, "2": 2}


def test_half_casters_cast_from_level_one_as_in_2024() -> None:
    assert spell_slots("Paladin", 1) == {"1": 2}
    assert spell_slots("Ranger", 1) == {"1": 2}
    assert spell_slots("Ranger", 2) == {"1": 2}
