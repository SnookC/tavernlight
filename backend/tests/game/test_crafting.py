"""Made by hand: material at half price, a day for every 10 gp, and only what you know how to make."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, WorldState
from dndllm26.game import crafting
from dndllm26.game.clock import current_time
from dndllm26.game.crafting import TRADE, bench, go_on, learn, make, pick_trade, trades
from dndllm26.game.market import STOCK
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from tests.game.test_gm_quests import _ready


def _hero(session: Session, *, klass="Fighter", background="farmer", gold=1000, place="The Stonehill Inn",
          skills=(), level=1, alone=True, **sheet) -> tuple[int, Character]:  # fmt: skip
    cid = _ready(session)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.character_class, hero.level, hero.intelligence = klass, level, 14
    hero.inventory_json = json.dumps([f"{gold} gp"])
    hero.skills_json = json.dumps(list(skills))
    hero.resources_json = json.dumps({"background": background, **sheet})
    session.add_all([state, hero])
    if alone:
        for one in session.exec(select(Character).where(Character.role != "protagonist")).all():
            session.delete(one)
    session.commit()
    return cid, hero


def _pack(session: Session, hero: Character) -> list[str]:
    session.refresh(hero)
    return json.loads(hero.inventory_json)


def test_everything_a_trade_makes_is_in_the_shops() -> None:
    sold = {name for name, *_rest in STOCK}
    for trade in TRADE.values():
        assert set(trade.makes) <= sold, trade.name


def test_half_the_price_and_a_day_for_ten_gold(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, trades=["smith"])
        day, _ = current_time(session, cid)
        told = make(session, cid, "chain mail")  # 75 gp
        assert _pack(session, hero) == ["962 gp", "5 sp", "chain mail"]
        assert current_time(session, cid) == (day + 8, "morning")
        assert "8 days, and it's done: chain mail" in told["note"] and "37 gp 5 sp" in told["note"]
        assert "smith" in trades(hero)  # a night's sleep doesn't take a trade away


def test_big_work_goes_on_where_it_stopped(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, trades=["smith"])
        day, _ = current_time(session, cid)
        assert "12 more to go" in make(session, cid, "breastplate")["note"]  # 400 gp: 40 days
        assert "breastplate" not in _pack(session, hero)
        with pytest.raises(ConflictError, match="still on the bench"):
            make(session, cid, "dagger")
        assert bench(session, cid)["making"]["left"] == 12
        assert "it's done" in go_on(session, cid)["note"]
        assert "breastplate" in _pack(session, hero) and current_time(session, cid)[0] == day + 40
        with pytest.raises(ConflictError, match="nothing on the bench"):
            go_on(session, cid)


def test_a_day_covers_what_ten_gold_buys(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, trades=["woodcarver"])
        day, _ = current_time(session, cid)
        make(session, cid, "arrows", 5)
        assert "arrows (100)" in _pack(session, hero) and current_time(session, cid)[0] == day + 1


def test_friends_who_know_the_trade_share_the_days(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, trades=["smith"], alone=False)
        friend = Character(
            campaign_id=cid, name="Brann", ancestry="Dwarf", character_class="Fighter", backstory="",
            role="companion", max_hp=10, current_hp=10, resources_json=json.dumps({"trades": ["smith"]}),
        )  # fmt: skip
        session.add(friend)
        session.commit()
        work = crafting.work_for(hero, [hero, friend], "chain mail")
        assert work and work.days == 4


def test_potions_take_the_kit_and_no_check(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, background="hermit")
        day, _ = current_time(session, cid)
        make(session, cid, "healing potion", 3)
        assert "healing potion (3)" in _pack(session, hero) and "925 gp" in _pack(session, hero)
        assert current_time(session, cid)[0] == day + 3


def test_a_wizard_writes_down_what_is_ready(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Wizard", background="sage", level=5,
                          prepared=["magic_missile", "fireball"])  # fmt: skip
        shown = {one["item"]: one for one in bench(session, cid)["can_make"]}
        assert shown["scroll of magic missile"]["days"] == 1
        assert (
            shown["scroll of fireball"]["cost"] == "150 gp"
            and shown["scroll of fireball"]["days"] == 5
        )
        make(session, cid, "scroll of fireball")
        assert "scroll of fireball" in _pack(session, hero)
        with pytest.raises(ValidationError, match="Nobody here knows"):
            make(session, cid, "scroll of wish")


def test_you_make_only_what_you_know_and_can_pay_for(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session, gold=3)
        with pytest.raises(ValidationError, match="Nobody here knows"):
            make(session, cid, "longsword")
        assert {one["item"] for one in bench(session, cid)["can_make"]} == {
            "barrel", "chest", "club", "greatclub", "ladder", "pole", "portable ram", "quarterstaff", "torch",
        }  # fmt: skip
    with Session(engine) as session:
        cid, _hero_ = _hero(session, gold=3, trades=["smith"])
        with pytest.raises(ConflictError, match="purse holds less"):
            make(session, cid, "longsword")


def test_an_artisan_names_a_trade_of_their_own(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, background="guild_artisan", feats=["crafter"])
        assert bench(session, cid)["to_pick"] == 4
        assert pick_trade(session, cid, "weaver")["trades"] == ["Weaver's tools"]
        with pytest.raises(ValidationError):
            pick_trade(session, cid, "herbalism")
        for one in ("smith", "cook", "tinker"):
            pick_trade(session, cid, one)
        with pytest.raises(ConflictError, match="no trade left"):
            pick_trade(session, cid, "brewer")


def test_a_new_trade_takes_weeks(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, background="noble")
        day, _ = current_time(session, cid)
        assert bench(session, cid)["lessons"][0]["weeks"] == 8  # ten, less 2 for Intelligence
        assert "4 weeks to go" in learn(session, cid, "smith", 4)["note"]
        with pytest.raises(ConflictError, match="First finish"):
            learn(session, cid, "cook", 1)
        assert "has learned a trade: smith's tools" in learn(session, cid, "smith", 4)["note"]
        assert trades(hero) == ["smith"] and _pack(session, hero) == ["800 gp"]
        assert current_time(session, cid)[0] == day + 56 and bench(session, cid)["learning"] is None


@pytest.mark.parametrize(
    ("move", "makes"),
    [
        ("I spend the day carving arrows.", "arrows (20)"),
        ("I spend two days making 40 arrows.", "arrows (40)"),
        ("I craft a shortbow in the workshop.", "shortbow"),
        ("Could I craft a shortbow here in a day?", ""),
        ("I ask how long crafting a shortbow takes.", ""),
        ("I make a longsword in the forge.", ""),  # not a woodcarver's work
        ("I make a run for it.", ""),
    ],
)
def test_saying_it_is_doing_it(engine, move: str, makes: str) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, trades=["woodcarver"])
        context = prepare_action(session, campaign_id=cid, idempotency_key="m", action=move).context
        pack = _pack(session, hero)
        told = build_dm_prompt(context, move, [])[1]
        assert (makes in pack) if makes else (pack == ["1000 gp"])
        assert ("The move is work" in told) == bool(makes)


def test_not_out_in_the_woods(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, trades=["woodcarver"], place="Wolf-haunted forest")
        with pytest.raises(ConflictError, match="safe place"):
            make(session, cid, "arrows")
        session.rollback()
        assert _pack(session, hero) == ["1000 gp"]


@pytest.mark.parametrize("move, what", [
    ("I spend a week at The Black Swan Brewery with Marget Stout and learn how to brew beer.", ("brewer", 1)),
    ("I take lessons at the smithy for two weeks.", ("smith", 2)),
    ("Old Hanna teaches me about herbs, and I stay for a week.", ("herbalism", 1)),
    ("I spend the next week learning to cook from Hob Larder.", ("cook", 1)),
    ("I spend a week learning to swim.", ("", 0)),
    ("I spend a day learning how to brew beer.", ("", 0)),
    ("Could I learn to brew beer in a week?", ("", 0)),
    ("I spend a week working in the brewery.", ("", 0)),
])  # fmt: skip
def test_a_move_can_be_lessons(move: str, what: tuple[str, int]) -> None:
    assert crafting.lessons_in(move) == what


def test_a_week_with_the_brewer_is_a_week_of_lessons(engine) -> None:
    move = "I spend a week at the brewery and learn how to brew beer."
    with Session(engine) as session:
        cid, hero = _hero(session, gold=100, place="Market square")
        day, _ = current_time(session, cid)
        ready = prepare_action(session, campaign_id=cid, idempotency_key="beer", action=move)
        assert current_time(session, cid) == (day + 7, "morning")
        assert _pack(session, hero) == ["75 gp"]
        assert bench(session, cid)["learning"]
        told = build_dm_prompt(ready.context, move, [])[1]
        assert "lessons" in told and "7 weeks to go" in told
        # The last coin is spent, so the next week is honest work at the brewer's instead.
        hero.inventory_json = json.dumps(["3 gp"])
        session.add(hero)
        session.commit()
        assert not crafting.learn_in_words(session, cid, move)
