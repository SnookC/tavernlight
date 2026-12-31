"""Offers on the table: a price named in the story is kept, taken exactly, and argued over once."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, Turn
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.offers import accept, ask_for_more, find_offers, offers_view
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.types import WorldUpdate
from tests.game.test_first_evening import OFFER
from tests.game.test_gm_quests import _ready
from tests.game.test_inspiration import Dice

PACK = ["rare wolfsbane and mistletoe", "vial of antitoxin", "arrows (20)", "5 gp"]


def _scene(session: Session, cid: int, key: str, action: str, told: str, **changes):
    move = prepare_action(session, campaign_id=cid, idempotency_key=f"offer-{key}", action=action,
                          prompt_history_limit=10, stale_seconds=900)  # fmt: skip
    update = WorldUpdate(
        location=changes.pop("location", "Elara's Apothecary"), objective="", summary="",
        choices=("Go on.",), npcs=("Elara, an apothecary",), said=action, **changes,
    )  # fmt: skip
    persist_narrative(session, request_id=move.request_id, dm_text=told, world_update=update)
    session.commit()
    return move


def _at_elaras(session: Session) -> tuple[int, Character]:
    cid = _ready(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps(PACK)
    session.add(hero)
    session.commit()
    _scene(session, cid, "first", "I want to sell my herbs and the antitoxin.", OFFER)
    session.refresh(hero)
    return cid, hero


def test_prices_are_tied_to_the_goods_they_are_for() -> None:
    found = find_offers(OFFER, "I show my wolfsbane. I also have antitoxin.", PACK, 1)
    assert [(one["item"], one["price"]) for one in found] == [
        ("rare wolfsbane and mistletoe", 1500),
        ("vial of antitoxin", 4000),
    ]
    lot = '"I’ll give you thirty gold for the lot," he says.'
    one = find_offers(lot, "I want to sell the wolfsbane and the antitoxin", PACK, 1)
    assert one[0]["price"] == 3000 and len(one[0]["goods"]) == 2
    each = '"I can pay 2 copper for the arrows, each."'
    assert find_offers(each, "", PACK, 1)[0]["price"] == 40


@pytest.mark.parametrize(
    "told",
    [
        '"I’ll pay you 5 gold pieces for a day’s watch," he says.',  # wages
        '"The sword costs 15 gold," she says.',
        '"I’ll give you 5000 gold for the vial of antitoxin!"',  # no such buyer at level 1
        "Elara looks at the vial of antitoxin and shrugs.",
    ],
)
def test_wages_prices_and_fortunes_are_no_offers(told) -> None:
    assert find_offers(told, "What do you pay me?", PACK, 1) == []


def test_an_offer_waits_and_the_button_takes_it_exactly(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_elaras(session)
        shown = campaign_detail(session, cid, turn_limit=10)["offers"]
        assert [(one["who"], one["price"]) for one in shown] == [
            ("Elara", "15 gp"),
            ("Elara", "40 gp"),
        ]
        line = accept(session, cid, "vial of antitoxin")
        assert "sells vial of antitoxin to Elara for 40 gp" in line
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == [
            "rare wolfsbane and mistletoe", "arrows (20)", "45 gp"]  # fmt: skip
        with pytest.raises(NotFoundError):
            accept(session, cid, "vial of antitoxin")
        # The next scene tells of the forty gold again, and it isn't paid twice.
        _scene(session, cid, "next", "I thank her.", "She counts 40 gold into your palm.",
               items_gained=("40 gp",), items_lost=("vial of antitoxin",))  # fmt: skip
        session.refresh(hero)
        assert "45 gp" in json.loads(hero.inventory_json)


def test_saying_deal_takes_what_is_on_the_table(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_elaras(session)
        deal = "Deal! I give Elara the herbs and the vial and she gives me the gold."
        move = _scene(session, cid, "deal", deal, "Elara nods and counts out the coins.",
                      items_gained=("gold coins",))  # fmt: skip
        assert len(move.context.world.just_sold) == 2
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["arrows (20)", "60 gp"]
        assert offers_view(session, cid) == []
        notes = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert not any("You count the coins" in note for note in notes)


@pytest.mark.parametrize(
    "words", ["No deal, I want more.", "Would you take it for 60?", "I don't sell it for that."]
)
def test_other_words_leave_the_offer_standing(engine, words) -> None:
    with Session(engine) as session:
        cid, hero = _at_elaras(session)
        _scene(session, cid, "talk", words, "Elara shrugs.")
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == PACK
        assert len(offers_view(session, cid)) == 2


def test_asking_for_more_is_one_check(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _at_elaras(session)
        assert "goes up to 48 gp" in ask_for_more(session, cid, "vial of antitoxin", Dice(20))
        assert "won't go over 15 gp" in ask_for_more(
            session, cid, "rare wolfsbane and mistletoe", Dice(1))  # fmt: skip
        with pytest.raises(ConflictError):
            ask_for_more(session, cid, "vial of antitoxin", Dice(20))
        assert offers_view(session, cid)[1]["price"] == "48 gp"


def test_offers_stay_behind_when_the_hero_goes(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _at_elaras(session)
        _scene(session, cid, "away", "I walk to the harbor.", "Gulls cry.", location="Harbor")
        assert offers_view(session, cid) == []
    with Session(engine) as session:
        cid, _hero = _at_elaras(session)
        for number in range(4):
            _scene(session, cid, f"wait{number}", "I look at the shelves.", "Jars and bottles.")
        assert offers_view(session, cid) == []


def test_the_routes_take_and_argue() -> None:
    from dndllm26.api.routes.campaigns import router

    paths = {route.path for route in router.routes}
    assert any(path.endswith("/offers/accept") for path in paths)
    assert any(path.endswith("/offers/haggle") for path in paths)


BERTRAND = (
    "You head to the Grand Bazaar, the rain tapping gently on the cobblestones. Bertrand, a stout "
    "merchant with a keen eye, greets you with a nod. “Cora, I see you have some linen and cloves. "
    "These are quite the hot commodities this week. I’ll give you 40 gold for the linen and 50 gold "
    "for the cloves.”"
)


def test_two_prices_in_a_breath_are_two_offers_and_not_a_sale(engine) -> None:
    pack = ["bolt of linen (2)", "box of cloves", "290 gp"]
    move = "I walk to the Grand Bazaar to sell my linen and cloves."
    found = find_offers(BERTRAND, move, pack, 6)
    assert [(one["item"], one["price"]) for one in found] == [
        ("bolt of linen", 4000), ("box of cloves", 5000)]  # fmt: skip
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json, hero.level = json.dumps(pack), 6
        session.add(hero)
        session.commit()
        # What the model made of it: sold, for a sum nobody named.
        _scene(session, cid, "bazaar", move, BERTRAND, location="Bertrand's stall",
               items_gained=("130 gp",), items_lost=("bolt of linen (2)", "box of cloves"))  # fmt: skip
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == pack
        assert [one["price"] for one in offers_view(session, cid)] == ["40 gp", "50 gp"]


def test_a_sale_the_story_shows_is_a_sale(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["box of cloves", "10 gp"])
        session.add(hero)
        session.commit()
        told = "“I’ll give you 50 gold for the cloves.” He counts out the gold, and you hand over the box."
        _scene(session, cid, "sale", "I sell him the cloves", told, items_gained=("50 gp",),
               items_lost=("box of cloves",))  # fmt: skip
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["60 gp"]


def test_the_old_rapier_is_one_and_not_the_one_you_wear() -> None:
    """Cora showed a lord the rapier from the chest, and he was offered her own blade as well."""
    pack = ["rapier", "pearl of power", "finely crafted rapier (2)", "908 gp"]
    told = ('"I would offer you 800 gold pieces for the pair, as they would greatly enhance my '
            'collection."')  # fmt: skip
    asked = (
        "I show him the old Fenwick rapier and the pearl of power. What would you pay for these?"
    )
    (offer,) = find_offers(told, asked, pack, 9)
    assert sorted(map(tuple, offer["goods"])) == [
        ("finely crafted rapier", 1),
        ("pearl of power", 1),
    ]
    many = ["silver ring", "golden ring", "ring"]
    (offer,) = find_offers(
        '"I\'ll give you 9 gold for the silver ring."', "I show him my rings.", many, 9
    )
    assert ["golden ring", 1] in offer["goods"] or offer["goods"] == [["silver ring", 1]]
    (offer,) = find_offers('"I\'ll give you 20 gold for it."', "I offer him my rapier.", pack, 9)
    assert offer["goods"] == [["rapier", 1]]
    (offer,) = find_offers(
        '"I\'ll give you 90 gold for the rapiers."', "I offer him the rapiers.", pack, 9
    )
    assert ["finely crafted rapier", 2] in offer["goods"]
    (offer,) = find_offers(
        '"I\'ll give you 5 gold for the arrows."', "I offer him my arrows.", ["arrows (20)"], 3
    )
    assert offer["goods"] == [["arrows", 20]]


def test_a_higher_price_that_is_paid_is_the_sale(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["rapier", "pearl of power", "10 gp"])
        hero.level = 9
        session.add(hero)
        session.commit()
        _scene(session, cid, "a", "I show him the pearl of power. What would you pay?",
               '"I would offer you 800 gold pieces for the pearl," says Lord Dorian.')  # fmt: skip
        _scene(session, cid, "b", "Could you make it 1,000? There's a story to it.",
               '"Very well, I will raise my offer to 1,000 gold pieces." He counts out the coins, placing '
               "them into your hand.", items_gained=("1000 gp",))  # fmt: skip
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["rapier", "1010 gp"]
        assert offers_view(session, cid) == []


def test_a_higher_price_that_is_only_named_is_an_offer(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["pearl of power", "10 gp"])
        hero.level = 9
        session.add(hero)
        session.commit()
        _scene(session, cid, "a", "I show him the pearl of power. What would you pay?",
               '"I would offer you 800 gold pieces for the pearl," says Lord Dorian.')  # fmt: skip
        _scene(session, cid, "b", "Could you make it 1,000?",
               '"Very well, I will offer 1,000 gold pieces for the pearl." He waits for your answer.')  # fmt: skip
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["pearl of power", "10 gp"]
        assert offers_view(session, cid)[0]["price"] == "1,000 gp"


@pytest.mark.parametrize(
    ("said", "sold"),
    [
        ("I'll take the Red Annis job. 640 gold, alive or dead.", False),
        ('I turn to the reeve. "Deal. Where do I start?"', False),
        ("I tell Elara she has a deal: I accept.", True),
        ("I'll take the 800 gold for the pearl.", True),
    ],
)
def test_taking_a_job_sells_nothing(engine, said: str, sold: bool) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["pearl of power", "10 gp"])
        hero.level = 9
        session.add(hero)
        session.commit()
        _scene(session, cid, "a", "I show him the pearl of power. What would you pay?",
               '"I would offer you 800 gold pieces for the pearl," says Elara.')  # fmt: skip
        _scene(session, cid, "b", "I look at the notice board.",
               "The reeve is offering 640 gold pieces for an outlaw.")  # fmt: skip
        assert offers_view(session, cid)
        _scene(session, cid, "c", said, "Somebody nods.")
        session.refresh(hero)
        assert ("pearl of power" not in json.loads(hero.inventory_json)) is sold


VEX = (
    "Vex Thorn’s keen eyes sparkle. “These stones certainly have potential,” she remarks. “I’ll offer you "
    "1,000 gold pieces for them, and perhaps more if you can tell me where they are from.”"
)


def test_a_thousand_it_is(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json, hero.level = (
            json.dumps(["small pouch of glowing stones", "journal"]),
            12,
        )
        session.add(hero)
        session.commit()
        move = "I show Vex Thorn the glowing stones. What would you pay?"
        _scene(session, cid, "vex", move, VEX, location="Vex Thorn's")
        assert [one["who"] for one in offers_view(session, cid)] == ["Vex Thorn"]
        yes = '"A thousand it is, Vex. Deal!" I give her the pouch of stones and keep the journal.'
        prepare_action(session, campaign_id=cid, idempotency_key="yes", action=yes)
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["journal", "1000 gp"]


RUNA = (
    "“Let’s see,” she says. “I’ll offer you 200 gold pieces for the jewelry, 100 gold pieces for the scroll of "
    "synaptic static, and 50 gold pieces for the ancient coins.”"
)


@pytest.mark.parametrize("said, left", [
    ("\"Sold, the coins and the jewelry! But not the scroll, Runa, I keep that.\"", ["scroll of synaptic static"]),
    ("Deal! I sell everything except the ancient coins.", ["ancient coins (16)"]),
    ("Deal, Runa! All of it.", []),
])  # fmt: skip
def test_what_you_keep_you_keep(engine, said: str, left: list[str]) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(
            ["10 gp", "valuable jewelry", "scroll of synaptic static", "ancient coins (16)"]
        )
        hero.level = 12
        session.add(hero)
        session.commit()
        ask = "I put the jewelry, the scroll of synaptic static and the 16 ancient coins on her counter."
        _scene(
            session,
            cid,
            "runa",
            ask,
            RUNA,
            location="Runa's pawnshop",
        )
        assert len(offers_view(session, cid)) == 3
        gone = {"valuable jewelry": 200, "scroll of synaptic static": 100, "ancient coins (16)": 50}
        paid = sum(price for name, price in gone.items() if name not in left)
        told = f"Runa nods and counts out the coins. You leave with {10 + paid} gold pieces."
        _scene(
            session,
            cid,
            "sold",
            said,
            told,
            items_gained=(f"{paid} gp",),
            items_lost=(f"{paid} gp",),
        )
        session.refresh(hero)
        pack = json.loads(hero.inventory_json)
        assert f"{10 + paid} gp" in pack and [one for one in pack if not one.endswith("gp")] == left


def test_a_rare_scroll_isnt_the_price_of_a_coat() -> None:
    from types import SimpleNamespace

    from dndllm26.game.market import fair_price
    from dndllm26.game.paying import fair_offers
    from dndllm26.game.scrolls import scroll_worth

    assert scroll_worth("scroll of synaptic static") == 3000
    assert scroll_worth("scroll of identify") == 50 and scroll_worth("treasure map") == 0
    assert fair_price("scroll of synaptic static") == 150_000
    hero = SimpleNamespace(
        level=9, inventory=("10 gp", "scroll of synaptic static", "rapier", "old boot")
    )
    context = SimpleNamespace(characters=(hero,), world=SimpleNamespace(just_sold=()))
    told = fair_offers(
        "I put the scroll of synaptic static and the old boot down. What would you pay?", context
    )
    assert (
        "scroll of synaptic static 1,500 gp" in told and "boot" not in told and "rapier" not in told
    )
    assert fair_offers("I read the scroll of synaptic static.", context) == ""


def test_the_one_who_names_the_price_is_the_buyer() -> None:
    from dndllm26.game.offers import _who_offers

    told = (
        "Elara Voss’s eyes widen as you mention the bank. “Cora, I knew you’d see it.” You spend the morning at the "
        "Grand Bazaar, seeking out a jeweler known for his fair dealings, Zephyr Stonecut. “These gemstones are "
        "exquisite,” he says. “I’d offer you 20,000 gold pieces for them.” Back at Elara’s shop, the letters wait."
    )
    assert _who_offers(told, ["Elara Voss"], "Cora Thistledown") == "Zephyr Stonecut"
    assert _who_offers("“I’ll give you 40 gold for it,” says Elara.", ["Elara"], "Cora") == ""


def test_money_for_a_deed_is_no_offer_for_a_ledger() -> None:
    told = (
        "“I am here for the book,” she says. She introduces herself as Elara Voss’s sister, Miralda Voss. She explains that "
        "the book holds secrets. She offers you 3,000 gold pieces if you can ensure the book remains untouched until dawn."
    )
    pack = ["small worn ledger", "scroll", "worn leather-bound journal", "20 gp"]
    assert find_offers(told, "I stay on my chair. What are you looking for?", pack, 20) == []
    paid = "“I’ll give you 40 gold for the journal if you throw in the ledger,” she says."
    assert find_offers(paid, "I show her the journal.", pack, 20)
