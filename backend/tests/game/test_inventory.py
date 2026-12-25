from __future__ import annotations

import pytest

from dndllm26.game.inventory import (
    apply_inventory_changes,
    has_coins,
    parse_entry,
    starting_coins,
    with_starting_coins,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("healing potion", ("healing potion", 1)),
        ("3 healing potions", ("healing potion", 3)),
        ("healing potion (3)", ("healing potion", 3)),
        ("a healing potion", ("healing potion", 1)),
        ("Healing Potion x2", ("healing potion", 2)),
        ("25 gp", ("gp", 25)),
        ("25 gold pieces", ("gp", 25)),
        ("12 silver coins", ("sp", 12)),
        ("1 platinum piece", ("pp", 1)),
        ("thieves' tools", ("thieves' tools", 1)),
        ("chain mail", ("chain mail", 1)),
    ],
)
def test_entries_parse_into_name_and_amount(text: str, expected: tuple[str, int]) -> None:
    assert parse_entry(text) == expected


@pytest.mark.parametrize("text", ["some silver", "a pile of gold coins", "", "   "])
def test_money_without_an_amount_is_not_counted(text: str) -> None:
    assert parse_entry(text) is None


def test_gains_stack_and_money_adds_up() -> None:
    items = ["longsword", "healing potion", "10 gp"]
    result = apply_inventory_changes(
        items, ["2 healing potions", "15 gold pieces", "silver dagger"], []
    )
    assert result == ["longsword", "healing potion (3)", "25 gp", "silver dagger"]


def test_losses_remove_or_decrement_and_unknown_losses_change_nothing() -> None:
    items = ["longsword", "healing potion (3)", "rope"]
    result = apply_inventory_changes(items, [], ["a healing potion", "rope", "magic carpet"])
    assert result == ["longsword", "healing potion (2)"]


def test_paying_in_a_coin_you_lack_makes_change() -> None:
    assert apply_inventory_changes(["100 sp"], [], ["5 gp"]) == ["50 sp"]
    assert apply_inventory_changes(["2 gp", "3 sp"], [], ["5 sp"]) == ["1 gp", "8 sp"]


def test_overspending_leaves_no_money_and_never_goes_negative() -> None:
    assert apply_inventory_changes(["rope", "3 gp"], [], ["50 gp"]) == ["rope"]


def test_class_starting_coins() -> None:
    assert starting_coins("Fighter") == "10 gp"
    assert starting_coins("Rogue") == "15 gp"
    assert starting_coins("Bard") == "15 gp"
    assert starting_coins("Unknown") == "10 gp"


def test_starting_coins_are_added_only_when_missing() -> None:
    assert with_starting_coins(["longsword"], "Fighter") == ["longsword", "10 gp"]
    assert with_starting_coins(["longsword", "3 sp"], "Fighter") == ["longsword", "3 sp"]
    assert has_coins(["3 sp"]) and not has_coins(["longsword"])


def test_new_hero_sheets_include_class_coins() -> None:
    from dndllm26.game.catalog import build_hero_sheet

    assert build_hero_sheet("Human", "Fighter")["inventory"][-1] == "10 gp"
    assert build_hero_sheet("Elf", "Rogue")["inventory"][-1] == "15 gp"


def test_campaign_heroes_from_old_coinless_heroes_get_coins(engine) -> None:
    import json

    from sqlmodel import Session, select

    from dndllm26.db.models import Character
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session)
        characters = session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
    for character in characters:
        assert has_coins(json.loads(character.inventory_json)), character.name


def test_existing_campaign_heroes_get_coins_once(engine) -> None:
    import json

    from sqlmodel import Session, select

    from dndllm26.db.models import Character, GameEvent
    from dndllm26.game.campaigns import grant_missing_starting_coins
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session)
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
        assert hero is not None
        hero.inventory_json = json.dumps(["longsword"])
        session.add(hero)
        for event in session.exec(  # a save from before money existed has no grant marker
            select(GameEvent).where(GameEvent.event_type == "starting_coins_granted")
        ).all():
            session.delete(event)
        session.commit()

        grant_missing_starting_coins(session)
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["longsword", "10 gp"]

        hero.inventory_json = json.dumps(["longsword"])
        session.add(hero)
        session.commit()
        grant_missing_starting_coins(session)
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["longsword"]


def test_campaigns_started_with_coins_are_never_topped_up_after_a_robbery(engine) -> None:
    import json

    from sqlmodel import Session, select

    from dndllm26.db.models import Character
    from dndllm26.game.campaigns import grant_missing_starting_coins
    from tests.game.party import make_party

    with Session(engine) as session:
        campaign_id = make_party(session)
        session.commit()
        hero = session.exec(select(Character).where(Character.campaign_id == campaign_id)).first()
        assert hero is not None
        hero.inventory_json = "[]"
        session.add(hero)
        session.commit()
        grant_missing_starting_coins(session)
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == []


def test_names_are_only_trimmed_to_singular_when_the_number_comes_first() -> None:
    assert parse_entry("lockpicks x2") == ("lockpicks", 2)
    assert parse_entry("2 lockpicks") == ("lockpick", 2)


@pytest.mark.parametrize(
    ("said", "gold"),
    [
        ("12,000 gold", 12000), ("12,000 gold pieces", 12000), ("gold (12,000)", 12000), ("1,250 gp", 1250),
        ("twelve thousand gold pieces", 12000), ("twelve thousand five hundred gold", 12500),
        ("two hundred and fifty gp", 250), ("12 thousand gold", 12000), ("a hundred gold coins", 100),
        ("twenty-five gold pieces", 25), ("a gold piece", 1), ("2,400,000 gp", 2400000), ("40 gp", 40),
    ],
)  # fmt: skip
def test_a_big_sum_is_paid_however_its_written(said, gold) -> None:
    """Twelve thousand gold for a theater was counted out, and never left the purse."""
    assert parse_entry(said) == ("gp", gold)
    pack = apply_inventory_changes(["rapier", "3000000 gp"], [], [said])
    assert pack == ["rapier", f"{3000000 - gold} gp"]


def test_a_gold_ring_is_no_sum() -> None:
    assert parse_entry("a gold ring") == ("gold ring", 1)
    assert parse_entry("two gold rings") == ("gold ring", 2)
    assert parse_entry("some gold") is None
    assert parse_entry("map of 1,000 isles") == ("map of 1,000 isles", 1)


@pytest.mark.parametrize(
    ("entry", "is_"),
    [
        ("5 bales of canvas", ("bolt of canvas", 5)),
        ("bales of canva (5)", ("bolt of canvas", 5)),
        ("two sacks of rock salt", ("barrel of salt", 2)),
        ("box of cloves", ("box of cloves", 1)),
        ("3 crates of fine wine", ("case of fine wine", 3)),
        ("silver bars (2)", ("silver bar", 2)),
        ("pinch of salt", ("pinch of salt", 1)),
        ("2 lenses", ("lens", 2)),
        ("2 canvas sacks", ("canvas sack", 2)),
        ("3 abacus", ("abacus", 3)),
    ],
)
def test_goods_from_a_story_are_goods_at_the_market(entry: str, is_: tuple[str, int]) -> None:
    from dndllm26.game.inventory import parse_entry

    assert parse_entry(entry) == is_
