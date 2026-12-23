"""Every class plays a whole career: level 1 to 20 through real milestones, taking each
choice as it comes, with the sheet, the campaign view and the GM prompt checked at every
level. This is the hand-played class run turned into a test so it keeps working."""

from __future__ import annotations

import json
import re

import pytest
from sqlmodel import Session

from dndllm26.db.models import Campaign, Character
from dndllm26.game.campaigns import build_campaign_context, campaign_detail, create_campaign
from dndllm26.game.catalog import ABILITIES, CLASSES, spell_slots
from dndllm26.game.clock import advance_clock
from dndllm26.game.feats import FEATS, take_feat
from dndllm26.game.fighting_styles import STYLE_LEVEL, STYLES, choose_style
from dndllm26.game.hero_sheet import sheet_markdown
from dndllm26.game.progression import (
    LEVEL_THRESHOLDS,
    award_milestone,
    rest_party,
    spend_ability_increase,
)
from dndllm26.game.prompts import build_roll_decision_messages
from dndllm26.game.subclasses import SUBCLASSES, choose_subclass
from tests.game.party import protagonist, roster_hero

CLASS_NAMES = sorted(CLASSES)


class Calm:
    """Dice that always roll their highest, so no night's rest is broken by chance."""

    def randint(self, _low: int, high: int) -> int:
        return high


def _make_hero(session: Session, klass: str) -> tuple[int, int]:
    hero = roster_hero(session, "Ash", "Human", klass)
    ally = roster_hero(session, "Brin", "Dwarf", "Cleric")
    campaign = create_campaign(session, title="Long road", setting="A ruined road", tone="grim",
                               protagonist_id=hero.id or 0, companion_ids=[ally.id or 0],
                               lore_document_ids=[])  # fmt: skip
    character = protagonist(session, campaign.id or 0)
    assert character is not None
    return campaign.id or 0, character.id or 0


def _take_choices(session: Session, campaign_id: int, hero: Character, turn: int) -> None:
    resources = json.loads(hero.resources_json or "{}")
    klass = hero.character_class
    if hero.level >= 3 and not resources.get("subclass"):
        paths = list(SUBCLASSES[klass])
        choose_subclass(session, campaign_id, hero.id or 0, paths[turn % len(paths)])
    if hero.level >= STYLE_LEVEL.get(klass, 99) and not resources.get("fighting_style"):
        styles = list(STYLES)
        choose_style(session, campaign_id, hero.id or 0, styles[turn % len(styles)])
    session.refresh(hero)
    resources = json.loads(hero.resources_json or "{}")
    while int(resources.get("ability_increase_pending", 0)) >= 2:
        if (turn // 2) % 2:
            feat = sorted(FEATS)[turn % len(FEATS)]
            if feat in resources.get("feats", []):
                feat = next(key for key in sorted(FEATS) if key not in resources.get("feats", []))
            take_feat(session, campaign_id, hero.id or 0, feat)
        else:
            primary = str(resources.get("primary_ability"))
            if int(getattr(hero, primary)) > 18:
                primary = min(ABILITIES, key=lambda ability: int(getattr(hero, ability)))
            spend_ability_increase(session, campaign_id, hero.id or 0, [primary, primary])
        session.refresh(hero)
        resources = json.loads(hero.resources_json or "{}")
        turn += 1


@pytest.mark.parametrize("klass", CLASS_NAMES)
def test_every_class_plays_a_career_from_one_to_twenty(engine, klass: str) -> None:
    with Session(engine) as session:
        campaign_id, hero_id = _make_hero(session, klass)
        campaign = session.get(Campaign, campaign_id)
        assert campaign is not None
        last_hp = 0
        for level in range(2, 21):
            while campaign.milestone_points < LEVEL_THRESHOLDS[level]:
                award_milestone(session, campaign, f"Deed for level {level}.")
            session.commit()
            hero = session.get(Character, hero_id)
            assert hero is not None
            assert hero.level == level, (klass, level)
            assert hero.max_hp > last_hp, (klass, level, hero.max_hp)
            last_hp = hero.max_hp
            _take_choices(session, campaign_id, hero, level)
            advance_clock(session, campaign_id, "night")
            rest_party(session, campaign_id, "long", 0, dice=Calm())
            session.refresh(hero)
            resources = json.loads(hero.resources_json or "{}")
            assert resources["class_actions"] == CLASSES[klass]["actions"]
            if "spell_slots" in resources:
                assert resources["spell_slots"] == spell_slots(klass, level), (klass, level)
            assert hero.current_hp == hero.max_hp
            if level >= 3:
                assert resources.get("subclass") in SUBCLASSES[klass]
            assert int(resources.get("ability_increase_pending", 0)) == 0

            detail = campaign_detail(session, campaign_id, turn_limit=10)
            assert detail["campaign"] is not None
            context = build_campaign_context(session, campaign_id, turn_limit=10)
            system, user = build_roll_decision_messages(context, "I look around.")
            assert hero.name in system + user
            for text in (system, user):
                # "Known NPCs: None" is a deliberate empty list; a stray Python None is not.
                assert not re.search(r"(?<!: )\bNone\b(?! of)", text), (klass, level, text)
            sheet = sheet_markdown(session, hero)
            assert f"Level {level}" in sheet or f"level {level}" in sheet, (klass, level)
            assert not re.search(r"(?<!\n)\bNone\b", sheet), (klass, level, sheet)


def test_a_companion_with_no_saved_primary_ability_still_levels_and_rests(engine) -> None:
    # Older saves can hold characters whose data never recorded a primary ability.
    from sqlmodel import select

    with Session(engine) as session:
        campaign_id, _hero_id = _make_hero(session, "Fighter")
        ally = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        ally.resources_json = json.dumps({"class_actions": ["weapon_attack"]})
        session.add(ally)
        session.commit()
        rest_party(session, campaign_id, "long", 0, dice=Calm())
        session.refresh(ally)
        assert json.loads(ally.resources_json).get("primary_ability") == "wisdom"
        campaign = session.get(Campaign, campaign_id)
        assert campaign is not None
        wisdom = ally.wisdom
        while campaign.milestone_points < LEVEL_THRESHOLDS[4]:
            award_milestone(session, campaign, "A deed.")
        session.refresh(ally)
        assert ally.level == 4
        assert ally.wisdom == min(20, wisdom + 2)


@pytest.mark.parametrize(
    ("klass", "action", "level", "uses"),
    [
        ("Barbarian", "rage", 1, 2), ("Barbarian", "rage", 3, 3), ("Barbarian", "rage", 6, 4),
        ("Barbarian", "rage", 12, 5),
        ("Fighter", "second_wind", 1, 2), ("Fighter", "second_wind", 4, 3),
        ("Fighter", "second_wind", 10, 4), ("Fighter", "action_surge", 10, 1),
        ("Monk", "flurry_of_blows", 1, 2), ("Monk", "flurry_of_blows", 5, 5),
        ("Monk", "flurry_of_blows", 10, 10),
        ("Cleric", "turn_undead", 1, 1), ("Cleric", "turn_undead", 2, 2),
        ("Cleric", "turn_undead", 6, 3),
        ("Druid", "wild_shape", 2, 2), ("Druid", "wild_shape", 6, 3),
    ],
)  # fmt: skip
def test_class_features_get_more_uses_as_heroes_grow(klass, action, level, uses) -> None:
    from dndllm26.game.catalog import normalise_resources

    assert normalise_resources(klass, level, {})["class_uses"][action] == uses


def test_levelling_up_adds_the_new_uses_at_once(engine) -> None:
    with Session(engine) as session:
        campaign_id, hero_id = _make_hero(session, "Barbarian")
        campaign = session.get(Campaign, campaign_id)
        hero = session.get(Character, hero_id)
        resources = json.loads(hero.resources_json)
        resources.setdefault("class_uses", {})["rage"] = 1  # one rage spent
        hero.resources_json = json.dumps(resources)
        session.add(hero)
        session.commit()
        while campaign.milestone_points < LEVEL_THRESHOLDS[3]:
            award_milestone(session, campaign, "A deed.")
        session.commit()
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["rage"] == 2  # 1 left + 1 new


def test_a_bards_inspiration_follows_their_charisma(engine) -> None:
    from dndllm26.game.catalog import build_hero_sheet, uses_at

    assert uses_at("bardic_inspiration", 1, 16) == 3
    assert uses_at("bardic_inspiration", 1, 9) == 1
    sheet = build_hero_sheet("Half-Elf", "Bard")
    assert sheet["resources"]["class_uses"]["bardic_inspiration"] == (sheet["charisma"] - 10) // 2
    with Session(engine) as session:
        campaign_id, hero_id = _make_hero(session, "Bard")
        hero = session.get(Character, hero_id)
        hero.charisma = 18
        hero.resources_json = json.dumps({**json.loads(hero.resources_json),
                                          "class_uses": {"bardic_inspiration": 0}})  # fmt: skip
        session.add(hero)
        session.commit()
        advance_clock(session, campaign_id, "night")
        rest_party(session, campaign_id, "long", 0, dice=Calm())
        session.refresh(hero)
        assert json.loads(hero.resources_json)["class_uses"]["bardic_inspiration"] == 4
