"""A druid is a rat, a hawk or a bear, in fights and in the story."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import ActionRequest, Character, Turn
from dndllm26.game import combat
from dndllm26.game.beasts import BEASTS
from dndllm26.game.between import acts_for, perform
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.clock import _set as set_clock
from dndllm26.game.combat import encounter_detail, start_encounter
from dndllm26.game.path_choices import choose, swaps_left
from dndllm26.game.path_pools import left
from dndllm26.game.play import prepare_action
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.skills import skill_bonus
from dndllm26.game.spell_states import conditions_of, sheet_of
from dndllm26.game.story_magic import let_go
from dndllm26.game.wild_shape import (
    _BACK,
    _BECOMES,
    _which,
    fighting_shapes,
    forms_for,
    known_shapes,
    story_shape,
    take_shape,
)
from tests.game.test_crafting import _hero
from tests.game.test_path_fights import _set
from tests.game.test_spells_in_fights import Table


def _druid(session: Session, level: int = 4, **sheet) -> tuple[int, Character]:
    cid, hero = _hero(session, klass="Druid", level=level, **sheet)
    hero.wisdom, hero.dexterity, hero.strength = 16, 14, 8
    hero.max_hp = hero.current_hp = 30
    session.add(hero)
    session.commit()
    return cid, hero


def _move(session: Session, cid: int, move: str):
    return prepare_action(session, campaign_id=cid, idempotency_key=move, action=move).context


def _system(session: Session) -> list[str]:
    return [turn.content for turn in session.exec(select(Turn).where(Turn.speaker == "System"))]


def test_every_beast_of_the_book_is_there() -> None:
    assert len(BEASTS) == 83
    assert not [key for key, one in BEASTS.items() if one.ac < 9 or not one.text or not one.moves]
    assert BEASTS["wolf"].topples and BEASTS["wolf"].pack and not BEASTS["elephant"].topples
    assert BEASTS["warhorse"].charge == "2d4" and BEASTS["brown_bear"].also == ("1d4+3", "slashing")
    assert BEASTS["reef_shark"].wet and not BEASTS["crocodile"].wet and not BEASTS["owl"].wet


@pytest.mark.parametrize(
    ("said", "key"),
    [
        ("I turn into a rat and slip under the door.", "rat"),
        ("I become a mouse.", "rat"),
        ("Wild shape into a hawk!", "hawk"),
        ("I use Wild Shape to become a wolf and howl.", "wolf"),
        ("I take the shape of a small brown bear.", "brown_bear"),
        ("I turn into a big black dog.", "mastiff"),
        ("I change into my best coat.", ""),
        ("I turn into the alley.", ""),
        ("I turn to the innkeeper and smile like a cat.", ""),
        ("We turn into the street of the Black Cat.", ""),
        ("I become angry as a bear.", ""),
        ("I turn into a dragon.", ""),
    ],
)
def test_ways_to_say_it(said: str, key: str) -> None:
    found = _BECOMES.search(said)
    assert (_which(found["what"] or found["other"] or found["third"]) if found else "") == key


def test_ways_back() -> None:
    assert _BACK.search("I change back.") and _BACK.search("I drop the shape and stand up.")
    assert _BACK.search("I am back in my own shape.") and not _BACK.search("I turn my back on him.")


def test_a_rat_under_the_door(engine) -> None:
    with Session(engine) as session:
        cid, hero = _druid(session)
        uses = left(json.loads(hero.resources_json), hero, "shape")
        move = "I turn into a rat and slip under the door."
        told = build_dm_prompt(_move(session, cid, move), move, [])[1]
        assert "IS A RAT right now" in told and "It has happened, with no test" in told
        session.refresh(hero)
        assert story_shape(hero) is BEASTS["rat"]
        assert left(json.loads(hero.resources_json), hero, "shape") == uses - 1
        assert "becomes a rat (Wild Shape, for up to 2 hours; 1 use left)" in _system(session)[-1]
        # A rat's body and the druid's wits.
        assert skill_bonus(hero, "Athletics") == -4 and skill_bonus(hero, "Insight") >= 3
        magic = campaign_detail(session, cid, turn_limit=10)["magic_at_work"]
        assert any(one["name"] == "Wild Shape: Rat" for one in magic)


def test_a_hawk_sees_like_a_hawk(engine) -> None:
    with Session(engine) as session:
        cid, hero = _druid(session, level=8)
        hero.wisdom = 8
        session.add(hero)
        session.commit()
        _move(session, cid, "I become a hawk and circle over the camp.")
        session.refresh(hero)
        assert skill_bonus(hero, "Perception") == 6


def test_shapes_nobody_knows_yet(engine) -> None:
    with Session(engine) as session:
        cid, hero = _druid(session)
        for move, why in (
            ("I turn into a hawk.", "wings come at level 8"),
            ("I turn into an elephant.", "too much for them yet"),
            ("I turn into a panther.", "haven't learned the shape of a panther"),
        ):
            told = build_dm_prompt(_move(session, cid, move), move, [])[1]
            assert why in told and "stay as they are" in told
            session.rollback()
            for one in session.exec(select(ActionRequest)).all():
                one.status = "complete"
                session.add(one)
            session.commit()
        session.refresh(hero)
        assert story_shape(hero) is None


def test_no_spells_with_paws(engine) -> None:
    with Session(engine) as session:
        cid, hero = _druid(session)
        perform(session, cid, hero.id or 0, "become_wolf")
        _move(session, cid, "I cast Goodberry.")
        assert any("is a wolf, and can't cast Goodberry" in line for line in _system(session))
        for one in session.exec(select(ActionRequest)).all():
            one.status = "complete"
            session.add(one)
        session.commit()
        session.refresh(hero)
        assert [one["key"] for one in acts_for(hero)] == ["unshape"]
        perform(session, cid, hero.id or 0, "unshape")
        assert story_shape(hero) is None and "own shape" in _system(session)[-1]
        assert "become_rat" in {one["key"] for one in acts_for(hero)}


def test_the_hours_run_out(engine) -> None:
    with Session(engine) as session:
        cid, hero = _druid(session)
        set_clock(session, cid, 3, "morning")
        perform(session, cid, hero.id or 0, "become_cat")
        set_clock(session, cid, 3, "afternoon")
        session.commit()
        session.refresh(hero)
        assert story_shape(hero) is None and "The hours are up" in _system(session)[-1]
    with Session(engine) as session:
        cid, hero = _druid(session, level=16)
        set_clock(session, cid, 3, "morning")
        perform(session, cid, hero.id or 0, "become_cat")
        set_clock(session, cid, 3, "afternoon")
        session.commit()
        session.refresh(hero)
        assert story_shape(hero) is not None
        let_go(session, cid, hero.id or 0, "wild_shape")
        assert story_shape(hero) is None


def test_a_night_brings_one_new_shape(engine) -> None:
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        cid, hero = _druid(session, level=2)
        four = ["wolf", "rat", "cat", "spider"]
        choose(session, cid, hero.id or 0, "wild_form", four)
        with pytest.raises(ConflictError, match="after each long rest"):
            choose(session, cid, hero.id or 0, "wild_form", ["wolf", "rat", "cat", "panther"])
        rest_party(session, cid, "long", 0, downtime=True)
        session.refresh(hero)
        assert swaps_left(json.loads(hero.resources_json), "wild_form") == 1
        choose(session, cid, hero.id or 0, "wild_form", ["wolf", "rat", "cat", "panther"])
        assert known_shapes(hero) == ["wolf", "rat", "cat", "panther"]
        assert fighting_shapes(hero) == ["wolf", "panther"]


def test_a_wolf_when_the_fight_begins(engine) -> None:
    with Session(engine) as session:
        cid, hero = _druid(session)
        perform(session, cid, hero.id or 0, "become_wolf")
        told: list[str] = []
        start_encounter(session, cid, ("bandit",), opening_events=told)
        session.commit()
        detail = encounter_detail(session, cid)
        assert detail
        mine = next(one for one in detail["combatants"] if one["character_id"] == hero.id)
        assert "wild_shape" in mine["conditions"] and "is a wolf" in " ".join(told)


def test_the_other_shapes_have_buttons_too(engine) -> None:
    with Session(engine) as session:
        scene, _mine, who, _foe = _set(session, ["ogre"], "Druid", "land", 8)
        labels = {
            one["id"]: one["label"]
            for one in encounter_detail(session, who.campaign_id)["legal_actions"]
        }
        assert labels["wild_shape"] == "Wild Shape: Brown Bear"
        assert labels["become:wolf"] == "Wild Shape: Wolf" and "become:rat" not in labels


def test_claws_after_the_bite(engine, monkeypatch) -> None:
    with Session(engine) as session:
        scene, mine, who, _foe = _set(session, ["ogre"], "Druid", "moon", 4)
        take_shape(mine, who, "brown_bear", scene.events)
        assert combat._weapon_formula(mine) == "1d8+3"
        assert combat._weapon_formula(mine, again=True) == "1d4+3"


def test_a_run_up_counts_once(engine, monkeypatch) -> None:
    from dndllm26.game.caster_paths import beast_landed

    with Session(engine) as session:
        scene, mine, who, foe = _set(session, ["ogre"], "Druid", "land", 4)
        monkeypatch.setattr(scene, "roll", Table(), raising=False)
        take_shape(mine, who, "warhorse", scene.events)
        before = foe.current_hp
        beast_landed(scene, mine, foe)
        assert foe.current_hp < before and "prone" in conditions_of(foe)
        assert "run_up" not in sheet_of(mine)
        now = foe.current_hp
        beast_landed(scene, mine, foe)
        assert foe.current_hp == now


def test_the_list_goes_by_level(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _druid(session, level=2)
        assert len(known_shapes(hero)) == 4 and "ape" not in forms_for(hero)
        hero.level = 8
        assert len(known_shapes(hero)) == 8 and {"hawk", "lion", "giant_octopus"} <= set(
            forms_for(hero)
        )
        assert "giant_shark" not in forms_for(hero)


def test_a_giant_eagle_is_no_beast(engine) -> None:
    from dndllm26.game.wild_shape import shape_in_words

    with Session(engine) as session:
        cid, hero = _druid(session, level=9)
        told = shape_in_words(session, cid, "I turn into a giant eagle and fly over the wall.")
        assert "is a celestial, and no beast" in told and story_shape(hero) is None
