"""The market opens only where somebody is selling: a shop, a market, an inn or a trader."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Turn, WorldState
from dndllm26.game.traders import buys, sells, shop_here
from tests.game.party import make_party


def _at(session: Session, place: str, *story: str) -> int:
    """A party at this place, after these turns: player and GM by turns, the GM's last."""
    campaign_id = make_party(session, companions=0)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state = state or WorldState(campaign_id=campaign_id)
    state.current_location = place
    session.add(state)
    for index, text in enumerate(story):
        speaker = "Player" if index % 2 == 0 else "DM"
        session.add(Turn(campaign_id=campaign_id, speaker=speaker, content=text))
        session.commit()
    session.commit()
    return campaign_id


@pytest.mark.parametrize(
    ("place", "kinds"),
    [
        ("Barthen's Provisions", {"general"}),
        ("Lionshield Coster, Phandalin", {"general"}),
        ("Phandalin market square", {"general"}),
        ("The old trading post", {"general"}),
        ("Harl's Smithy", {"arms"}),
        ("Apothecary on Reed Lane", {"potions"}),
        ("The Stonehill Inn", {"inn"}),
        ("The Spice Exchange", {"general"}),
        ("The Cloth Hall", {"general"}),
        ("Hob's livery stable", {"stables"}),
        ("Phandalin", None),
        ("Lantern Gate", None),
        ("Town hall", None),
        ("Abandoned smithy", None),
        ("Neverwinter Wood", None),
        ("Captive of the merchants' guild", None),
    ],
)
def test_the_name_of_a_place_says_whether_anyone_trades_there(engine, place, kinds) -> None:
    with Session(engine) as session:
        found = shop_here(session, _at(session, place))
        assert (set(found.kinds) if found else None) == kinds


@pytest.mark.parametrize(
    ("story", "kinds"),
    [
        (["I go to the blacksmith.", "Heat rolls out of the smithy. A hammer rings."], {"arms"}),
        (["I look around.", "You step into the general store, and a bell jingles."], {"general"}),
        (["I ask her price.", "The merchant folds her arms. \"Twenty gold for the lot.\""],
         {"general"}),
        (["I sit down.", "The innkeeper sets a mug in front of you."], {"inn"}),
        # Hearing of a shop, passing one or finding it shut isn't being in one.
        (["I ask the guard.", "\"There's a smithy by the mill,\" says the guard."], None),
        (["I walk on.", "You walk past the shops and stop at the shrine."], None),
        (["I go to the smithy.", "The smithy is shuttered, the forge cold."], None),
        (["I ask about the dead man.", "He was a merchant, the watchman says, and he owed money."],
         None),
        (["I look for a shop.", "There is no shop in a hamlet this small."], None),
        # Once inside, the shop stays open while the talk goes on.
        (["I go to the smithy.", "You enter the smithy.", "I ask about the crest.",
          "Harl wipes his hands and squints at it."], {"arms"}),
        # Until the party leaves, in either's words.
        (["I go to the smithy.", "You enter the smithy.", "I head to the shrine.",
          "Candles gutter in the draught."], None),
        (["I go to the smithy.", "You enter the smithy.", "I thank Harl.",
          "He nods, and you step back outside."], None),
        (["I go to the smithy.",
          "You enter the smithy, find nobody, and you walk out into the yard."], None),
    ],
)  # fmt: skip
def test_the_story_says_whether_the_party_is_with_a_trader(engine, story, kinds) -> None:
    with Session(engine) as session:
        found = shop_here(session, _at(session, "Phandalin", *story))
        assert (set(found.kinds) if found else None) == kinds


def test_out_in_the_wild_it_takes_somebody_with_wares(engine) -> None:
    with Session(engine) as session:
        road = _at(session, "The Triboar Trail", "I wave.",
                   "A peddler reins in his mule and pats the goods on its back.")  # fmt: skip
        assert shop_here(session, road).attended
        empty = _at(session, "The Triboar Trail", "I walk on.", "You reach an old market cross.")
        assert shop_here(session, empty) is None


def test_leaving_an_inn_counts_before_the_place_is_updated(engine) -> None:
    with Session(engine) as session:
        cid = _at(session, "The Stonehill Inn", "I go out.", "You step outside into the drizzle.")
        assert shop_here(session, cid) is None


def test_each_shop_has_its_own_goods(engine) -> None:
    with Session(engine) as session:
        smithy = shop_here(session, _at(session, "Harl's Smithy"))
        assert sells(smithy, "longsword", "Weapons") and sells(smithy, "arrows", "Supplies")
        assert not sells(smithy, "healing potion", "Potions") and buys(smithy)
        inn = shop_here(session, _at(session, "The Stonehill Inn"))
        assert sells(inn, "a room at the inn", "Services") and sells(inn, "rations", "Supplies")
        assert not sells(inn, "longsword", "Weapons") and not buys(inn)
        store = shop_here(session, _at(session, "Barthen's Provisions"))
        assert sells(store, "healing potion", "Potions") and sells(store, "longsword", "Weapons")
        assert not sells(store, "a room at the inn", "Services")


def test_somebody_else_leaving_a_stall_shuts_no_market(engine) -> None:
    thanks = (
        "He thanks you for your service and leaves, leaving the stall empty once more. You can see "
        "the coins glinting in your hand."
    )
    with Session(engine) as session:
        cid = _at(session, "Grand Bazaar", "I show him the money.", thanks)
        assert shop_here(session, cid) is not None
    with Session(engine) as session:
        cid = _at(session, "Grand Bazaar", "I go.", "As you leave the bazaar behind, it rains.")
        assert shop_here(session, cid) is None


def test_a_trader_stays_behind_when_the_place_changes(engine) -> None:
    from dndllm26.game.campaigns import add_event

    with Session(engine) as session:
        cid = _at(session, "Blue Heron", "We listen.", "Around you the merchants sell their goods.",
                  "Hello Miss Wenna!", "Wenna steps out and hands you a lantern.")  # fmt: skip
        assert shop_here(session, cid).kinds == {"general"}
        for place in ("Grand Bazaar", "Blue Heron"):
            add_event(session, cid, "choices_updated", {"location": place})
        assert shop_here(session, cid) is None
        session.add(
            Turn(campaign_id=cid, speaker="DM", content="Wenna smiles from behind the bar.")
        )
        session.commit()
        assert shop_here(session, cid).kinds == {"inn"}


def test_going_to_the_board_at_the_bazaar_is_no_leaving_it(engine) -> None:
    from dndllm26.game.campaigns import add_event

    board = "You head over to the notice board and scan the postings."
    with Session(engine) as session:
        cid = _at(session, "Grand Bazaar", "I go to the notice board at the bazaar.", board)
        assert shop_here(session, cid).kinds == {"general"}
    with Session(engine) as session:
        cid = _at(
            session, "Grand Bazaar", "I leave the bazaar and walk back to my inn.", "It rains."
        )
        assert shop_here(session, cid) is None
    with Session(engine) as session:  # and somewhere new is what its name says it is
        cid = _at(session, "The Old Mill", "I walk to the market square.", "It is a cold day.")
        add_event(session, cid, "choices_updated", {"location": "The Old Mill"})
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "Market Square"
        session.add(state)
        add_event(session, cid, "choices_updated", {"location": "Market Square"})
        session.commit()
        assert shop_here(session, cid).kinds == {"general"}


def test_a_scene_later_the_place_is_what_its_name_says(engine) -> None:
    with Session(engine) as session:
        cid = _at(session, "Grand Bazaar", "I buy a rapier.", "You leave the bazaar, rapier in hand.",
                  "I'm still here, so I look for the reeve.", "Marta Quill waits by the fountain.")  # fmt: skip
        assert shop_here(session, cid).kinds == {"general"}


def test_back_to_town_is_somewhere(engine) -> None:
    from dndllm26.game.campaigns import as_if_in_town

    with Session(engine) as session:
        cid = _at(session, "Silver Mine")
        been = ["The Second-Best Inn", "Silver Mine"]
        move = "I walk back to town and look at the job board."
        with as_if_in_town(session, cid, move, been) as there:
            assert there
        with as_if_in_town(session, cid, "I walk deeper into the mine.", been) as there:
            assert not there
