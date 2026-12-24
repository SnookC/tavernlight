"""Potions, books, wands and rings between fights, and what the hours do to them."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.clock import advance_clock, current_time
from dndllm26.game.elixirs import use_item
from dndllm26.game.magic_card import magic_card, magic_line
from dndllm26.game.progression import rest_party
from dndllm26.game.scores import score
from dndllm26.game.wondrous import charges_left, regain_charges, spend_charge
from tests.game.party import make_party, protagonist
from tests.game.test_magic_in_fights import Fixed
from tests.game.test_treasury import hero


def _pack(session: Session, *pack: str, klass: str = "Fighter", **stats: object):
    campaign_id = make_party(session, companions=0)
    who = protagonist(session, campaign_id)
    who.character_class = klass
    who.inventory_json = json.dumps(list(pack))
    for key, value in stats.items():
        setattr(who, key, value)
    session.add(who)
    session.commit()
    return campaign_id, who


def _town(session: Session, campaign_id: int, place: str = "The Silver Stag Inn") -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state.current_location = place
    session.add(state)
    session.commit()


def test_a_potion_works_until_the_time_of_day_changes(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "potion of hill giant strength", strength=16)
        line = use_item(session, campaign_id, who.id, "potion of hill giant strength")
        assert "Strength is 21" in line
        assert score(who, "strength") == 21
        assert "potion" not in who.inventory_json
        advance_clock(session, campaign_id, "evening")
        session.commit()
        session.refresh(who)
        assert score(who, "strength") == 16
        said = [turn.content for turn in session.exec(select(Turn))]
        assert any("worn off" in line for line in said)


def test_the_same_potion_twice_is_a_waste_and_refused(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "potion of climbing (2)")
        use_item(session, campaign_id, who.id, "potion of climbing")
        with pytest.raises(ConflictError, match="still working"):
            use_item(session, campaign_id, who.id, "potion of climbing")
        assert "potion of climbing" in who.inventory_json


def test_healing_potions_of_every_strength_are_drunk(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "potion of supreme healing", max_hp=90, current_hp=10)
        line = use_item(session, campaign_id, who.id, "potion of supreme healing", dice=Fixed(4))
        assert who.current_hp == 70
        assert "+60 HP" in line
        with pytest.raises(ValidationError, match="isn't carrying"):
            use_item(session, campaign_id, who.id, "potion of supreme healing")


def test_ropes_are_not_for_drinking(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "rope")
        with pytest.raises(ValidationError, match="nothing to drink"):
            use_item(session, campaign_id, who.id, "rope")


def test_six_days_with_a_manual_make_you_stronger_for_good(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "manual of gainful exercise", strength=20)
        _town(session, campaign_id)
        day, _ = current_time(session, campaign_id)
        line = use_item(session, campaign_id, who.id, "manual of gainful exercise")
        assert who.strength == 22
        assert "20 → 22" in line
        assert current_time(session, campaign_id)[0] == day + 6
        assert "manual" not in who.inventory_json


def test_a_short_rest_attunes_and_a_pearl_gives_a_slot_back(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "pearl of power", klass="Cleric", level=5)
        slots = {"1": 4, "2": 3, "3": 1}
        who.resources_json = json.dumps({"spell_slots": slots, "attuned": []})
        session.add(who)
        session.commit()
        events = rest_party(session, campaign_id, "short", 0)
        assert any("attunes to the pearl of power" in line for line in events)
        events = rest_party(session, campaign_id, "short", 0)
        assert any("level 3 spell slot (pearl of power)" in line for line in events)
        events = rest_party(session, campaign_id, "short", 0)
        assert not any("pearl of power" in line for line in events)  # once a day


def test_a_long_rest_keeps_the_bond_and_refills_some_of_the_wand(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "wand of magic missiles", "cloak of protection")
        _town(session, campaign_id)
        who.resources_json = json.dumps(
            {"attuned": ["cloak of protection"], "wand_charges": {"wand of magic missiles": 1}}
        )
        session.add(who)
        session.commit()
        rest_party(session, campaign_id, "long", 0, dice=Fixed(2))
        session.refresh(who)
        kept = json.loads(who.resources_json)
        assert kept["attuned"] == ["cloak of protection"]
        assert kept["wand_charges"] == {"wand of magic missiles": 4}  # 1 + (2 + 1)


def test_the_last_charge_can_be_the_end_of_a_wand() -> None:
    lucky = hero(
        "wand of magic missiles", resources={"wand_charges": {"wand of magic missiles": 1}}
    )
    assert spend_charge(lucky, "wand of magic missiles", dice=Fixed(20)) == ""
    assert charges_left(lucky, "wand of magic missiles") == 0
    unlucky = hero(
        "wand of magic missiles", resources={"wand_charges": {"wand of magic missiles": 1}}
    )
    assert "crumbles" in spend_charge(unlucky, "wand of magic missiles", dice=Fixed(1))
    assert "wand" not in unlucky.inventory_json


def test_beads_never_grow_back() -> None:
    who = hero("necklace of fireballs", resources={"wand_charges": {"necklace of fireballs": 2}})
    assert regain_charges(who, dice=Fixed(6)) == []
    spend_charge(who, "necklace of fireballs")
    assert "last of the necklace" in spend_charge(who, "necklace of fireballs")
    assert "necklace" not in who.inventory_json


def test_a_ring_of_regeneration_mends_as_the_day_goes(engine) -> None:
    with Session(engine) as session:
        campaign_id, who = _pack(session, "ring of regeneration", max_hp=40, current_hp=7)
        advance_clock(session, campaign_id, "evening")
        session.refresh(who)
        assert who.current_hp == 40


def test_the_card_tells_the_screen_everything() -> None:
    who = hero("cloak of protection", "wand of fireballs", "potion of heroism", "tome of clear thought",
               "belt of hill giant strength", "rope",
               resources={"attuned": ["belt of hill giant strength"], "temp_hp": 4})  # fmt: skip
    card = magic_card(who)
    assert card["attuned"] == ["belt of hill giant strength"]
    assert card["boosted"] == {"strength": 21}
    assert card["temp_hp"] == 4
    items = card["items"]
    assert items["cloak of protection"]["attuned"] is False
    assert items["cloak of protection"]["barred"] == ""
    assert "spellcaster" in items["wand of fireballs"]["barred"]
    assert (items["wand of fireballs"]["charges"], items["wand of fireballs"]["most_charges"]) == (
        7,
        7,
    )
    assert items["potion of heroism"]["use"] == "drink"
    assert items["tome of clear thought"]["use"] == "study"
    assert "rope" not in items


def test_the_game_master_hears_what_each_thing_does() -> None:
    told = magic_line(hero("immovable rod", "cloak of protection", "healing potion",
                           resources={"attuned": []}))  # fmt: skip
    assert "immovable rod (press the button" in told
    assert "cloak of protection (not attuned" in told
    assert "healing potion" not in told


def test_a_chest_offers_finds_that_suit_the_party(engine) -> None:
    from dndllm26.game.campaigns import build_campaign_context
    from dndllm26.game.prompts import _treasure_line

    with Session(engine) as session:
        campaign_id, _who = _pack(session, "longsword")
        context = build_campaign_context(session, campaign_id, turn_limit=5)
        assert len(context.world.treasure_ideas) == 4
        assert context.world.treasure_ideas[0] in _treasure_line(context, "I open the chest")
        assert _treasure_line(context, "I greet the innkeeper") == ""


def test_hoards_suit_the_level_and_the_hands() -> None:
    import random

    from dndllm26.game.hoard import gear_for, pick_treasure
    from dndllm26.game.treasury import RARITIES, identify, may_attune

    rogue = hero("shortsword", "leather armor", klass="Rogue", level=2)
    assert "+1 shortsword" in gear_for(rogue, "uncommon")
    assert not any("shield" in name for name in gear_for(rogue, "uncommon"))
    dice = random.Random(7)
    for level, best in ((1, "rare"), (8, "very rare"), (18, "legendary")):
        rogue.level = level
        for _ in range(300):
            name = pick_treasure([rogue], dice)
            item = identify(name)
            assert item is not None, name
            assert RARITIES.index(item.rarity) <= RARITIES.index(best), name
            assert not may_attune(rogue, item), name


def test_the_market_buys_and_sells_a_little_magic(engine) -> None:
    from dndllm26.game.market import buy, curios, market_view, sell

    with Session(engine) as session:
        campaign_id, who = _pack(session, "ring of protection", "900 gp")
        _town(session, campaign_id, "Phandalin market")
        view = market_view(session, campaign_id)
        shelf = [entry for entry in view["stock"] if entry["shelf"] == "Magic"]
        assert 3 <= len(shelf) <= 4
        assert view["notes"][shelf[0]["item"]]
        assert curios(session, campaign_id) == curios(session, campaign_id)
        cheapest = min(shelf, key=lambda entry: entry["price_cp"])
        assert "buys" in buy(session, campaign_id, who.id, cheapest["item"])
        assert "2,000 gp" in sell(session, campaign_id, who.id, "ring of protection")
        session.refresh(session.get(Character, who.id))
