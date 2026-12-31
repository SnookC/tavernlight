"""Five class features of the rule book that the game had forgotten."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.game.class_features import class_notes
from dndllm26.game.harm import apply_harm
from dndllm26.game.skills import feat_edge
from dndllm26.game.spell_lists import always_ready
from dndllm26.game.story_magic import cast_in_words, cast_now, described, magic_menu
from tests.game.test_crafting import _hero, _pack
from tests.game.test_harm import Dice, _notes, _update


def _menu(hero, key: str) -> dict:
    return next(one for one in magic_menu(hero) if one["key"] == key)


def test_a_steed_once_a_day_without_a_slot(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Paladin", level=5)
        assert "find_steed" in always_ready(hero)
        assert _menu(hero, "find_steed")["cost"] == "Free once a day (Faithful Steed)"
        cast_now(session, cid, hero.id or 0, "find_steed")
        session.refresh(hero)
        assert "slot" in _menu(hero, "find_steed")["cost"]
        _cid, young = _hero(session, klass="Paladin", level=4)
        assert "find_steed" not in always_ready(young)


def test_a_wild_companion_costs_a_wild_shape_and_no_incense(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Druid", level=3)
        hero.inventory_json = json.dumps(["quarterstaff"])
        session.add(hero)
        session.commit()
        button = _menu(hero, "find_familiar")
        assert button["ready"] and not button["ritual"] and "incense" not in button["cost"]
        assert button["cost"].startswith("A use of Wild Shape")
        cast_in_words(session, cid, None, "I cast Find Familiar as a ritual and call a small owl.")
        session.commit()
        session.refresh(hero)
        assert _pack(session, hero) == ["quarterstaff"]
        assert "1 left" in _menu(hero, "find_familiar")["cost"]
        assert "until a long rest" in json.dumps(described(session, cid))


@pytest.mark.parametrize(("level", "left"), [(3, 28), (4, 40)])
def test_a_monk_falls_softly(engine, level: int, left: int) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, klass="Monk", level=level)
        hero.current_hp = hero.max_hp = 40
        session.add(hero)
        session.commit()
        apply_harm(
            session, cid, _update(harm=(f"{hero.name}: 3d6 - fell from the wall",)), Dice(4, 4, 4)
        )
        session.commit()
        session.refresh(hero)
        assert hero.current_hp == left
        if level >= 4:
            assert "lands on their feet, unhurt" in _notes(session, cid)[-1]


def test_a_monk_runs_up_walls(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _hero(session, klass="Monk", level=9)
        hero.inventory_json = "[]"
        hero.resources_json = "{}"
        assert (
            feat_edge(hero, "Athletics", "I run up the wall of the tower.") == "Acrobatic Movement"
        )
        assert feat_edge(hero, "Athletics", "I arm-wrestle the smith.") != "Acrobatic Movement"
        assert any("run up walls" in note for note in class_notes(hero))


def test_a_rogue_reads_the_signs(engine) -> None:
    with Session(engine) as session:
        _cid, hero = _hero(session, klass="Rogue", level=1)
        assert any(note.startswith("Thieves' Cant (You speak") for note in class_notes(hero))
