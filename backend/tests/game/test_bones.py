"""Bones: a dice game played for real money, against people who may be read, bluffed or cheated."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game.clock import advance_clock, current_time
from dndllm26.game.evening import bones
from dndllm26.game.market import purse_copper
from tests.game.party import make_party, protagonist


class Dice:
    """Rolls what it is told to, in order."""

    def __init__(self, *rolls: int) -> None:
        self.rolls = list(rolls)

    def randint(self, a: int, b: int) -> int:
        roll = self.rolls.pop(0)
        assert a <= roll <= b, f"{roll} isn't on a d{b}"
        return roll


def in_town(session: Session, *, gold: int = 20, time: str = "evening", level: int = 1) -> int:
    campaign_id = make_party(session, companions=0)
    hero = protagonist(session, campaign_id)
    hero.inventory_json = json.dumps([f"{gold} gp", "longsword"])
    hero.level = level
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    state = state or WorldState(campaign_id=campaign_id)
    state.current_location = "The Gilded Otter, a tavern"
    session.add_all([hero, state])
    session.commit()
    advance_clock(session, campaign_id, time)
    session.commit()
    return campaign_id


def tomorrow(session: Session, campaign_id: int) -> None:
    from dndllm26.game.clock import _set

    _set(session, campaign_id, current_time(session, campaign_id)[0] + 1, "evening")
    session.commit()


def gold(session: Session, campaign_id: int) -> float:
    return purse_copper(protagonist(session, campaign_id)) / 100


def someone(session: Session, campaign_id: int) -> str:
    """A plain player, who rolls until they have 18, and is there every evening of these tests."""
    assert bones.table(session, campaign_id)["players"][0]["key"] == "orla"
    return "orla"


@pytest.fixture
def seated(monkeypatch):
    monkeypatch.setattr(bones, "regulars", lambda *_: ["orla", "finch", "brask"])


def play(session: Session, campaign_id: int, do: str, *rolls: int, **more: object) -> dict:
    return bones.act(session, campaign_id, do, dice=Dice(*rolls), **more)


def test_three_players_sit_down_every_evening_and_not_before(engine):
    with Session(engine) as session:
        campaign_id = in_town(session, time="morning")
        table = bones.table(session, campaign_id)
        assert not table["open"] and "evening" in table["why"]
        advance_clock(session, campaign_id, "evening")
        table = bones.table(session, campaign_id)
        assert table["open"] and len(table["players"]) == 3
        assert table["stakes"] == [1, 2, 5]
        assert table == bones.table(session, campaign_id)  # the same ones all evening


def test_nobody_plays_out_in_the_wild(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "Deep in the Thornwood"
        session.add(state)
        session.commit()
        assert not bones.table(session, campaign_id)["open"]
        with pytest.raises(ConflictError):
            play(session, campaign_id, "deal", who="marrow", stake=1)


def test_the_stake_is_paid_and_a_higher_total_wins_it_back_twice(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        # They roll first, under the cup: 6, 6, 6 is 18 or more for everyone but the boldest.
        table = play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=5)
        assert gold(session, campaign_id) == 15
        game = table["game"]
        assert game["mine"] == [6, 6, 6] and game["total"] == 18
        assert game["theirs"] == {"count": 4, "showing": 6, "total": None, "dice": None}
        table = play(session, campaign_id, "roll", 2)
        assert table["game"]["total"] == 20 and table["game"]["result"] is None
        table = play(session, campaign_id, "stand")
        result = table["game"]["result"]
        assert result["won"] and result["gold"] == 5
        assert table["game"]["theirs"]["total"] == 19
        assert gold(session, campaign_id) == 25
        assert table["net"] == 5 and table["games"] == 1


def test_going_over_loses_whatever_they_have(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 6, 6, 6, 6, who=who, stake=2)
        table = play(session, campaign_id, "roll", 6)
        result = table["game"]["result"]
        assert not result["won"] and "over" in result["text"]
        assert gold(session, campaign_id) == 18


def test_a_tie_is_theirs_and_twenty_one_pays_half_again(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session, level=9)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=10)
        table = play(session, campaign_id, "roll", 1)
        table = play(session, campaign_id, "stand")
        assert not table["game"]["result"]["won"] and "tie" in table["game"]["result"]["text"]
        assert gold(session, campaign_id) == 10
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=10)
        table = play(session, campaign_id, "roll", 3)  # stands by itself: nothing beats it
        assert table["game"]["result"]["won"] and table["game"]["result"]["gold"] == 15
        assert gold(session, campaign_id) == 25


def test_a_face_can_be_read_once_a_game(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=1)
        table = play(session, campaign_id, "read", 20)
        assert table["game"]["theirs"]["total"] == 19
        assert "read" not in table["game"]["can"]
        with pytest.raises(ConflictError):
            play(session, campaign_id, "read", 20)


def test_a_face_that_gives_nothing_away_tells_nothing(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=1)
        table = play(session, campaign_id, "read", 1)
        assert table["game"]["theirs"]["total"] is None
        assert "Insight" in table["game"]["log"][-1]


def test_a_raise_doubles_the_stake_or_drives_them_out(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=5)
        table = play(session, campaign_id, "raise", 1)  # they see through it, and match it
        assert table["game"]["stake"] == 10 and gold(session, campaign_id) == 10
        play(session, campaign_id, "roll", 2)
        table = play(session, campaign_id, "stand")
        assert table["game"]["result"]["gold"] == 10 and gold(session, campaign_id) == 30
        play(session, campaign_id, "deal", 6, 6, 5, 2, 1, 1, 1, who=who, stake=5)
        table = play(session, campaign_id, "raise", 20)
        assert table["game"]["result"]["won"] and "lets it go" in table["game"]["result"]["text"]
        assert gold(session, campaign_id) == 35


def test_twenty_or_better_never_lets_go(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 3, 1, 1, 1, who=who, stake=5)
        table = play(session, campaign_id, "raise", 20)
        assert table["game"]["result"] is None and table["game"]["stake"] == 10


def test_a_palmed_die_shows_whatever_is_wanted(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 3, who=who, stake=5)
        table = play(session, campaign_id, "palm", 20, face=6)
        assert table["game"]["mine"] == [6, 6, 6]
        assert "palm" not in table["game"]["can"]


def test_whoever_is_caught_loses_the_stake_and_their_seat(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 3, who=who, stake=5)
        table = play(session, campaign_id, "palm", 1, face=6)
        assert not table["open"] and "cheat" in table["why"].lower()
        assert gold(session, campaign_id) == 15
        told = session.exec(select(Turn).where(Turn.speaker == "System")).all()
        assert any("caught" in one.content for one in told)
        for _day in range(3):
            tomorrow(session, campaign_id)
        assert not bones.table(session, campaign_id)["open"]
        for _day in range(8):
            tomorrow(session, campaign_id)
        assert bones.table(session, campaign_id)["open"]


def test_a_purse_runs_out_and_its_owner_goes_home(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session, gold=500)
        who = someone(session, campaign_id)
        for _game in range(40):
            table = bones.table(session, campaign_id)
            if who not in {one["key"] for one in table["players"]}:
                break
            stake = max(one for one in table["stakes"])
            play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=stake)
            play(session, campaign_id, "roll", 2)
            play(session, campaign_id, "stand")
        else:
            raise AssertionError("they never ran out of money")
        assert gold(session, campaign_id) > 500
        assert who in bones.cleaned_out(session, campaign_id)


def test_a_player_never_loses_more_than_they_brought(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session, gold=500)
        who = someone(session, campaign_id)
        brought = bones.purse_of(session, campaign_id, who)
        for _game in range(60):
            table = bones.table(session, campaign_id)
            if who not in {one["key"] for one in table["players"]}:
                break
            play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=5)
            if "raise" in bones.table(session, campaign_id)["game"]["can"]:
                play(session, campaign_id, "raise", 1)
            play(session, campaign_id, "roll", 3)
        assert gold(session, campaign_id) == 500 + brought


def test_a_stake_the_hero_doesnt_have_is_not_taken(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session, gold=3)
        who = someone(session, campaign_id)
        assert bones.table(session, campaign_id)["stakes"] == [1, 2]
        with pytest.raises(ValidationError):
            play(session, campaign_id, "deal", who=who, stake=5)
        with pytest.raises(ValidationError):
            play(session, campaign_id, "deal", who=who, stake=-5)


def test_getting_up_ends_the_evening_and_is_told_in_the_story(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=5)
        play(session, campaign_id, "roll", 2)
        play(session, campaign_id, "stand")
        table = play(session, campaign_id, "leave")
        assert not table["open"] and "tomorrow" in table["why"]
        assert current_time(session, campaign_id)[1] == "night"
        told = session.exec(select(Turn).where(Turn.speaker == "System")).all()[-1].content
        assert "5 gp up" in told and "one game" in told


def test_looking_at_the_table_and_leaving_costs_nothing(engine):
    with Session(engine) as session:
        campaign_id = in_town(session)
        before = len(session.exec(select(Turn)).all())
        table = play(session, campaign_id, "leave")
        assert table["open"] and current_time(session, campaign_id)[1] == "evening"
        assert len(session.exec(select(Turn)).all()) == before


def test_walking_off_in_the_middle_of_a_game_forfeits_it(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=5)
        bones.get_up(session, campaign_id)
        session.commit()
        told = session.exec(select(Turn).where(Turn.speaker == "System")).all()[-1].content
        assert "5 gp down" in told
        assert gold(session, campaign_id) == 15


def test_loaded_dice_can_be_found_out_and_called(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session, gold=50)
        cheat = bones.BY_KEY["finch"]
        assert cheat.loaded
        assert cheat.key in {one["key"] for one in bones.table(session, campaign_id)["players"]}
        play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=cheat.key, stake=5)
        assert "call" not in bones.table(session, campaign_id)["game"]["can"]
        table = play(session, campaign_id, "read", 20)
        assert "call" in table["game"]["can"]
        before = gold(session, campaign_id)
        table = play(session, campaign_id, "call")
        assert gold(session, campaign_id) == before + 5 + 15  # the stake back, and three times it
        assert cheat.key not in {one["key"] for one in table["players"]}


def test_nothing_hidden_is_shown(engine, seated):
    with Session(engine) as session:
        campaign_id = in_town(session)
        who = someone(session, campaign_id)
        table = play(session, campaign_id, "deal", 6, 6, 5, 2, 6, 6, 6, who=who, stake=1)
        text = json.dumps(table)
        assert "loaded" not in text and '"cup"' not in text


def test_a_long_career_at_the_table_is_no_gold_mine(engine):
    """Twenty-five evenings, played soundly with no gift for it: the table takes a little, not everything."""
    with Session(engine) as session:
        campaign_id = in_town(session, gold=2000)
        dice = random.Random(7)
        for _evening in range(25):
            for _game in range(12):
                table = bones.table(session, campaign_id)
                if not table["players"]:
                    break
                who = table["players"][0]["key"]
                table = bones.act(session, campaign_id, "deal", who=who, stake=5, dice=dice)
                while table["game"] and table["game"]["result"] is None:
                    do = "roll" if table["game"]["total"] < 18 else "stand"
                    table = bones.act(session, campaign_id, do, dice=dice)
            bones.act(session, campaign_id, "leave", dice=dice)
            tomorrow(session, campaign_id)
        assert 1500 < gold(session, campaign_id) < 2300
