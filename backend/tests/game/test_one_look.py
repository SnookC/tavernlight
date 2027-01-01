"""A screen asks where the party is once, and the next screen asks again."""

from __future__ import annotations

import time

from sqlmodel import Session, select

from dndllm26.db.models import WorldState
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.clock import _set, current_time
from dndllm26.game.one_look import one_look, remembered
from dndllm26.game.progression import settled
from dndllm26.game.spell_lists import spellbook
from tests.game.party import make_party, protagonist


def test_asked_once_while_looking() -> None:
    asked = []

    @remembered
    def question(_session: object, about: int) -> int:
        asked.append(about)
        return about * 2

    assert question("a", 1) == question("a", 1) == 2 and len(asked) == 2
    with one_look():
        assert question("a", 1) == question("a", 1) == 2 and len(asked) == 3
        assert question("a", 2) == 4 and question("b", 1) == 2 and len(asked) == 5
        with one_look():
            question("a", 1)
        assert len(asked) == 5
    assert question("a", 1) == 2 and len(asked) == 6


def test_the_next_look_sees_what_changed(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first() or WorldState(campaign_id=cid)  # fmt: skip
        state.current_location = "The Gilded Otter, a tavern"
        session.add(state)
        session.commit()
        assert campaign_detail(session, cid, turn_limit=5)["can_downtime"] is True
        assert settled(session, cid)
        state.current_location = "The dark forest"
        session.add(state)
        _set(session, cid, 9, "evening")
        session.commit()
        seen = campaign_detail(session, cid, turn_limit=5)
        assert seen["can_downtime"] is False and seen["clock"]["day"] == 9
        assert current_time(session, cid) == (9, "evening")


def test_a_wizards_book_is_not_written_afresh_each_time(engine) -> None:
    with Session(engine) as session:
        cid = make_party(session)
        hero = protagonist(session, cid)
        hero.character_class, hero.level = "Wizard", 20
        before = time.perf_counter()
        books = [spellbook(hero) for _each in range(500)]
        assert time.perf_counter() - before < 1
        assert len(books[0]) >= 44
        books[0].clear()  # a copy for everybody
        assert len(spellbook(hero)) >= 44
        hero.level = 1
        assert len(spellbook(hero)) < 20
