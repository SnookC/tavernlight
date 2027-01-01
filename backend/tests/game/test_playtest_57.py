"""What people have heard of the hero, what an old enemy is up to, and being paid without a roll."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game import nemesis
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.deeds import BY_ID, EVENT
from dndllm26.game.evening.common import keep
from dndllm26.game.hoard import gear_for
from dndllm26.game.jobs import _board, take_job
from dndllm26.game.renown import HEARD, MOST, known_for
from dndllm26.game.rules import _with_the_employer
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.weapons import main_weapon
from tests.game.party import protagonist
from tests.game.test_journeys import out
from tests.game.test_nemesis import begin, made


def deed(session: Session, cid: int, *ids: str) -> None:
    for one in ids:
        assert one in BY_ID
        add_event(session, cid, EVENT, {"deed": one})
    session.commit()


# --- What people have heard --------------------------------------------------------------------


def test_every_word_of_mouth_is_about_a_deed_there_is() -> None:
    for one, heard, lesser in HEARD:
        assert one in BY_ID and (not lesser or lesser in BY_ID)
        assert heard[0].islower() and not heard.endswith(".")


def test_people_speak_of_what_was_done_and_not_of_its_title(engine) -> None:
    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        assert known_for(session, cid) == ()
        deed(session, cid, "first_blood", "sand", "last_name", "dragonslayer")
        heard = known_for(session, cid)
        assert heard == ("killed a dragon", "has been champion of the fighting pit")
        hero = protagonist(session, cid)
        hero.inventory_json = json.dumps(["3000000 gp"])
        session.add(hero)
        session.commit()
        assert known_for(session, cid)[0] == "is richer than anybody in history"
        deed(session, cid, *(one for one, *_rest in HEARD if one not in {"sand", "last_name", "dragonslayer"}))  # fmt: skip
        assert len(known_for(session, cid)) == MOST


def test_beasts_far_roads_and_doors_are_spoken_of_by_name(engine) -> None:
    from dndllm26.game.hunts.beasts import BEASTS
    from dndllm26.game.hunts.run import STATE as HUNT
    from dndllm26.game.worlds.visit import STATE as DOORS

    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        taken = {
            one.key: {"how": "slain", "day": day, "days": 3} for day, one in enumerate(BEASTS[:3])
        }
        keep(session, cid, HUNT, {"taken": taken, "hunt": None, "off": {}})
        keep(session, cid, DOORS, {"visit": None, "been": {"hall": {"times": 1, "won": []}}, "shut": ""})  # fmt: skip
        session.commit()
        heard = " / ".join(known_for(session, cid))
        assert f"hunted down {BEASTS[1].name} and {BEASTS[2].name}" in heard
        assert "a door that wasn't there, to the Loud Hall" in heard


# --- An old enemy ------------------------------------------------------------------------------


def test_what_they_paid_a_fortune_for_was_a_weapon_all_along(engine) -> None:
    with Session(engine) as session:
        cid = begin(session, level=9)
        hero = protagonist(session, cid)
        weapon = main_weapon(hero)[0]
        party = list(session.exec(select(Character).where(Character.campaign_id == cid)).all())
        for seed in range(30):
            blade = nemesis._their_blade(hero, party, random.Random(seed))
            assert weapon in blade
            assert any(
                blade in gear_for(hero, one) for one in ("uncommon", "rare", "very rare", "legendary")
            )  # fmt: skip
        hero.inventory_json = json.dumps(["30 gp"])
        assert nemesis._their_blade(hero, party, random.Random(1)) == ""


def test_three_hired_hands_are_three_people(engine) -> None:
    with Session(engine) as session:
        cid, grudge = made(session, level=12)
        for day in (4, 5, 6):
            nemesis._write(session, cid, "scheme", do="men", day=day, said="Hiring.", men=1)
        session.commit()
        _keys, names, them = nemesis.musters(session, cid, ["bandit"], [grudge.name])
        assert them and names[1:] == [
            f"{grudge.first}'s {one} hired hand" for one in ("first", "second", "third")
        ]


def test_an_enemy_does_not_send_the_same_news_twice_in_a_row(engine) -> None:
    with Session(engine) as session:
        cid, _grudge = made(session)
        for day in range(3, 90):
            nemesis.days_go_by(session, cid, day, day + 1)
            session.commit()
        news = [text for _day, text in nemesis.current(session, cid).story if "Word from" in text]
        assert len(news) > 9 and len(set(news[:9])) == 9


# --- Paid without a roll -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("words", "plain"),
    [
        ("I bring them back to {who} and collect the {pay} gp.", True),
        ("I hand it over to {who} and claim my {more} gp, half as much again.", True),
        ("I bring them back to {who} and ask for double pay.", False),
        ("I bring them back to {who} and collect 99999 gp.", False),
        ("I want more gold, {who}.", False),
    ],
)
def test_handing_over_what_was_asked_needs_no_roll(engine, words: str, plain: bool) -> None:
    with Session(engine) as session:
        cid = out(session, "", level=5, food=9)
        offer = next(one for one in _board(session, cid) if one["who"][:1].isupper())
        take_job(session, cid, offer["key"])
        session.add(Turn(campaign_id=cid, speaker="DM", content="It is done."))
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=5)
        check = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion")
        said = words.format(who=offer["who"], pay=offer["pay"], more=offer["pay"] * 3 // 2)
        assert _with_the_employer(check, said, context) is plain
