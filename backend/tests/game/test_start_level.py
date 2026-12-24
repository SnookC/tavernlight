"""Starting above level 1: the 2024 table's money and magic, and a hero whose sheet adds up."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from dndllm26.db.models import Character
from dndllm26.game.catalog import CLASSES, build_hero_sheet
from dndllm26.game.start_level import outfit
from dndllm26.game.treasury import identify
from dndllm26.main import create_app


def _hero(klass: str, level: int, folk: str = "Human") -> Character:
    sheet = build_hero_sheet(folk, klass)
    abilities = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
    return Character(
        campaign_id=1, name="Vex", role="protagonist", ancestry=folk, character_class=klass,
        level=level, speed=30, max_hp=20, current_hp=20, armor_class=14,
        inventory_json=json.dumps(sheet["inventory"]), resources_json="{}",
        **{ability: sheet[ability] for ability in abilities},
    )  # fmt: skip


@pytest.mark.parametrize("klass", list(CLASSES))
def test_every_class_gets_what_the_table_says(klass) -> None:
    for level, counts, gold in ((1, {}, 0), (3, {"common": 1}, 0),
                                (5, {"common": 1, "uncommon": 1}, 525),
                                (11, {"common": 2, "uncommon": 3, "rare": 1}, 5_250),
                                (17, {"common": 2, "uncommon": 4, "rare": 3, "very rare": 1},
                                 20_250)):  # fmt: skip
        hero = _hero(klass, level)
        given = outfit(hero)
        magic = [identify(one) for one in given if not one.endswith(" gp")]
        assert all(magic), given
        found: dict[str, int] = {}
        for item in magic:
            found[item.rarity] = found.get(item.rarity, 0) + 1
        assert found == counts, (klass, level, given)
        assert sum(item.attune for item in magic) <= 3
        coins = [int(one.split()[0]) for one in given if one.endswith(" gp")]
        assert (coins[0] >= gold) if gold else not coins
        assert len(set(given)) == len(given)


def test_a_better_blade_takes_the_place_of_the_old_one() -> None:
    hero = _hero("Fighter", 17)
    outfit(hero)
    pack = json.loads(hero.inventory_json)
    assert "+3 longsword" in pack and "longsword" not in pack and "shield" in pack


def test_a_campaign_begun_at_level_five(settings) -> None:
    with TestClient(create_app(settings)) as client:
        hero = client.post("/api/heroes", json={"name": "Vex", "character_class": "Wizard"}).json()
        made = client.post("/api/campaigns", json={
            "title": "t", "setting": "s", "tone": "t", "protagonist_id": hero["id"],
            "adventure_story": 6, "start_level": 5,
        }).json()  # fmt: skip
        detail = client.get(f"/api/campaigns/{made['id']}").json()
        me = detail["characters"][0]
        assert me["level"] == 5 and me["current_hp"] == me["max_hp"] > 20
        assert json.loads(me["resources_json"])["ability_increase_pending"] == 2
        assert "wand of the war mage" in json.loads(me["inventory_json"])
        assert any("begins at level 5" in turn["content"] for turn in detail["turns"])
        assert detail["campaign"]["milestone_points"] == 6
        too_high = client.post("/api/campaigns", json={
            "title": "t", "setting": "s", "tone": "t", "protagonist_id": hero["id"],
            "start_level": 21,
        })  # fmt: skip
        assert too_high.status_code == 422


def test_level_one_is_as_it_was(engine) -> None:
    with Session(engine):
        hero = _hero("Rogue", 1)
        before = hero.inventory_json
        assert outfit(hero) == [] and hero.inventory_json == before
