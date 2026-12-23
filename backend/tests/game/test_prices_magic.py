"""Uncommon magic items have a price, under the names the game understands."""

from dndllm26.game.prices import price_guide


def test_the_price_guide_names_the_magic_items_the_game_knows() -> None:
    guide = price_guide("I ask the merchant what she has for sale.")
    assert "wand of magic missiles" in guide and "boots of elvenkind" in guide
    assert "400 gp" in guide and "bracers of defense" in guide
