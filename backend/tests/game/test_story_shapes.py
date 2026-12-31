"""Polymorph and its kin between fights: "I cast Polymorph on Brom and turn him into a giant eagle." """

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, Turn
from dndllm26.game.between import acts_for, perform
from dndllm26.game.combat import _finish_victory, encounter_detail, start_encounter
from dndllm26.game.spell_states import sheet_of
from dndllm26.game.story_magic import cast_in_words, described, let_go, magic_lines
from dndllm26.game.wild_shape import body_bonus, shape_in_words, story_shape
from tests.game.test_crafting import _hero


def _party(session: Session, klass: str = "Wizard", level: int = 9, *spells: str):
    names = list(spells) or ["polymorph", "fireball"]
    cid, hero = _hero(session, klass=klass, level=level, prepared=names, copied=names)
    hero.name = "Cora Thistledown"
    brom = Character(
        campaign_id=cid, name="Brom Ash", role="companion", ancestry="Human", level=level,
        character_class="Fighter", current_hp=60, max_hp=60, armor_class=18, strength=18,
    )  # fmt: skip
    session.add_all([hero, brom])
    session.commit()
    return cid, hero, brom


def _say(session: Session, cid: int, move: str) -> str:
    changed = shape_in_words(session, cid, move)
    told = cast_in_words(session, cid, None, move)
    session.commit()
    return " ".join([changed, *told])


def _sheet(who: Character) -> dict:
    return json.loads(who.resources_json)


@pytest.mark.parametrize(
    ("said", "who", "form"),
    [
        ("I cast Polymorph on Brom and turn him into a wolf.", "Brom", "Wolf"),
        ("I cast Polymorph on Brom, turning him into an elephant.", "Brom", "Elephant"),
        ("I cast polymorph on myself and become a hawk.", "Cora", "Hawk"),
        ("I polymorph into a rat and slip under the door.", "Cora", "Rat"),
        ("I polymorph Brom into a giant ape!", "Brom", "Giant Ape"),
        ("I turn into a cat and curl up on the sill.", "Cora", "Cat"),
        ("I cast Polymorph and turn the guard into a rat.", "", None),
        ("I cast Polymorph on the guard: he becomes a frog.", "", None),
    ],
)
def test_who_becomes_what(engine, said, who, form) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        _say(session, cid, said)
        shapes = {one.name.split()[0]: story_shape(one) for one in (hero, brom)}
        if form:
            assert shapes[who].name == form
        assert [name for name, shape in shapes.items() if shape] == ([who] if form else [])
        assert _sheet(hero)["spell_slots"]["4"] == (2 if form or not who else 3)


def test_the_gm_hears_what_it_means(engine) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        told = _say(session, cid, "I cast Polymorph on Brom, turning him into an elephant.")
        assert "Brom Ash becomes an elephant, with 76 temporary HP" in told
        lines = " ".join(magic_lines(session, cid))
        assert "Brom Ash IS AN ELEPHANT right now (Polymorph" in lines and "CAN'T SPEAK" in lines
        assert body_bonus(brom, "strength") == 6 and _sheet(brom)["temp_hp"] == 76
        shown = described(session, cid)
        assert [one["name"] for one in shown] == ["Polymorph (Elephant)"]


def test_letting_go_gives_the_shape_back(engine) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        _say(session, cid, "I polymorph Brom into a giant ape.")
        let_go(session, cid, hero.id or 0, "polymorph")
        session.refresh(brom)
        assert story_shape(brom) is None and "temp_hp" not in _sheet(brom)


def test_a_new_beast_after_the_old(engine) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        _say(session, cid, "I polymorph Brom into a giant ape.")
        _say(session, cid, "I polymorph Brom into an elephant.")
        session.refresh(brom)
        assert story_shape(brom).name == "Elephant" and _sheet(brom)["temp_hp"] == 76
        assert len(described(session, cid)) == 1


def test_the_button_takes_it_off(engine) -> None:
    with Session(engine) as session:
        cid, hero, _brom = _party(session)
        _say(session, cid, "I polymorph into a hawk.")
        button = next(one for one in acts_for(hero) if one["key"] == "unshape")
        assert button["note"] == "You are a hawk"
        perform(session, cid, hero.id or 0, "unshape")
        session.refresh(hero)
        assert story_shape(hero) is None and not described(session, cid)


def test_too_mighty_a_beast_costs_nothing(engine) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session, "Wizard", 7)
        told = _say(session, cid, "I polymorph Brom into a tyrannosaurus rex.")
        assert "too much for Brom Ash" in told and story_shape(brom) is None
        assert _sheet(hero).get("spell_slots", {"4": 1})["4"] == 1


def test_no_words_and_no_spells_as_a_beast(engine) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        _say(session, cid, "I polymorph into a hawk.")
        told = _say(session, cid, "I cast Polymorph on Brom, turning him into an elephant.")
        assert "is a hawk, and can't cast" in told and story_shape(brom) is None


def test_shapechange_takes_what_has_been_seen(engine) -> None:
    with Session(engine) as session:
        cid, hero, _brom = _party(session, "Wizard", 17, "shapechange", "polymorph")
        encounter = start_encounter(session, cid, ("troll",))
        _finish_victory(session, encounter, [])
        session.commit()
        _say(session, cid, "I shapechange into a troll and knock on the gate.")
        session.refresh(hero)
        assert story_shape(hero).name == "Troll"
        assert "their spells are their own" in " ".join(magic_lines(session, cid))


def test_into_the_fight_as_an_ape_and_out_of_it_a_man(engine) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        _say(session, cid, "I polymorph Brom into a giant ape.")
        told: list[str] = []
        encounter = start_encounter(session, cid, ("ogre",), opening_events=told)
        session.commit()
        assert "Brom Ash is a giant ape." in told
        fighters = session.exec(select(Combatant).where(Combatant.side == "party")).all()
        ape = next(one for one in fighters if one.character_id == brom.id)
        mage = next(one for one in fighters if one.character_id == hero.id)
        assert sheet_of(ape)["temp_hp"] == 168 and sheet_of(ape)["lent_shape"]["by"] == mage.id
        assert sheet_of(mage)["concentrating"]["spell"] == "beast_friend"
        assert encounter_detail(session, cid)
        _finish_victory(session, encounter, [])
        session.commit()
        session.refresh(brom)
        assert story_shape(brom) is None and "temp_hp" not in _sheet(brom)
        assert not described(session, cid)


def test_the_hours_are_up(engine) -> None:
    from dndllm26.game.wild_shape import time_passes

    with Session(engine) as session:
        cid, _hero_, brom = _party(session)
        _say(session, cid, "I polymorph Brom into a giant ape.")
        time_passes(session, cid)
        session.commit()
        session.refresh(brom)
        assert story_shape(brom) is None and "temp_hp" not in _sheet(brom)
        said = [turn.content for turn in session.exec(select(Turn))]
        assert "The hours are up: Brom Ash is back in their own shape." in said


@pytest.mark.parametrize(
    ("said", "why"),
    [
        (
            "I cast Polymorph on Brom and turn him into a giant eagle.",
            "A giant eagle is a celestial",
        ),
        ("I polymorph Brom into a dragon.", "A dragon is no beast"),
        ("I polymorph Brom into a teapot.", "Polymorph needs a beast to go by"),
    ],
)
def test_beasts_only(engine, said, why) -> None:
    with Session(engine) as session:
        cid, hero, brom = _party(session)
        assert why in _say(session, cid, said)
        assert story_shape(brom) is None and _sheet(hero).get("spell_slots", {"4": 3})["4"] == 3


def test_a_friend_who_came_as_an_ape_takes_part_in_the_fight(engine) -> None:
    from dndllm26.game.combat import _run_automatic_turns

    with Session(engine) as session:
        cid, _hero_, brom = _party(session)
        _say(session, cid, "I polymorph Brom into a giant ape.")
        encounter = start_encounter(session, cid, ("ogre",))
        for item in session.exec(select(Combatant)):
            if item.side == "enemy":
                item.max_hp = item.current_hp = 900
                item.initiative = 30
            session.add(item)
        session.commit()
        told: list[str] = []
        _run_automatic_turns(session, encounter, told)
        assert any("Brom Ash, the giant ape," in line for line in told), told
