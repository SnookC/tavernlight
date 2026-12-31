"""The traps of the 2024 book: their saves, their dice, and the needle in a chest's lock."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Turn, WorldState
from dndllm26.game import traps
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.clock import current_time
from dndllm26.game.elixirs import hours_pass
from dndllm26.game.finds import trap_told
from dndllm26.game.harm import apply_harm
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.spell_states import sheet_of
from dndllm26.game.traps import TRAPS, band, book_check, book_save, trap_in
from tests.game.test_crafting import _hero
from tests.game.test_finds import _in_the_chamber
from tests.game.test_harm import Dice, _notes, _update

assert sheet_of


@pytest.mark.parametrize(
    ("cause", "name"),
    [
        ("poisoned darts from the wall", "poisoned darts"),
        ("darts out of the wall's holes", "poisoned darts"),
        ("fell into a pit with iron spikes", "spiked pit"),
        ("dropped into a hidden pit", "hidden pit"),
        ("the trapdoor opens under you", "hidden pit"),
        ("the ceiling comes down", "collapsing roof"),
        ("a cave-in", "collapsing roof"),
        ("the statue's fire", "fire-casting statue"),
        ("a rolling boulder", "rolling stone"),
        ("poisoned needle in the lock", "poisoned needle"),
        ("a weighted net", "falling net"),
        ("fell from the wall", ""),
        ("a dart from a goblin's blowgun", ""),
        ("a poisoned dart shot by an assassin", ""),
        ("punched by the bouncer", ""),
    ],
)
def test_the_words_for_a_trap(cause: str, name: str) -> None:
    found = trap_in(cause)
    assert (found.name if found else "") == name


def test_the_books_numbers() -> None:
    assert [band(level) for level in (1, 4, 5, 10, 11, 16, 17, 20)] == [0, 0, 1, 1, 2, 2, 3, 3]
    roof = trap_in("collapsing roof")
    assert roof and [one[0][0] for one in roof.dice] == ["2d10", "4d10", "10d10", "18d10"]
    assert roof.dcs == (13, 15, 17, 19)
    assert len(TRAPS) == 8 and all(len(one.dice) == 4 == len(one.dcs) for one in TRAPS)
    assert book_save("Dodge the falling ceiling", 12) == {"ability": "Dexterity", "dc": 17}
    assert book_save("Shake off the charm", 12) == {}


@pytest.mark.parametrize(
    ("said", "told", "skill", "dc"),
    [
        ("I check the corridor for traps.", "", "Perception", 15),
        (
            "I look for traps.",
            "A net hangs above: a falling net trap, somebody mutters.",
            "Perception",
            11,
        ),
        ("I examine the floor for a trap.", "There may be a hidden pit.", "Investigation", 15),
        ("I disarm it with my thieves' tools.", "", "Sleight of Hand", 15),
        ("I walk on.", "", None, None),
    ],
)
def test_finding_and_disarming(said: str, told: str, skill: str | None, dc: int | None) -> None:
    found = book_check(said, told)
    assert (found.get("skill"), found.get("dc")) == (skill, dc)


def _struck(session: Session, cause: str, *dice: int, level: int = 1, hp: int = 60, saved=None,
            klass: str = "Rogue"):  # fmt: skip
    cid, hero = _hero(session, klass=klass, level=level)
    hero.max_hp = hero.current_hp = hp
    hero.ancestry = "Human"
    hero.dexterity = hero.constitution = 10
    hero.saves_json = json.dumps(["wisdom"])
    session.add(hero)
    session.commit()
    apply_harm(
        session, cid, _update(harm=(f"{hero.name}: 1d4 - {cause}",)), Dice(*dice), saved=saved
    )
    session.commit()
    session.refresh(hero)
    return cid, hero


def test_darts_find_their_mark(engine) -> None:
    with Session(engine) as session:
        cid, hero = _struck(session, "poisoned darts from the wall", 12, 3, 4, 5, 6)
        assert hero.current_hp == 60 - 15
        assert (
            "Dexterity save 12 against DC 13; 3 darts, 1d6 each poison" in _notes(session, cid)[-1]
        )


def test_darts_that_miss(engine) -> None:
    with Session(engine) as session:
        cid, hero = _struck(session, "poisoned darts from the wall", 13)
        assert hero.current_hp == 60 and "twists out of the darts' way" in _notes(session, cid)[-1]


def test_a_save_already_rolled_isnt_rolled_again(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _struck(session, "the collapsing ceiling", 9, 8, saved=True)
        assert hero.current_hp == 60 - 8


def test_evasion_under_the_roof(engine) -> None:
    with Session(engine) as session:
        cid, hero = _struck(session, "the collapsing ceiling", 1, 10, 10, 10, 10, level=7)
        assert hero.current_hp == 60 - 20 and "Evasion" in _notes(session, cid)[-1]


def test_a_spiked_pit_and_a_monks_feet(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _struck(session, "a pit of spikes", 6, 8, 8, klass="Fighter")
        assert hero.current_hp == 60 - 22
    with Session(engine) as session:
        _cid, hero = _struck(session, "a hidden pit", 6, klass="Monk", level=4)
        assert hero.current_hp == 60


def test_a_needles_poison_lasts_an_hour(engine) -> None:
    with Session(engine) as session:
        cid, hero = _struck(session, "a poisoned needle", 5, 7)
        assert hero.current_hp == 53 and "poisoned" in hero.conditions_json
        hours_pass(session, cid)
        assert "poisoned" not in hero.conditions_json


def test_a_net(engine) -> None:
    with Session(engine) as session:
        cid, hero = _struck(session, "a falling net", 5)
        assert hero.current_hp == 60 and "restrained" in hero.conditions_json
        assert "comes down on" in " ".join(_notes(session, cid))


def _move(session: Session, cid: int, move: str):
    return prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)


def test_the_needle_in_the_lock(engine, monkeypatch) -> None:
    monkeypatch.setattr(traps, "in_the_lock", lambda *_a: True)
    monkeypatch.setattr(traps, "TRAP_DICE", Dice(2, *[3] * 10))
    with Session(engine) as session:
        cid, hero = _in_the_chamber(
            session, told="A single iron chest stands in the dust of a hidden vault."
        )
        campaign_detail(session, cid, turn_limit=5)
        session.refresh(hero)
        before = hero.current_hp
        ready = _move(session, cid, "I force the chest open.")
        session.refresh(hero)
        assert hero.current_hp == before - 30
        assert "poisoned needle" in ready.context.world.trap_told
        assert "poisoned needle" in build_dm_prompt(ready.context, "I force the chest open.", [])[1]


def test_a_needle_that_was_looked_for(engine, monkeypatch) -> None:
    monkeypatch.setattr(traps, "in_the_lock", lambda *_a: True)
    with Session(engine) as session:
        cid, hero = _in_the_chamber(
            session, told="A single iron chest stands in the dust of a hidden vault."
        )
        campaign_detail(session, cid, turn_limit=5)
        session.refresh(hero)
        before = hero.current_hp
        session.add(Turn(campaign_id=cid, speaker="Player", content="I check the chest for traps."))
        session.add(
            Turn(
                campaign_id=cid,
                speaker="Roll",
                content="Wisdom (Perception): 1d20 = 19 vs DC 15: success",
            )
        )
        session.commit()
        ready = _move(session, cid, "I open the chest.")
        session.refresh(hero)
        assert hero.current_hp == before and "hits nothing" in ready.context.world.trap_told


@pytest.mark.parametrize(("there", "says"), [(True, "one trap"), (False, "no trap at all")])
def test_looking_a_chest_over(engine, monkeypatch, there: bool, says: str) -> None:
    monkeypatch.setattr(traps, "in_the_lock", lambda *_a: there)
    with Session(engine) as session:
        cid, hero = _in_the_chamber(
            session, told="A single iron chest stands in the dust of a hidden vault."
        )
        campaign_detail(session, cid, turn_limit=5)
        session.refresh(hero)
        before = hero.current_hp
        ready = _move(session, cid, "I search the chest for traps.")
        assert says in ready.context.world.trap_told and not ready.context.world.find_inside
        assert says in trap_told(session, cid)
        session.refresh(hero)
        assert hero.current_hp == before and current_time(session, cid)
        assert session.exec(select(WorldState)).first()
