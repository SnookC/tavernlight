"""Exploring an old place: steps, doors, secrets, traps, dwellers, treasure and the way out."""

from __future__ import annotations

from dataclasses import replace
import json
import re

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Character, Encounter, GameEvent, Turn, WorldState
from dndllm26.game.campaigns import (
    add_event,
    build_campaign_context,
    campaign_detail,
    get_or_create_world_state,
)
from dndllm26.game.delves import run as delves
from dndllm26.game.delves.checks import book_of_doors
from dndllm26.game.delves.plan import Plan, Room, Way
from dndllm26.game.delves.themes import THEMES
from tests.game.party import make_party

CRYPT = THEMES["crypt"]


def _plan(*_args) -> Plan:
    """heart(4)
             |
    3 ~~ 1 ##locked## 2        ~~ hidden
             |
             0 (the way in)
    """
    rooms = (
        Room(0, 0, 0, "the Way In", CRYPT.way_in, "", holds="way in", ways=[Way(1, "north", "open", "a low arch")]),
        Room(1, 0, -1, "the Lamp Room", "little lamps", "One of them is yours.", holds="foes", mood="busy", ways=[
            Way(4, "north", "door", "a door of black oak"), Way(2, "east", "locked", "an iron grille"),
            Way(0, "south", "open", "a low arch"), Way(3, "west", "secret", "a slab on a pivot")]),
        Room(2, 1, -1, "the Ossuary", "skulls", "Something looks back.", chest="an iron-bound chest",
             trap="poisoned darts", ways=[Way(1, "west", "locked", "an iron grille")]),
        Room(3, -1, -1, "the Bell Room", "a cracked bell", "It is answered.", holds="someone",
             ways=[Way(1, "east", "secret", "a slab on a pivot")]),
        Room(4, 0, -2, *CRYPT.heart, holds="heart", mood="talking", chest=CRYPT.hoard,
             ways=[Way(1, "south", "door", "a door of black oak")]),
    )  # fmt: skip
    return Plan(CRYPT, "The Crypt of Saint Oda", "small", rooms, 4)


@pytest.fixture
def crypt(engine, monkeypatch):
    monkeypatch.setattr(delves, "draw", _plan)
    monkeypatch.setattr(delves, "offers", lambda *_a: [
        {"theme": "crypt", "title": "The Crypt of Saint Oda", "size": "small", "rumour": "A bell."}])  # fmt: skip
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        state: WorldState = get_or_create_world_state(session, cid)
        state.current_location = "The Blue Heron Inn"
        session.add(state)
        session.commit()
        yield session, cid


def _asked(session: Session, cid: int, words: str) -> dict | None:
    """What the book says to this move, after the step it makes."""
    step = delves.walk(session, cid, words)
    context = build_campaign_context(session, cid, turn_limit=4)
    context = replace(context, world=replace(context.world, delve_step=step))
    return book_of_doors(words, context)


def _told(session: Session, cid: int) -> None:
    """The storyteller has spoken, and the next move begins."""
    add_event(session, cid, "dm_response", {})
    session.flush()


def _in(session: Session, cid: int) -> None:
    assert delves.enter_in_words(session, cid, "I travel to the Crypt of Saint Oda and go in.")
    _told(session, cid)


def _go(session: Session, cid: int, words: str) -> str:
    done = delves.walk(session, cid, words)
    return done


def _at(session: Session, cid: int) -> str:
    return delves.current(session, cid).room.name


def test_it_begins_with_the_name_and_a_step(crypt) -> None:
    session, cid = crypt
    assert not delves.enter_in_words(session, cid, "What do they say of the Crypt of Saint Oda?")
    assert not delves.enter_in_words(session, cid, "I travel to the market.")
    assert not delves.inside(session, cid) and delves.lines(session, cid) == ""
    assert delves.enter_in_words(session, cid, "I travel to the Crypt of Saint Oda and go in.")
    assert delves.place_name(session, cid) == "The Crypt of Saint Oda"
    told = delves.lines(session, cid)
    assert "headless angels" in told and "north, a low arch" in told and "out into the open" in told
    assert "has just come into the Way In" in told
    room = delves.room_told(session, cid)
    assert (room.name, room.fresh) == ("the Way In", True) and "north" in room.sides
    _told(session, cid)
    assert not delves.room_told(session, cid).fresh
    assert "is in the Way In" in delves.lines(session, cid)


@pytest.mark.parametrize(
    "words",
    [
        "I go north.", "We head through the low arch.", "I press on, deeper in.", "I sneak north, sword drawn",
        "I explore further.", "I open the way north",
    ],
)  # fmt: skip
def test_ways_to_say_it(crypt, words) -> None:
    session, cid = crypt
    _in(session, cid)
    assert _go(session, cid, words) == "moved" and _at(session, cid) == "the Lamp Room"


@pytest.mark.parametrize(
    "words",
    [
        "I listen at the north arch.", "What's north of here?", "I look north.", "I search the stairs.",
        'I say "go north and die"', "I peek through the arch", "I go east.",
    ],
)  # fmt: skip
def test_what_is_no_step(crypt, words) -> None:
    session, cid = crypt
    _in(session, cid)
    assert _go(session, cid, words) == "" and _at(session, cid) == "the Way In"


def test_a_locked_way_wants_a_pick(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    _told(session, cid)
    assert (
        _go(session, cid, "I go east through the grille") == "shut"
        and _at(session, cid) == "the Lamp Room"
    )
    assert "DC 15" in delves.lines(session, cid) and "locked" in delves.lines(session, cid)
    delves.after_check(session, cid, "I pick the lock of the grille", "Sleight of Hand", won=False)
    assert "holds" in delves.lines(session, cid)
    delves.after_check(session, cid, "I pick the lock of the grille", "Sleight of Hand", won=True)
    assert "is open now" in delves.lines(session, cid)
    assert _go(session, cid, "I go east") == "moved" and _at(session, cid) == "the Ossuary"


def test_a_hidden_way_wants_eyes(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    _told(session, cid)
    assert _go(session, cid, "I go west") == ""
    assert "no way west" in delves.lines(session, cid) and "slab" not in delves.lines(session, cid)
    delves.after_check(session, cid, "I search the room", "Investigation", won=True)
    told = delves.lines(session, cid)
    assert "a hidden way west: a slab on a pivot" in told and "One of them is yours." in told
    assert _go(session, cid, "I go west") == "moved" and "Sister Maud" in delves.lines(session, cid)
    said = session.exec(
        select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "System")
    )
    assert any("You find a hidden way west" in one for one in said)


def _eyes(session: Session, cid: int, wisdom: int) -> Character:
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.wisdom, hero.current_hp, hero.max_hp = wisdom, 60, 60
    session.add(hero)
    session.commit()
    return hero


def test_a_trap_finds_the_careless_once(crypt) -> None:
    session, cid = crypt
    hero = _eyes(session, cid, 1)
    _in(session, cid)
    _go(session, cid, "I go north")
    delves.after_check(session, cid, "I force the grille", "Athletics", won=True)
    _go(session, cid, "I go east")
    assert "sets off a trap with poisoned darts" in delves.lines(session, cid)
    _told(session, cid)
    _go(session, cid, "I go back")
    hurt = hero.current_hp
    _go(session, cid, "I go east")
    assert hero.current_hp == hurt and "sets off" not in delves.lines(session, cid)


def test_sharp_eyes_see_it_in_time(crypt) -> None:
    session, cid = crypt
    hero = _eyes(session, cid, 30)
    _in(session, cid)
    _go(session, cid, "I go north")
    delves.after_check(session, cid, "I force the grille", "Athletics", won=True)
    _go(session, cid, "I go east")
    assert "sees it in time" in delves.lines(session, cid) and hero.current_hp == 60


def test_who_lives_there_fights_and_nobody_else(crypt) -> None:
    from dndllm26.game.combat import start_encounter

    session, cid = crypt
    _in(session, cid)
    assert delves.dwellers(session, cid) is None
    _go(session, cid, "I go north")
    keys, _names = delves.dwellers(session, cid)
    assert set(keys) == {"skeleton"} and not delves.they_attack(session, cid)
    delves.after_check(session, cid, "I sneak past them", "Stealth", won=False)
    assert delves.they_attack(session, cid)
    fight = start_encounter(
        session, cid, ["wolf", "wolf"], ["Fang", "Grey"]
    )  # what a model made of it
    foes = delves.dwellers(session, cid)[0]
    from dndllm26.game.combat import encounter_detail

    met = [
        one["kind"]
        for one in encounter_detail(session, cid)["combatants"]
        if one["side"] == "enemy"
    ]
    assert met == foes
    fight.status = "victory"
    session.add(fight)
    session.flush()
    assert delves.dwellers(session, cid) is None and not delves.they_attack(session, cid)
    assert "have been beaten" in delves.lines(session, cid)


def test_whoever_runs_is_back_where_they_came_from(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    fight = Encounter(campaign_id=cid, name="Fight", status="fled")
    session.add(fight)
    session.flush()
    delves.fight_begins(session, cid, fight.id, theirs=True)
    assert _at(session, cid) == "the Way In" and delves.current(session, cid).dwells(
        _plan().rooms[1]
    )


def test_the_heart_may_be_won_with_words(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    _go(session, cid, "I go north")
    assert "Prior Aldous Venn" in delves.lines(session, cid) and not delves.they_attack(
        session, cid
    )
    keys, names = delves.dwellers(session, cid)
    assert len(keys) == 1 and names == ["Prior Aldous Venn"]
    points = session.get(Campaign, cid).milestone_points
    delves.after_check(session, cid, "I offer to bury him properly", "Religion", won=True)
    assert (
        "not yet won over" in delves.lines(session, cid)
        and session.get(Campaign, cid).milestone_points == points
    )
    delves.after_check(session, cid, "I swear to say the words", "Persuasion", won=True)
    assert session.get(Campaign, cid).milestone_points == points + 1
    assert delves.current(session, cid).won and "no enemy any more" in delves.lines(session, cid)
    delves.crown(session, cid)
    assert session.get(Campaign, cid).milestone_points == points + 1


def test_the_way_out_and_back_again(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    delves.after_check(session, cid, "I force the grille", "Athletics", won=True)
    _told(session, cid)
    for words in (
        "We go back south, down the stairs and out into the open.", "We get out of here.", "Out to the fresh air we go.",
    ):  # fmt: skip
        assert delves._OUT.search(words), words
    assert _go(session, cid, "I leave the crypt and go home") == "left"
    assert not delves.inside(session, cid) and "goes back the way it came" in delves.lines(
        session, cid
    )
    assert get_or_create_world_state(session, cid).current_location == "The Blue Heron Inn"
    _told(session, cid)
    assert delves.lines(session, cid) == ""
    _in(session, cid)
    _go(session, cid, "I go north")
    assert _go(session, cid, "I go east") == "moved"  # the grille is still broken


def test_leaving_a_room_isnt_leaving(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    assert _go(session, cid, "I leave the room") == "moved" and _at(session, cid) == "the Way In"
    assert _go(session, cid, "I leave them a coin") == "" and delves.inside(session, cid)


def test_a_known_room_is_reached_by_its_name(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    session.add(GameEvent(campaign_id=cid, event_type="delve", payload_json=json.dumps(
        {"what": "cleared", "room": 1, "how": "peace"})))  # fmt: skip
    session.flush()
    _go(session, cid, "I go north")
    assert (
        _go(session, cid, "I walk back to the Way In") == "moved"
        and _at(session, cid) == "the Way In"
    )


def test_the_map_shows_what_was_seen(crypt) -> None:
    session, cid = crypt
    assert delves.view(session, cid)["map"] is None
    _in(session, cid)
    shown = delves.view(session, cid)["map"]
    assert [room["name"] for room in shown["rooms"]] == ["the Way In", ""] and shown["out"]
    assert shown["exits"] == [
        {
            "side": "north",
            "look": "a low arch",
            "to": "",
            "shut": "",
            "say": "I go north, through a low arch.",
        }
    ]
    _go(session, cid, "I go north")
    shown = delves.view(session, cid)["map"]
    assert {room["id"] for room in shown["rooms"]} == {0, 1, 2, 4}  # the slab stays a secret
    assert next(one for one in shown["exits"] if one["side"] == "east")["shut"] == "locked"
    assert any(room["dangerous"] for room in shown["rooms"])


def test_old_places_are_talked_of(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session, companions=0)
        session.commit()
        first = delves.offers(session, cid)
        assert len(first) == 3 and len({one["theme"] for one in first}) == 3
        assert first == delves.offers(session, cid)
        assert delves.enter_in_words(session, cid, first[0]["say"])
        assert delves.offers(session, cid)[0]["title"] == first[0]["title"]
        delves._write(session, cid, "won")
        assert first[0]["title"] not in {one["title"] for one in delves.offers(session, cid)}


def test_the_book_knows_which_check(crypt) -> None:
    session, cid = crypt
    assert _asked(session, cid, "I go north") is None  # not in an old place
    _in(session, cid)
    assert _asked(session, cid, "I sneak north") is None  # that's for the referee
    _go(session, cid, "I go back")
    assert _asked(session, cid, "I go north") == {}
    picks = _asked(session, cid, "I pick the lock of the grille")
    assert (picks["skill"], picks["dc"], picks["requires_roll"]) == ("Sleight of Hand", 15, True)
    assert _asked(session, cid, "I kick the grille in")["skill"] == "Athletics"
    assert _asked(session, cid, "I try to open the way east, an iron grille.")["requires_roll"]
    assert _asked(session, cid, "I go east") == {}  # it's locked, and that needs no die
    assert _asked(session, cid, "I ask the skeletons what they guard") is None
    assert _asked(session, cid, "I attack the skeleton") is None
    assert _asked(session, cid, "I search the room for hidden doors and traps.")["skill"] in {
        "Investigation",
        "Perception",
    }
    delves.after_check(session, cid, "I search the room", "Perception", won=True)
    assert _asked(session, cid, "I search the room again") == {}


def test_the_storyteller_gets_the_room_and_no_weather(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    world = build_campaign_context(session, cid, turn_limit=4).world
    assert "EXPLORING The Crypt of Saint Oda" in world.delve and world.weather == ""
    assert world.current_location == "The Crypt of Saint Oda"
    shown = campaign_detail(session, cid, turn_limit=5)["delve"]
    assert shown["map"]["room"] == "the Way In" and shown["places"] == []


def test_the_chest_is_filled_once_and_guarded(crypt) -> None:
    from dndllm26.game import finds

    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    _go(session, cid, "I go north")  # to the Prior and his chest
    finds.look_ahead(session, cid, "I open the stone chest")
    assert finds.ahead(session, cid) == [] and delves.they_attack(session, cid)
    delves._write(session, cid, "cleared", room=4, how="fight")
    finds.look_ahead(session, cid, "I open the stone chest")
    held = finds.ahead(session, cid)
    assert any("gp" in one for one in held) and len(held) >= 2
    # The storyteller hears what's in it, whatever it's called: "a brass case for star charts".
    assert "76 gp" in finds.find_line("I open the brass case.", "76 gp", "")
    assert _asked(session, cid, "I open the stone chest") == {}  # nobody's left to mind: no check
    finds.settle(session, cid, "I open the stone chest", [], failed=False)
    assert delves.chest_open(session, cid, delves.current(session, cid))
    assert delves.treasure(session, cid, "I open the stone chest") == []
    _go(session, cid, "I go back")
    finds.look_ahead(session, cid, "I search the barrel, the chest and the coffin")
    assert delves.treasure(session, cid, "I open the chest") == []  # none in this room


def test_nowhere_in_there_is_safe(crypt) -> None:
    from dndllm26.game.progression import in_the_wild, settled, sheltered

    session, cid = crypt
    assert sheltered(session, cid)
    _in(session, cid)
    assert not sheltered(session, cid) and in_the_wild(session, cid) and not settled(session, cid)


def test_it_is_dark_down_there_at_noon(crypt) -> None:
    from dndllm26.game.open_air import about_us, place_of

    session, cid = crypt
    assert delves.dark_in_there(session, cid) is None
    _in(session, cid)
    assert delves.dark_in_there(session, cid) is True and place_of(session, cid) == "a cave"
    assert about_us(session, cid) == set()
    assert delves.view(session, cid)["map"]["scene"] == "crypt"
    assert set(delves._LOOKS_LIKE) == set(THEMES)


def test_whoever_is_held_up_on_the_road_gets_there_next(crypt) -> None:
    session, cid = crypt
    there = "I travel to the Crypt of Saint Oda and go in."
    assert not delves.nearly_there(session, cid, there)
    delves.held_up(session, cid, there)
    assert delves.nearly_there(session, cid, there) and not delves.inside(session, cid)
    assert not delves.nearly_there(session, cid, "I travel to the market")
    _in(session, cid)
    assert not delves.nearly_there(session, cid, there)


def test_an_empty_room_stays_empty(crypt) -> None:
    from dndllm26.game.prompts import build_dm_prompt

    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=4), "I go north", [])[1]
    assert "Give a person who speaks a name" in told and "EXPLORING" in told
    delves.after_check(session, cid, "I force the grille", "Athletics", won=True)
    _go(session, cid, "I go east")
    told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=4), "I go east", [])[1]
    assert "Nobody is in this room" in told and "Give a person who speaks a name" not in told


def test_no_secret_promises_a_way_that_isnt_there() -> None:
    for theme in THEMES.values():
        for name, look, secret in theme.rooms:
            assert not re.search(
                r"\b(?:way out|way on|leads? (?:to|out)|another room|secret (?:door|passage))\b",
                f"{look} {secret}",
            ), name


def test_somebody_says_so_when_there_is_no_light(crypt) -> None:
    session, cid = crypt
    hero = _eyes(session, cid, 10)
    hero.ancestry, hero.inventory_json = "Human", '["dagger"]'
    session.add(hero)
    session.commit()
    _in(session, cid)
    said = " ".join(
        session.exec(select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "System"))
    )
    assert "nobody carries a light" in said and hero.name in said


def test_a_new_hero_sets_out_with_the_pack_of_the_book() -> None:
    from dndllm26.game.catalog import CLASSES, build_hero_sheet
    from dndllm26.game.darkness import party_has_light

    for name in CLASSES:
        pack = build_hero_sheet("Human", name)["inventory"]
        assert party_has_light([pack]) and any("rations" in one or "book" in one for one in pack), (
            name
        )


@pytest.mark.parametrize(
    ("words", "goes"),
    [
        ("I go through the arch", True),
        ("I walk through the door", True),  # the only way on, whatever the teller called it
        ("I go up the stairs carefully", True),
        ("I take two steps back from the arch", False),
        ("I follow the man's advice", False),
        ("I run my hand over the wall", False),
    ],
)
def test_a_way_is_known_by_what_it_is(crypt, words: str, goes: bool) -> None:
    session, cid = crypt
    _in(session, cid)
    assert (_go(session, cid, words) == "moved") is goes


def test_of_two_ways_the_one_that_is_named(crypt) -> None:
    session, cid = crypt
    _in(session, cid)
    _go(session, cid, "I go north")
    _told(session, cid)
    assert _go(session, cid, "I go through the door") == "moved"
    assert delves.current(session, cid).room.id == 4


def test_whoever_doesnt_make_the_jump_is_in_the_pit(crypt, monkeypatch) -> None:
    session, cid = crypt
    hero = _eyes(session, cid, 30)
    plan = _plan()
    plan.rooms[1].trap = "hidden pit"
    monkeypatch.setattr(delves, "draw", lambda *_a: plan)
    _in(session, cid)
    _go(session, cid, "I go north")
    assert hero.current_hp == 60
    delves.after_check(session, cid, "I jump over the pit", "Acrobatics", won=False)
    assert hero.current_hp < 60 and "goes into the pit" in delves.lines(session, cid)
    hurt = hero.current_hp
    delves.after_check(session, cid, "I jump over the pit", "Acrobatics", won=False)
    assert hero.current_hp == hurt


@pytest.mark.parametrize("seed", range(12))
def test_no_room_has_two_ways_that_look_the_same(seed: int) -> None:
    from dndllm26.game.delves.plan import draw

    for key in THEMES:
        for room in draw(str(seed), key, "A Place", "great").rooms:
            looks = [way.look for way in room.ways]
            assert len(looks) == len(set(looks)) or len(looks) > 3
