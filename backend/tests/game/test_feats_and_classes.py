"""Every feat on every class: Weapon Master on a wizard once went round in circles until the campaign
wouldn't open any more."""

from __future__ import annotations

import json

import pytest

from dndllm26.db.models import Character
from dndllm26.game.catalog import CLASSES
from dndllm26.game.feats import FEATS
from dndllm26.game.path_choices import PICKS, _open, picked, picks
from dndllm26.game.spell_lists import magic_known, spell_card
from dndllm26.game.weapons import proficient_with


@pytest.mark.parametrize("klass", sorted(CLASSES))
def test_every_feat_on_every_class(klass: str) -> None:
    for feat in FEATS:
        hero = Character(
            campaign_id=1, name="Tam", role="protagonist", ancestry="Human", character_class=klass, level=19,
            current_hp=50, max_hp=50, armor_class=12, strength=14, dexterity=14, constitution=14,
            intelligence=14, wisdom=14, charisma=14, skills_json="[]", conditions_json="[]", spells_json="[]",
            inventory_json=json.dumps(["longsword", "dagger"]), resources_json=json.dumps({"feats": [feat]}),
        )  # fmt: skip
        proficient_with(hero, "longsword")
        picked(hero, "warden")
        magic_known(hero)
        spell_card(hero)
        for key in _open(hero, json.loads(hero.resources_json)):
            assert isinstance(picks(hero, key), list), (klass, feat, key)


@pytest.mark.parametrize(
    ("klass", "choice", "order"),
    [("Cleric", "divine_order", "protector"), ("Druid", "primal_order", "warden"),
     ("Warlock", "invocations", "pact_of_the_blade")],
)  # fmt: skip
def test_orders_that_teach_weapons_still_do(klass: str, choice: str, order: str) -> None:
    hero = Character(
        campaign_id=1, name="Tam", role="protagonist", ancestry="Human", character_class=klass, level=5,
        current_hp=50, max_hp=50, armor_class=12, resources_json=json.dumps({PICKS: {choice: [order]}}),
    )  # fmt: skip
    assert proficient_with(hero, "longsword")
