"""Gems and art keep their price, and somebody can say what it is."""

from __future__ import annotations

import pytest

from dndllm26.game.gems import gem_worth


@pytest.mark.parametrize(("name", "level", "worth"), [
    ("ruby", 3, 5000), ("black pearl", 3, 500), ("pearl", 3, 100), ("star ruby", 3, 1000), ("black sapphire", 1, 5000),
    ("blue sapphire", 1, 1000), ("jewels", 17, 20000), ("jewels", 6, 500), ("gem", 1, 10), ("diamonds", 9, 5000),
    ("silver goblet", 5, 250), ("golden jeweled crown", 17, 7500), ("rapier", 17, 0), ("jewelry box", 17, 0),
    ("pouch of gems", 17, 0), ("pearl of power", 17, 0), ("map", 1, 0), ("moss agate", 1, 10),
])  # fmt: skip
def test_what_it_is_worth(name: str, level: int, worth: int) -> None:
    assert gem_worth(name, level) == worth


def test_a_jeweler_names_a_sum(engine) -> None:
    from sqlmodel import Session

    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.paying import fair_offers
    from tests.game.test_fortunes import _rich

    with Session(engine) as session:
        cid, hero = _rich(session, "100 gp", level=9)
        hero.inventory_json = '["100 gp", "jewels", "rapier"]'
        session.add(hero)
        session.commit()
        world = build_campaign_context(session, cid, turn_limit=5)
        assert "jewels 500 gp" in fair_offers("I have the jewels valued by a jeweler.", world)
        assert fair_offers("I put the jewels in the safe.", world) == ""
