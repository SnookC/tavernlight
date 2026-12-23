from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.hero_sheet import sheet_markdown
from tests.game.party import make_party


def test_a_hero_sheet_lists_what_a_player_writes_on_paper(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        cleric = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        cleric.inventory_json = json.dumps(["mace", "healing potion (2)", "12 gp"])
        cleric.conditions_json = json.dumps(["poisoned"])
        session.add(cleric)
        session.commit()
        text = sheet_markdown(session, cleric)
    assert text.startswith(f"# {cleric.name}\n")
    assert f"Dwarf Cleric, level {cleric.level}" in text
    assert f"| Wisdom | {cleric.wisdom} |" in text
    assert "## Spells" in text and "Cure Wounds" in text
    assert "- healing potion (2)" in text and "- 12 gp" in text
    assert "Conditions: poisoned" in text
    assert "Passive Perception" in text
    assert "- Weapon: mace (1d6" in text  # clerics swing with the better of Str and Dex


def test_the_gm_knows_each_heros_class_features_and_uses_left(engine) -> None:
    from dndllm26.game.spellcasting import feature_summary

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
        hero.character_class, hero.level = "Barbarian", 2
        hero.resources_json = json.dumps({"class_uses": {"rage": 1}})
        text = feature_summary(hero)
    assert "Rage (1 left)" in text


def test_the_sheet_counts_magic_armour_in_the_ac(engine) -> None:
    from dndllm26.game.hero_sheet import sheet_markdown

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
        hero.inventory_json = json.dumps(["cloak of protection"])
        text = sheet_markdown(session, hero)
        base = hero.armor_class
    assert f"- AC: {base + 1} (with magic items)" in text
