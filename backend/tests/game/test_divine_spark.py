"""Divine Spark (2024 cleric, level 2): Channel Divinity can heal an ally instead of turning undead.
Both draw on the same Channel Divinity uses."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Character
from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS, normalise_resources
from dndllm26.game.combat import encounter_detail
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_divine_spark_shares_channel_divinity() -> None:
    assert "divine_spark" in CLASSES["Cleric"]["actions"]
    spark = COMBAT_ACTIONS["divine_spark"]
    assert spark["kind"] == "heal" and spark["uses_pool"] == "turn_undead"
    uses = normalise_resources("Cleric", 2, {})["class_uses"]
    assert "divine_spark" not in uses and uses["turn_undead"] == 2


def test_a_cleric_heals_with_divine_spark_and_it_spends_channel_divinity(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Cleric", level=2)
        actions = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert actions["divine_spark"]["resource"] == "2 uses remaining"
        _act(session, encounter, "divine_spark", "spark-1", total=7)
        hero = session.get(Character, me.id)
        assert json.loads(hero.resources_json)["class_uses"]["turn_undead"] == 1


def test_divine_spark_heals_with_the_clerics_wisdom(engine) -> None:
    from dndllm26.game.combat import spark_dice

    cleric = Character(campaign_id=1, name="C", role="protagonist", ancestry="Human",
                       character_class="Cleric", level=2, speed=30, max_hp=10, current_hp=10,
                       armor_class=10, wisdom=16)  # fmt: skip
    assert spark_dice(cleric) == "1d8+3"
    cleric.level = 7
    assert spark_dice(cleric) == "2d8+3"
