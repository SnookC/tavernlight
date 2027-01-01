"""The voices in a hero's head speak up when there's something to say, and giving in has its reward."""

from __future__ import annotations

import re

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Campaign, Character, Turn
from dndllm26.game import inner
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.inspiration import has_inspiration


@pytest.fixture
def table(engine):
    with Session(engine) as session:
        campaign = Campaign(title="Rain", setting="A town.", tone="quiet")
        session.add(campaign)
        session.commit()
        cid = campaign.id or 0
        session.add(Character(campaign_id=cid, name="Mira", role="protagonist", ancestry="Elf", character_class="Rogue", level=1, max_hp=9, current_hp=9))  # fmt: skip
        session.commit()
        yield session, cid


def told(session: Session, cid: int, scene: str) -> None:
    session.add(Turn(campaign_id=cid, speaker="DM", content=scene))
    session.flush()
    inner.listen(session, cid)
    session.commit()


def test_nobody_says_anything_unless_asked_in(table) -> None:
    session, cid = table
    told(session, cid, "On the table lie nine gold coins.")
    assert inner.view(session, cid)["now"] is None


def test_greed_sees_the_coins_and_giving_in_is_rewarded_once_a_day(table) -> None:
    session, cid = table
    inner.choose(session, cid, ["greed"])
    told(session, cid, "On the table lie nine coins, and nobody's looking.")
    now = inner.whisper(session, cid)
    assert now is not None and now["name"] == "Greed" and now["earns"]
    assert campaign_detail(session, cid, turn_limit=10)["inner"]["now"]["move"] == now["move"]
    said = inner.answer(session, cid, give_in=True)
    assert said == {"move": now["move"], "earned": True}
    hero = session.exec(select(Character)).one()
    session.refresh(hero)
    assert has_inspiration(hero)
    with pytest.raises(ConflictError, match="quiet"):
        inner.answer(session, cid, give_in=True)
    for scene in (
        "A cat sits on the wall.",
        "It rains.",
        "The chest in the corner has a brass lid.",
    ):
        told(session, cid, scene)
    again = inner.whisper(session, cid)
    assert again is not None and not again["earns"], "once a day is enough"


def test_it_waits_a_few_scenes_and_says_nothing_twice(table) -> None:
    session, cid = table
    inner.choose(session, cid, ["fear"])
    heard = []
    for number in range(16):
        told(session, cid, f"Scene {number}: the door stands open on a dark stair.")
        if now := inner.whisper(session, cid):
            heard.append((number, now["line"]))
    assert len(heard) == 3, "a door, the dark and a stair, and then it has said what it thinks"
    assert len({line for _number, line in heard}) == 3
    assert all(later - earlier >= inner.REST for (earlier, _a), (later, _b) in zip(heard, heard[1:], strict=False))  # fmt: skip


def test_what_people_say_isnt_what_there_is(table) -> None:
    session, cid = table
    inner.choose(session, cid, ["greed"])
    told(session, cid, 'The old man shakes his head. "There\'s no gold here, and there never was."')
    assert inner.whisper(session, cid) is None


def test_not_today_is_an_answer_too(table) -> None:
    session, cid = table
    inner.choose(session, cid, ["pride", "mercy"])
    told(session, cid, "Somebody in the back laughs.")
    assert inner.answer(session, cid, give_in=False) == {"move": "", "earned": False}
    assert inner.whisper(session, cid) is None


def test_two_at_most(table) -> None:
    session, cid = table
    with pytest.raises(ValidationError, match="tavern"):
        inner.choose(session, cid, ["pride", "mercy", "fear"])
    with pytest.raises(ValidationError, match="no such"):
        inner.choose(session, cid, ["hunger"])
    assert inner.choose(session, cid, []) == []


def test_every_voice_has_enough_to_say() -> None:
    for voice in inner.INNER:
        assert len(voice.whispers) == 10, voice.key
        assert len({one.line for one in voice.whispers}) == 10
        for one in voice.whispers:
            re.compile(one.when)
            assert one.move[0] in 'I"' and len(one.move) < 120 and one.line[-1] in ".!?”", one
