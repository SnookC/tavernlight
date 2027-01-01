"""Hunting a beast that has a name: the board, the asking, the trail, the ground, the fight, and after."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game import combat
from dndllm26.game.combat import ENEMIES, ENEMY_COSTS, check_morale
from dndllm26.game.hunts import run
from dndllm26.game.hunts.beasts import BEAST, BEASTS, EDGES
from dndllm26.game.journeys import travel
from dndllm26.game.journeys.lands import LAND
from dndllm26.game.progression import in_the_wild
from tests.game.test_journeys import out as on_the_road


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


class Dice:
    """d20s as told; everything else in the middle."""

    def __init__(self, twenty: int = 20) -> None:
        self.twenty = twenty

    def randint(self, low: int, high: int) -> int:
        return self.twenty if high == 20 else (low + high) // 2


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    monkeypatch.setattr("dndllm26.game.clock.weather_for", lambda *_: "overcast")


def lodge(session: Session, level: int = 3) -> int:
    """Two of them, in an inn, with bread for a month."""
    return on_the_road(session, "", level=level, food=120)


def after(session: Session, key: str = "nobody", level: int = 3) -> int:
    cid = lodge(session, level)
    run.take(session, cid, key)
    return cid


def on_the_ground(session: Session, key: str = "nobody", *known: str, ready: tuple[str, ...] = ()) -> int:  # fmt: skip
    cid = after(session, key)
    run.set_out(session, cid)
    state = run.read(session, cid)
    state["hunt"] |= {"stage": "ground", "near": 3, "ready": [[one, True] for one in ready]}
    state["known"] = {key: list(known)}
    run._put(session, cid, state)
    session.commit()
    return cid


def foe(session: Session, cid: int) -> Combatant:
    fight = session.get(Encounter, run.latest(session, cid, run.STATE)["hunt"]["fight"])
    assert fight is not None
    return next(
        one
        for one in session.exec(select(Combatant).where(Combatant.encounter_id == fight.id))
        if one.side == "enemy"
    )


def test_the_beasts_are_whole() -> None:
    assert len({one.key for one in BEASTS}) == len(BEASTS) == 19
    for one in BEASTS:
        assert one.kind in ENEMIES and one.kind in ENEMY_COSTS, one.key
        assert one.land in LAND and one.edge in EDGES, one.key
        assert len(one.signs) == 3 and all(one.signs), one.key
        for text in (one.minds, one.eats, one.sleeps, one.what, one.trophy):
            assert text and not text.endswith("."), (one.key, text)
        assert one.told.endswith((".", "]")) and one.end.endswith("."), one.key


def test_the_board_goes_by_the_party(session) -> None:
    cid = lodge(session)
    board = run.view(session, cid)["board"]
    assert len(board) == 5 and {"nobody", "bishop"} <= {one["key"] for one in board}
    assert next(one for one in board if one["key"] == "nobody")["pay"] > 0
    with pytest.raises(ValidationError, match="on the board"):
        run.take(session, cid, "harvest")


def test_what_can_be_asked_in_town(session) -> None:
    cid = after(session)
    with pytest.raises(ConflictError, match="One at a time"):
        run.take(session, cid, "bishop")
    said = run.ask(session, cid, "minds", Dice(20))
    assert "Arcana" in said and "hooted back" in said
    assert "cousin" in run.ask(session, cid, "eats", Dice(1))
    with pytest.raises(ConflictError, match="Sleep on it"):
        run.ask(session, cid, "eats", Dice(20))
    card = run.view(session, cid)["hunt"]
    assert card["rid"] and [one["text"] != "" for one in card["known"]] == [False, True, False]
    assert "won't be met in town" in run.line_for(session, cid)


def test_the_trail_leads_there(session) -> None:
    cid = after(session)
    run.set_out(session, cid)
    assert in_the_wild(session, cid) and travel.afoot(session, cid)
    assert "Old Nobody-Home" in travel.place_out_there(session, cid)
    with pytest.raises(ValidationError):
        run.step(session, cid, "lair", Dice())  # nobody knows where that is yet
    run.step(session, cid, "track", Dice(20))
    said = run.step(session, cid, "track", Dice(20))
    assert "it hasn't found you" in said
    hunt = run.read(session, cid)["hunt"]
    assert hunt["stage"] == "ground" and hunt["days"] == 2 and hunt["wary"] == 0


def test_a_beast_that_knows_comes_by_night(session) -> None:
    cid = after(session)
    run.set_out(session, cid)
    run.step(session, cid, "track", Dice(1))
    assert run.read(session, cid)["hunt"]["wary"] == 1
    said = run.step(session, cid, "water", Dice(1))
    assert "following you for some time" in said
    assert run.read(session, cid)["hunt"]["fight"]
    assert foe(session, cid).name == "Old Nobody-Home"


def test_a_look_from_above_teaches_something(session) -> None:
    cid = after(session)
    run.set_out(session, cid)
    said = run.step(session, cid, "height", Dice(20))
    assert "honey, bread" in said and run._known(run.read(session, cid), "nobody") == ["eats"]


def test_the_ground_is_made_ready(session) -> None:
    cid = on_the_ground(session, "nobody")
    with pytest.raises(ConflictError, match="what it eats"):
        run.make_ready(session, cid, "bane", Dice(20))
    run.make_ready(session, cid, "pit", Dice(20))
    run.make_ready(session, cid, "net", Dice(1))
    run.make_ready(session, cid, "wind", Dice(20))
    with pytest.raises(ConflictError):
        run.make_ready(session, cid, "way", Dice(20))
    ready = run.view(session, cid)["hunt"]["ready"]
    assert [(one["key"], one["made"]) for one in ready] == [("pit", True), ("net", False), ("wind", True)]  # fmt: skip


def test_what_was_made_ready_counts(session) -> None:
    cid = on_the_ground(session, "nobody", "eats", ready=("pit", "net", "bane"))
    run.begin(session, cid)
    beast = foe(session, cid)
    book = ENEMIES["owlbear"]
    assert beast.current_hp < beast.max_hp and beast.max_hp >= book["hp"]
    assert beast.attack_bonus == book["attack"] + 1, "swift, and nobody knows how to rid it of that"
    states = json.loads(beast.conditions_json)
    assert "restrained" in states or "poisoned" in states  # it may have torn loose already


def test_who_knows_what_it_minds_is_rid_of_its_edge(session) -> None:
    cid = on_the_ground(session, "bishop", "minds")
    run.begin(session, cid)
    assert foe(session, cid).armor_class == ENEMIES["giant_boar"]["ac"]
    cid = on_the_ground(session, "bishop")
    run.begin(session, cid)
    assert foe(session, cid).armor_class == ENEMIES["giant_boar"]["ac"] + 3


def _wound(session: Session, cid: int, share: float) -> tuple[Encounter, list[str]]:
    beast = foe(session, cid)
    beast.current_hp = max(1, int(beast.max_hp * share))
    beast.conditions_json = "[]"
    session.add(beast)
    session.commit()
    fight = session.get(Encounter, beast.encounter_id)
    assert fight is not None
    events: list[str] = []
    check_morale(session, fight, events)
    session.commit()
    return fight, events


def test_at_half_its_strength_it_goes_home(session) -> None:
    cid = on_the_ground(session, "nobody")
    run.begin(session, cid)
    fight, events = _wound(session, cid, 0.4)
    assert fight.status == "victory" and any("breaks away" in one for one in events)
    hunt = run.read(session, cid)["hunt"]
    assert hunt["stage"] == "wounded" and 0.2 < hunt["left"] < 0.5
    from dndllm26.game import nemesis

    assert nemesis.current(session, cid) is None
    before = hunt["left"]
    assert "breathing" in run.follow(session, cid, "now", Dice(20))
    run.begin(session, cid)
    beast = foe(session, cid)
    assert abs(beast.current_hp / beast.max_hp - before) < 0.1
    fight, events = _wound(session, cid, 0.1)
    assert fight.status == "active", "cornered, it stays"


def test_a_blocked_way_home_keeps_it_there(session) -> None:
    cid = on_the_ground(session, "nobody", "sleeps", ready=("way",))
    run.begin(session, cid)
    fight, _events = _wound(session, cid, 0.4)
    assert fight.status == "active"


def test_the_morning_heals_both(session) -> None:
    cid = on_the_ground(session, "nobody")
    state = run.read(session, cid)
    state["hunt"] |= {"stage": "wounded", "left": 0.4}
    run._put(session, cid, state)
    said = run.follow(session, cid, "morning", Dice(1))
    assert "stops at a stream" in said
    hunt = run.read(session, cid)["hunt"]
    assert hunt["stage"] == "wounded" and hunt["left"] == pytest.approx(0.75)


def _beaten(session: Session, cid: int) -> None:
    beast = foe(session, cid)
    fight = session.get(Encounter, beast.encounter_id)
    assert fight is not None
    beast.current_hp, beast.defeated, fight.status = 0, True, "victory"
    session.add(beast)
    session.add(fight)
    session.commit()


@pytest.mark.parametrize("how", ["smith", "sell", "leave"])
def test_what_becomes_of_it(session, how) -> None:
    cid = on_the_ground(session, "nobody")
    home = run.read(session, cid)["hunt"]["home"]
    run.begin(session, cid)
    _beaten(session, cid)
    card = run.view(session, cid)["hunt"]
    assert card["stage"] == "won" and [one["what"] for one in card["choices"]] == ["smith", "sell", "leave"]  # fmt: skip
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
    before = travel._purse(hero)
    said = run.finish(session, cid, how)
    session.refresh(hero)
    pay = card["pay"]
    assert travel._purse(hero) == before + pay + (int(pay * 1.5) // 5 * 5 if how == "sell" else 0)
    assert "door knocker" in hero.inventory_json and home in said
    assert not travel.afoot(session, cid) and travel._where(session, cid) == home
    assert "Old Nobody-Home" in run.told_of(session, cid)
    assert run.hunted(session, cid) == {"beasts": 1, "left": int(how == "leave"), "greatest": 5}
    assert "nobody" not in {one["key"] for one in run.view(session, cid)["board"]}


def test_a_lost_fight_is_not_the_end_of_it(session) -> None:
    cid = on_the_ground(session, "nobody")
    run.begin(session, cid)
    beast = foe(session, cid)
    fight = session.get(Encounter, beast.encounter_id)
    assert fight is not None
    fight.status = "fled"
    session.add(fight)
    session.commit()
    hunt = run.read(session, cid)["hunt"]
    assert hunt["stage"] == "trail" and hunt["near"] == 1 and hunt["wary"] == 3


def test_giving_up(session) -> None:
    cid = after(session)
    run.set_out(session, cid)
    assert "still out there" in run.give_up(session, cid)
    assert not travel.afoot(session, cid)
    assert run.view(session, cid)["hunt"] is None


def test_the_storyteller_is_told(session) -> None:
    cid = after(session)
    run.set_out(session, cid)
    line = run.line_for(session, cid)
    assert "haven't seen it yet" in line and "Only the game says" in line


def test_home_by_evening_though_they_slept_this_morning(session) -> None:
    cid = on_the_ground(session, "nobody")
    run.make_ready(session, cid, "rest")
    run.begin(session, cid)
    _beaten(session, cid)
    assert "they pay you" in run.finish(session, cid, "leave")


def test_the_board_says_what_is_beyond_them(session) -> None:
    levels = 10
    assert run._match(BEAST["nobody"], levels) == "fair"
    assert run._match(BEAST["nine"], levels) == "beyond"
    assert run._match(BEAST["toll"], levels) == "hard"
    assert run._match(BEAST["nobody"], 30) == "easy"
