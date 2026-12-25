"""More monsters: each new template is complete, choosable, matched by name, and has a fate."""

from __future__ import annotations

import typing

import pytest

from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import _enemy_template
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.prompts import build_roll_decision_messages
from dndllm26.game.schemas import RollDecisionOutput

NEW = (
    "guard",
    "kobold",
    "orc",
    "zombie",
    "giant_spider",
    "bugbear",
    "giant_rat",
    "hobgoblin",
    "dire_wolf",
    "thug",
)


@pytest.mark.parametrize("key", NEW)
def test_each_new_monster_is_complete(key: str) -> None:
    stats = ENEMIES[key]
    assert {"name", "hp", "ac", "attack", "damage", "lane"} <= set(stats)
    assert key in FATE_BY_ENEMY and key in PLURAL


def test_the_referee_may_choose_every_monster() -> None:
    allowed = typing.get_args(
        typing.get_args(RollDecisionOutput.model_fields["encounter_enemies"].annotation)[0]
    )
    assert set(allowed) == set(ENEMY_GUIDE) and len(allowed) >= 116
    RollDecisionOutput(requires_roll=False, encounter_enemies=["giant_spider", "guard"])


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Town Guard 1", "guard"),
        ("Giant Spider", "giant_spider"),
        ("Rotting Zombie", "zombie"),
        ("Orc raider", "orc"),
        ("Dire Wolf", "dire_wolf"),
        ("Wolf 2", "wolf"),
        ("Sewer rat", "giant_rat"),
        ("Hill Giant", "hill_giant"),
        ("Young green dragon", "young_green_dragon"),
        ("Troll", "troll"),
        ("Someone odd", "bandit"),
    ],
)
def test_names_find_the_right_template(name: str, key: str) -> None:
    assert _enemy_template(name) == key


def test_the_referee_is_told_what_each_template_is_for(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.campaigns import build_campaign_context
    from tests.game.party import make_party

    with Session(engine) as session:
        context = build_campaign_context(session, make_party(session), turn_limit=10)
    _system, user = build_roll_decision_messages(context, "I attack the town guard.")
    for key in ("bandit", "goblin", "wolf", "skeleton", "stirge"):
        assert f"{key} (" in user
    assert "guard (watchmen, soldiers" in user


def test_big_monsters_only_face_strong_parties(engine) -> None:
    from sqlmodel import Session, select

    from dndllm26.db.models import Character
    from dndllm26.game.combat import balanced_enemy_keys
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        assert balanced_enemy_keys(session, campaign_id, ["young_dragon"]) == ["kobold"]
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()
        hero.level = 10
        session.add(hero)
        session.commit()
        assert balanced_enemy_keys(session, campaign_id, ["troll"]) == ["troll"]
