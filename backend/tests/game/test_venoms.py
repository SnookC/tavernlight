"""The poisons of the 2024 book: who sells them, what they do in a fight and in a cup of wine."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant, Turn, WorldState
from dndllm26.game import combat, venoms
from dndllm26.game.combat import _finish_victory, start_encounter
from dndllm26.game.market import market_view, stocked
from dndllm26.game.spell_states import conditions_of, sheet_of
from dndllm26.game.traders import PLACES
from dndllm26.game.venoms import (
    GIVES,
    VENOMS,
    dead_and_venomous,
    fumes,
    harvest_ahead,
    harvesting,
    settle_harvest,
    takes_hold,
    used_in_words,
)
from tests.game.test_bonus_actions import _act
from tests.game.test_crafting import _hero, _pack
from tests.game.test_harm import Dice
from tests.game.test_magic_in_fights import actions, begin, foe


def test_the_fourteen_are_the_books() -> None:
    assert len(VENOMS) == 14
    assert (VENOMS["wyvern poison"].dc, VENOMS["wyvern poison"].dice) == (14, "7d6")
    assert VENOMS["purple worm poison"].gold == 2000 and VENOMS["truth serum"].dc == 11
    assert set(GIVES.values()) <= set(VENOMS) and stocked("serpent venom")[1] == 20_000


def _fight(session: Session, *pack: str, enemy: str = "ogre", weapon: str = "rapier"):
    encounter, who = begin(session, [enemy], weapon, klass="Rogue", level=5)
    who.inventory_json = json.dumps([weapon, *pack])
    session.add(who)
    session.commit()
    return encounter, who


def test_a_poisoned_blade(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "enemy_target", lambda *_a, **_k: None)
    with Session(engine) as session:
        encounter, who = _fight(session, "wyvern poison (2)", "malice")
        legal = actions(session, encounter)
        assert legal["coat_wyvern_poison"]["label"] == "Poison the Blade: Wyvern poison"
        assert legal["coat_wyvern_poison"]["bonus"] is True and "blow_malice" in legal
        lines = _act(session, encounter, "coat_wyvern_poison", "one")
        assert "coats the blade with wyvern poison" in " ".join(lines)
        assert "wyvern poison" in _pack(session, who) and "malice" in _pack(session, who)
        legal = actions(session, encounter)
        assert "coat_wyvern_poison" not in legal and "blow_malice" in legal
        ogre = foe(session, encounter)
        lines = _act(session, encounter, "weapon_attack", "two", target_id=ogre.id, total=25)
        assert "Wyvern poison, Constitution save" in " ".join(lines)
        me = session.exec(select(Combatant).where(Combatant.side == "party")).one()
        session.refresh(me)
        assert "venom" not in sheet_of(me) and "coated" not in conditions_of(me)


def test_a_powder_in_the_face(engine, monkeypatch) -> None:
    monkeypatch.setattr(combat, "enemy_target", lambda *_a, **_k: None)
    with Session(engine) as session:
        encounter, who = _fight(session, "malice")
        lines = _act(session, encounter, "blow_malice", "one", target_id=foe(session, encounter).id)
        assert "Malice, Constitution save" in " ".join(lines) and _pack(session, who) == ["rapier"]


def test_what_a_failed_save_does(engine) -> None:
    with Session(engine) as session:
        encounter, _who = _fight(session)
        ogre = foe(session, encounter)
        events: list[str] = []
        assert takes_hold(VENOMS["wyvern poison"], ogre, events, Dice(1, *[4] * 7)) == 28
        assert takes_hold(VENOMS["wyvern poison"], ogre, events, Dice(20, *[4] * 7)) == 14
        assert takes_hold(VENOMS["spider's sting"], ogre, events, Dice(1)) == 0
        assert {"poisoned", "sleeping"} <= conditions_of(ogre)
        takes_hold(VENOMS["malice"], ogre, events, Dice(2))
        assert "blinded" in conditions_of(ogre)
        takes_hold(VENOMS["burnt othur fumes"], ogre, events, Dice(2, 1, 1, 1))
        hp = ogre.current_hp
        assert not fumes(ogre, events, Dice(1, 6)) and ogre.current_hp == hp - 6
        for _ in range(3):
            fumes(ogre, events, Dice(20))
        assert "fumes" not in sheet_of(ogre) and "breathes freely" in events[-1]


def test_the_dead_dont_mind(engine) -> None:
    with Session(engine) as session:
        encounter, _who = _fight(session, enemy="skeleton")
        events: list[str] = []
        assert takes_hold(VENOMS["wyvern poison"], foe(session, encounter), events) == 0
        assert events == ["Wyvern poison does nothing to Skeleton."]


@pytest.mark.parametrize(
    ("klass", "place", "sold"),
    [
        ("Rogue", "The Mortar and Pestle, apothecary", True),
        ("Paladin", "The Mortar and Pestle, apothecary", False),
        ("Paladin", "The black market", True),
        ("Rogue", "The smithy", False),
    ],
)
def test_who_gets_to_see_them(engine, klass: str, place: str, sold: bool) -> None:
    assert PLACES
    with Session(engine) as session:
        cid, _hero_ = _hero(session, klass=klass)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = place
        session.add(state)
        session.commit()
        view = market_view(session, cid)
        assert view["open"]
        assert any(one["shelf"] == "Poisons" for one in view["stock"]) is sold
        if sold:
            assert "DC 11: 3d6 poison damage" in view["notes"]["serpent venom"]


@pytest.mark.parametrize(
    ("said", "used"),
    [
        ("I slip the truth serum into his wine.", True),
        ("While he laughs I pour truth serum in the cup.", True),
        ("I ask the apothecary about truth serum.", False),
        ("What does truth serum do?", False),
        ("I sip my wine.", False),
    ],
)
def test_in_his_wine(engine, said: str, used: bool) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Rogue")
        hero.inventory_json = json.dumps(["dagger", "truth serum"])
        session.add(hero)
        session.commit()
        line = used_in_words(session, cid, said)
        session.commit()
        assert bool(line) is used
        assert ("truth serum" in _pack(session, hero)) is not used
        if used:
            assert "Constitution save" in line and "against DC 11" in line


def test_nothing_in_the_pack(engine) -> None:
    with Session(engine) as session:
        cid, _hero_ = _hero(session, klass="Rogue")
        assert "Nobody in the party has any" in used_in_words(
            session, cid, "I slip truth serum into his wine."
        )


def test_milking_a_wyvern(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Rogue", level=8)
        hero.inventory_json = json.dumps(["dagger"])
        encounter = start_encounter(session, cid, ("wyvern",))
        for one in session.exec(select(Combatant).where(Combatant.side == "enemy")):
            one.current_hp, one.defeated = 0, True
            session.add(one)
        _finish_victory(session, encounter, [])
        session.commit()
        assert dead_and_venomous(session, cid)[1] == "wyvern"
        move = "I carefully harvest the venom from the wyvern's stinger."
        assert "poisoner's kit" in harvest_ahead(session, cid, move) and not harvesting(
            session, cid
        )
        hero.inventory_json = json.dumps(["dagger", "poisoner's kit"])
        session.add(hero)
        session.commit()
        assert (
            harvest_ahead(session, cid, move) == "" and harvesting(session, cid) == "wyvern poison"
        )
        kept, line = settle_harvest(session, cid, ["vial of venom", "a scale"], "success", 2)
        session.commit()
        assert kept == ["a scale"] and "has a dose of wyvern poison" in line
        assert "wyvern poison" in _pack(session, hero)
        assert harvest_ahead(session, cid, move) == "" and not harvesting(session, cid)


def test_a_clumsy_hand(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Rogue", level=8)
        hero.inventory_json = json.dumps(["poisoner's kit"])
        encounter = start_encounter(session, cid, ("giant_spider",))
        for one in session.exec(select(Combatant).where(Combatant.side == "enemy")):
            one.current_hp, one.defeated = 0, True
            session.add(one)
        _finish_victory(session, encounter, [])
        session.commit()
        harvest_ahead(session, cid, "I milk the spider for its poison.")
        before = hero.current_hp
        _kept, line = settle_harvest(session, cid, [], "failure", -7)
        assert "straight" not in line and hero.current_hp < before and "poison damage" in line
        assert not session.exec(select(Turn).where(Turn.content == line)).all()
        assert venoms.harvesting(session, cid) == ""
