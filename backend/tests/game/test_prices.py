"""When the hero shops, the GM gets standard prices so deals are fair and consistent."""

from __future__ import annotations

from sqlmodel import Session

from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.prices import PRICES, price_guide
from dndllm26.game.prompts import build_dm_prompt
from tests.game.party import make_party


def test_shopping_words_bring_the_price_list() -> None:
    for action in (
        "I buy a rope",
        "How much for the sword?",
        "I sell the ruby to the merchant",
        "I visit the shop",
    ):
        assert "Potion of healing: 50 gp" in price_guide(action)


def test_other_actions_do_not() -> None:
    assert price_guide("I climb the wall") == ""
    assert price_guide("I attack the bandit") == ""


def test_the_gm_sees_prices_only_when_shopping(engine) -> None:
    with Session(engine) as session:
        context = build_campaign_context(session, make_party(session), turn_limit=10)
    _system, shopping = build_dm_prompt(context, "I want to buy a healing potion.", [])
    _system, walking = build_dm_prompt(context, "I walk north.", [])
    assert "Standard prices" in shopping and "Standard prices" not in walking


def test_prices_follow_the_players_handbook() -> None:
    assert PRICES["Rope, hempen (50 ft)"] == "1 gp"
    assert PRICES["Longsword"] == "15 gp"
