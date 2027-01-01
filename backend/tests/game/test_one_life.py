"""One life: what's told is told, and when it's over, it's over."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Campaign, Character, Hero
from dndllm26.game import one_life
from dndllm26.game.campaigns import campaign_detail
from dndllm26.game.deeds import award_deeds, earned_ids
from dndllm26.game.epilogue import epilogue_prompt, ready_to_end
from dndllm26.game.history import add_successor, needs_successor, record_fallen
from dndllm26.game.retell import why_it_stands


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


def hero(session: Session) -> Character:
    return session.exec(select(Character)).one()


def test_the_vow_belongs_to_the_beginning(table) -> None:
    session, cid = table
    assert one_life.view(session, cid) == {"vowed": False, "may": True, "days": 0}
    who = hero(session)
    who.level = 2
    session.add(who)
    session.commit()
    assert not one_life.may_vow(session, cid)
    with pytest.raises(ConflictError, match="too late"):
        one_life.vow(session, cid)


def test_nothing_is_taken_back(table) -> None:
    session, cid = table
    assert why_it_stands(session, cid) != one_life.STANDS
    one_life.vow(session, cid)
    one_life.vow(session, cid)
    assert why_it_stands(session, cid) == one_life.STANDS
    detail = campaign_detail(session, cid, turn_limit=10)
    assert detail["one_life"] == {"vowed": True, "may": False, "days": 1}


def test_when_its_over_its_over(table) -> None:
    session, cid = table
    one_life.vow(session, cid)
    who = hero(session)
    record_fallen(session, who, "Fell off the harbor wall.")
    session.add(Hero(name="Nell", ancestry="Human", character_class="Fighter"))
    session.commit()
    assert needs_successor(session, cid) and one_life.over(session, cid)
    with pytest.raises(ConflictError, match="one life"):
        add_successor(session, cid, 1)
    assert ready_to_end(session, cid), "there's always an ending for it"
    campaign = session.get(Campaign, cid)
    assert campaign is not None
    told = epilogue_prompt(session, campaign)
    assert "Mira, died" in told and "harbor wall" in told and "graveside" in told


def test_one_life_has_its_deeds(table) -> None:
    session, cid = table
    one_life.vow(session, cid)
    who = hero(session)
    who.level = 8
    session.add(who)
    award_deeds(session, cid)
    session.commit()
    assert {"no_second_draft", "still_here"} <= set(earned_ids(session, cid))
