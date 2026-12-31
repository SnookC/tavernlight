"""Cackle Fever, Sewer Plague and Sight Rot, as the 2024 book has them."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, WorldState
from dndllm26.game import plagues
from dndllm26.game.clock import _set, current_time
from dndllm26.game.combat import lose_turn
from dndllm26.game.exhaustion import exhaustion_level
from dndllm26.game.harm import apply_harm
from dndllm26.game.plagues import (
    after_the_fight,
    expose,
    has,
    in_the_filth,
    laughs,
    ointment,
    showing,
)
from dndllm26.game.progression import rest_party
from dndllm26.game.spell_states import conditions_of
from tests.game.test_crafting import _hero
from tests.game.test_harm import Dice, _notes, _update
from tests.game.test_magic_in_fights import begin


def _ready(session: Session, **more):
    cid, hero = _hero(session, **more)
    hero.ancestry = "Human"
    hero.constitution = 10
    hero.saves_json = json.dumps(["wisdom"])
    session.add(hero)
    session.commit()
    return cid, hero


def _dice(monkeypatch, *rolls: int) -> None:
    monkeypatch.setattr(plagues, "PLAGUE_DICE", Dice(*rolls))


def _next_day(session: Session, cid: int, days: int = 1) -> None:
    _set(session, cid, current_time(session, cid)[0] + days, "morning")
    session.commit()


def test_sewer_plague_from_beginning_to_end(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, hero = _ready(session)
        _dice(monkeypatch, 10, 2)
        assert "catches sewer plague" in expose(session, cid, hero, "sewer plague", "the filth")
        assert has(hero) and not showing(hero)
        _next_day(session, cid)
        assert not showing(hero)
        _next_day(session, cid)
        assert showing(hero) == "sewer plague" and exhaustion_level(hero) == 1
        assert "sewer plague" in hero.conditions_json
        hero.current_hp = 5
        session.add(hero)
        session.commit()
        _dice(monkeypatch, 8)  # the dawn after the night: 8 - 2 for the exhaustion
        rest_party(session, cid, kind="long", hit_dice=0, downtime=True)
        session.refresh(hero)
        assert hero.current_hp == 5 and exhaustion_level(hero) == 2
        _dice(monkeypatch, 20, 20)
        _next_day(session, cid, 2)
        session.refresh(hero)
        assert not has(hero) and exhaustion_level(hero) == 0
        assert "sewer plague" not in hero.conditions_json
        assert "is rid of sewer plague" in " ".join(_notes(session, cid))


def test_three_good_nights_against_the_laughing(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, hero = _ready(session)
        _dice(monkeypatch, 1, 1)
        expose(session, cid, hero, "cackle fever", "a cheap potion")
        _next_day(session, cid)
        assert showing(hero) == "cackle fever" and exhaustion_level(hero) == 1
        for count in (1, 2):
            _dice(monkeypatch, 19)
            rest_party(session, cid, kind="long", hit_dice=0, downtime=True)
            session.refresh(hero)
            assert exhaustion_level(hero) == 1 and f"{count} of 3 made" in " ".join(
                _notes(session, cid)
            )
            assert hero.current_hp == hero.max_hp
        _dice(monkeypatch, 19)
        rest_party(session, cid, kind="long", hit_dice=0, downtime=True)
        session.refresh(hero)
        assert not has(hero) and exhaustion_level(hero) == 0
        assert expose(session, cid, hero, "cackle fever", "a cheap potion") == ""


def test_gnomes_dont_get_the_joke(engine) -> None:
    with Session(engine) as session:
        cid, hero = _ready(session)
        hero.ancestry = "Gnome"
        assert expose(session, cid, hero, "cackle fever", "a potion", Dice()) == ""


def test_laughing_in_a_fight(engine) -> None:
    with Session(engine) as session:
        encounter, who = begin(session, ["ogre"], "rapier", klass="Rogue", level=5)
        who.constitution, who.saves_json = 10, json.dumps(["wisdom"])
        who.resources_json = json.dumps(
            {**json.loads(who.resources_json), "plague": {"name": "cackle fever", "shows": True}}
        )
        session.add(who)
        me = session.exec(select(Combatant).where(Combatant.side == "party")).one()
        me.current_hp = 20
        events: list[str] = []
        assert laughs(session, me, events, Dice(3, 7))
        assert me.current_hp == 13 and "laughing" in conditions_of(me)
        assert lose_turn(session, me, events, dice=Dice(1)) and "laughing" in conditions_of(me)
        assert lose_turn(session, me, events, dice=Dice(20)) and "laughing" not in conditions_of(me)
        assert not lose_turn(session, me, events)
        assert encounter.status == "active"


def test_sight_rot_and_three_doses(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, hero = _ready(session)
        _dice(monkeypatch, 14)
        apply_harm(session, cid, _update(conditions_gained=(f"{hero.name}: sight rot",)))
        assert showing(hero) == "sight rot" and "blinded" in hero.conditions_json
        rest_party(session, cid, kind="long", hit_dice=0, downtime=True)
        session.refresh(hero)
        assert "blinded" in hero.conditions_json  # sleep doesn't mend it
        hero.inventory_json = json.dumps(["dagger"])
        assert "nobody has one" in ointment(session, cid, "I mix an ointment for my eyes.")
        hero.inventory_json = json.dumps(["dagger", "herbalism kit"])
        session.add(hero)
        for dose in (1, 2):
            assert f"dose {dose} of 3" in ointment(session, cid, "I mix an ointment for my eyes.")
            assert "already" in ointment(session, cid, "I put more ointment on them.")
            assert "blinded" not in hero.conditions_json
            _next_day(session, cid)
            session.refresh(hero)
            assert "blinded" in hero.conditions_json
        assert "third dose" in ointment(session, cid, "I apply the last of the salve.")
        assert not has(hero) and "blinded" not in hero.conditions_json


def test_a_priest_ends_sight_rot(engine) -> None:
    with Session(engine) as session:
        cid, hero = _ready(session, klass="Cleric", level=5)
        sheet = json.loads(hero.resources_json)
        hero.resources_json = json.dumps(
            {**sheet, "prepared": ["lesser_restoration"], "spell_slots": {"2": 2}}
        )
        expose(session, cid, hero, "sight rot", "the well", Dice(2))
        session.commit()
        from dndllm26.game.story_magic import cast_now

        line = cast_now(session, cid, hero.id, "lesser_restoration", target_id=hero.id)
        session.refresh(hero)
        assert "sight rot is out of" in str(line) and not has(hero)


@pytest.mark.parametrize(
    ("place", "move", "caught"),
    [
        ("The old sewers", "I wade through the filth to the grate.", True),
        ("The old sewers", "I walk along the ledge.", False),
        ("The harbour", "I wade through the filth of politics.", False),
        ("The old sewers", '"Do I have to wade through this filth?" I ask.', False),
    ],
)
def test_wading(engine, monkeypatch, place: str, move: str, caught: bool) -> None:
    with Session(engine) as session:
        cid, hero = _ready(session)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = place
        session.add(state)
        _dice(monkeypatch, 2, 1)
        assert bool(in_the_filth(session, cid, move)) is caught and bool(has(hero)) is caught
        assert in_the_filth(session, cid, move) == ""


def test_rats_bite(engine, monkeypatch) -> None:
    with Session(engine) as session:
        _encounter, who = begin(session, ["giant_rat"], "rapier", klass="Rogue", level=5)
        me = session.exec(select(Combatant).where(Combatant.side == "party")).one()
        _dice(monkeypatch, 4)
        after_the_fight(session, who.campaign_id, ["giant_rat"], [me])
        assert not has(who)
        me.current_hp = me.max_hp - 1
        _dice(monkeypatch, 1, 1, 3)
        after_the_fight(session, who.campaign_id, ["giant_rat"], [me])
        assert has(session.get(Character, who.id)) == "sewer plague"
        after_the_fight(session, who.campaign_id, ["wolf"], [me])


def test_a_won_fight_leaves_it_in_the_blood(engine, monkeypatch) -> None:
    from dndllm26.game.combat import _finish_victory

    with Session(engine) as session:
        encounter, who = begin(session, ["giant_rat"], "rapier", klass="Rogue", level=5)
        for one in session.exec(select(Combatant)):
            if one.side == "party":
                one.current_hp = one.max_hp - 3
            else:
                one.current_hp, one.defeated = 0, True
            session.add(one)
        _dice(monkeypatch, 1, 1, 3)
        _finish_victory(session, encounter, [])
        session.commit()
        session.refresh(who)
        assert has(who) == "sewer plague" and not showing(who)
