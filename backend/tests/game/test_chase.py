"""Somebody runs, and somebody runs after them: the chase rules."""

from __future__ import annotations

import json
import random

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter, Turn, WorldState
from dndllm26.game import chase, combat, nemesis, style
from dndllm26.game.combat import ENEMIES, active_encounter
from dndllm26.game.skills import SKILL_ABILITIES
from tests.game.party import make_party, protagonist
from tests.game.test_bonds import Always


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    before = style._current
    style._current = "true"
    yield
    style._current = before


def ran(session: Session, *, key: str = "bandit", hp: int = 7, status: str = "victory", place: str = "The Gilded Otter, a tavern",
        klass: str = "Fighter", level: int = 5, pack: tuple[str, ...] = ("longsword",), companions: int = 0) -> int:  # fmt: skip
    """A fight that ended with somebody running: the foe, or the hero."""
    campaign_id = make_party(session, companions=companions)
    for one in session.exec(select(Character).where(Character.campaign_id == campaign_id)).all():
        one.level, one.max_hp, one.current_hp, one.speed, one.constitution = level, 40, 40, 30, 14
        one.inventory_json = json.dumps([*pack, "20 gp"])
        if one.role == "protagonist":
            one.character_class = klass
        session.add(one)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first() or WorldState(campaign_id=campaign_id)  # fmt: skip
    state.current_location = place
    session.add(state)
    fight = Encounter(campaign_id=campaign_id, name="Conflict with Hodge", status=status)
    session.add(fight)
    session.flush()
    gone = status == "victory"
    session.add(Combatant(
        encounter_id=fight.id, name="Hodge", side="enemy", max_hp=11, current_hp=hp, armor_class=12, initiative=1, defeated=gone,
        resources_json=json.dumps({"enemy_key": key, **({"fled": True} if gone else {})}),
    ))  # fmt: skip
    session.commit()
    chase.after_the_fight(session, fight)
    session.commit()
    return campaign_id


def state(session: Session, campaign_id: int, **changes) -> dict:
    now = chase._state(session, campaign_id)
    if changes:
        now.update(changes)
        chase._put(session, campaign_id, now)
        session.commit()
    return now


def dos(session: Session, campaign_id: int) -> list[str]:
    seen = chase.view(session, campaign_id)
    return [one["do"] for one in seen["choices"]] if seen else []


# --- The tables ---


def test_every_hurdle_can_be_taken_two_ways() -> None:
    for one in (*chase.STREETS, *chase.COUNTRY):
        for skill, label, dc in (one.first, one.second):
            assert skill in SKILL_ABILITIES and label and 10 <= dc <= 15, one.what
        assert one.first[0] != one.second[0]
    assert len(chase.STREETS) >= chase.ROUNDS and len(chase.COUNTRY) >= chase.ROUNDS


def test_the_speeds_are_of_foes_that_there_are() -> None:
    assert set(chase.SPEED) <= set(ENEMIES), set(chase.SPEED) - set(ENEMIES)
    assert set(ENEMIES) >= chase._NOT_ON_FOOT, chase._NOT_ON_FOOT - set(ENEMIES)
    assert not chase._NOT_ON_FOOT & set(chase.SPEED)


# --- The offer ---


def test_a_foe_who_runs_can_be_run_after(session: Session) -> None:
    campaign_id = ran(session)
    seen = chase.view(session, campaign_id)
    assert seen["stage"] == "offer" and seen["who"] == "Hodge" and 70 <= seen["gap"] <= 120
    assert dos(session, campaign_id) == ["start", "stop"]
    chase.go(session, campaign_id, "start")
    assert {"dash", "cut", "shout", "stop"} <= set(dos(session, campaign_id))


@pytest.mark.parametrize("key", ["harpy", "ghost", "young_green_dragon", "gelatinous_cube"])
def test_nobody_runs_after_what_flies_or_drifts(session: Session, key: str) -> None:
    assert chase.view(session, ran(session, key=key)) is None


def test_a_beast_has_no_name() -> None:
    assert (
        chase._called("Wolf 2") == "the wolf" and chase._called("Vessa One-Eye") == "Vessa One-Eye"
    )


def test_whoever_does_something_else_lets_them_go(session: Session) -> None:
    campaign_id = ran(session)
    chase.let_go(session, campaign_id)
    assert chase.view(session, campaign_id) is None


# --- After them ---


def test_caught_it_is_a_fight_again_with_the_wounds_they_had(session: Session) -> None:
    campaign_id = ran(session, hp=3)
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, gap=40)
    end = chase.go(session, campaign_id, "dash", dice=Always(20))
    assert end["over"] == "caught"
    fight = active_encounter(session, campaign_id)
    foe = next(one for one in session.exec(select(Combatant).where(Combatant.encounter_id == fight.id)).all() if one.side == "enemy")  # fmt: skip
    assert foe.name == "Hodge" and foe.current_hp == 3
    first = session.exec(select(Combatant).where(Combatant.name == "Hodge").order_by(Combatant.id)).first()  # fmt: skip
    assert "fled" not in json.loads(first.resources_json)
    assert session.exec(select(Turn.content).where(Turn.content.contains("by the collar"))).first()


def test_breath_runs_out_and_then_it_costs(session: Session) -> None:
    campaign_id = ran(session)
    chase.go(session, campaign_id, "start")
    hero = protagonist(session, campaign_id)
    for _round in range(5):  # 3 and +2 for Constitution
        state(session, campaign_id, gap=120, hurdle=None, round=1)
        chase.go(session, campaign_id, "dash", dice=Always(1))
    session.refresh(hero)
    assert "exhausted" not in hero.conditions_json
    state(session, campaign_id, gap=120, hurdle=None, round=1)
    chase.go(session, campaign_id, "dash", dice=Always(1))
    session.refresh(hero)
    assert json.loads(hero.resources_json)["exhaustion"] == 1
    assert chase._pace(hero) == 25


def test_an_arrow_can_end_it(session: Session) -> None:
    campaign_id = ran(session, hp=1, pack=("longbow",))
    chase.go(session, campaign_id, "start")
    end = chase.go(session, campaign_id, "shoot", dice=Always(20))
    assert end["over"] == "brought down" and not end["fight"]
    assert active_encounter(session, campaign_id) is None
    assert chase.view(session, campaign_id) is None


def test_no_bow_no_shot(session: Session) -> None:
    campaign_id = ran(session)
    chase.go(session, campaign_id, "start")
    assert "shoot" not in dos(session, campaign_id)
    with pytest.raises(ValidationError):
        chase.go(session, campaign_id, "shoot")


def test_a_hurdle_has_to_be_taken_first(session: Session) -> None:
    campaign_id = ran(session)
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, gap=80, hurdle=0)
    assert dos(session, campaign_id) == ["first", "second", "round"]
    chase.go(session, campaign_id, "round")
    assert state(session, campaign_id)["gap"] == 90
    state(session, campaign_id, gap=80, hurdle=3)
    hero = protagonist(session, campaign_id)
    chase.go(session, campaign_id, "first", dice=Always(1))
    session.refresh(hero)
    assert state(session, campaign_id)["gap"] == 105 and hero.current_hp == 39
    state(session, campaign_id, gap=80, hurdle=3)
    chase.go(session, campaign_id, "first", dice=Always(20))
    assert state(session, campaign_id)["gap"] == 80


def test_the_story_hears_what_was_in_the_way_and_no_numbers(session: Session) -> None:
    campaign_id = ran(session)
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, round=4, seen=[10, 0], gap=30, hurdle=None)
    chase.go(session, campaign_id, "dash", dice=Always(15))
    told = session.exec(select(Turn.content).where(Turn.content.startswith("A chase"))).one()
    assert told.startswith(
        "A chase, 4 rounds of it (geese; a cart backs out of a gateway, sideways)."
    )


def test_too_far_ahead_and_they_are_gone(session: Session) -> None:
    campaign_id = ran(session)
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, gap=235, speed=60)
    assert chase.go(session, campaign_id, "dash", dice=Always(15))["over"] == "lost"


def test_a_rogue_runs_three_times_as_far(session: Session) -> None:
    campaign_id = ran(session, klass="Rogue")
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, gap=200)
    chase.go(session, campaign_id, "twice", dice=Always(15))
    now = state(session, campaign_id)
    assert now["gap"] == 200 - 90 + 60 and now["spent"] == 2


def test_everybody_helps_once(session: Session) -> None:
    campaign_id = ran(session, companions=1)
    chase.go(session, campaign_id, "start")
    who = next(one["who"] for one in chase.view(session, campaign_id)["choices"] if one["do"] == "friend")  # fmt: skip
    state(session, campaign_id, gap=180)
    chase.go(session, campaign_id, "friend", who=who, dice=Always(15))
    assert state(session, campaign_id)["gap"] == 180 - 100 + 60
    assert "friend" not in dos(session, campaign_id)


def test_four_legs_are_better_than_two(session: Session) -> None:
    campaign_id = ran(session, place="The Blackpine Forest", pack=("longsword", "riding horse"))
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, gap=100)
    chase.go(session, campaign_id, "mount", dice=Always(15))
    now = state(session, campaign_id)
    assert now["gap"] == 100 - 15 + 60 and now["steed"] == "riding horse"
    assert "mount" not in dos(session, campaign_id)
    state(session, campaign_id, gap=230)
    chase.go(session, campaign_id, "dash", dice=Always(15))
    assert state(session, campaign_id)["gap"] == 230 - 120 + 60
    state(session, campaign_id, gap=230, spent=5)
    chase.go(session, campaign_id, "dash", dice=Always(15))
    assert not state(session, campaign_id)["steed"]


def test_nobody_rides_through_a_tavern(session: Session) -> None:
    campaign_id = ran(session, pack=("riding horse",))
    chase.go(session, campaign_id, "start")
    assert "mount" not in dos(session, campaign_id)


def test_nobody_shouts_for_the_watch_in_the_woods(session: Session) -> None:
    campaign_id = ran(session, place="The Blackpine Forest")
    chase.go(session, campaign_id, "start")
    assert "shout" not in dos(session, campaign_id)


# --- After you ---


@pytest.fixture
def hunted(monkeypatch):
    monkeypatch.setattr(chase, "_after_the_hero", lambda *_: True)


def test_who_runs_may_be_run_after(session: Session, hunted) -> None:
    campaign_id = ran(session, status="fled")
    seen = chase.view(session, campaign_id)
    assert seen["mode"] == "quarry" and seen["stage"] == "run"
    assert "right behind you" in chase.pressing(session, campaign_id)
    assert {"dash", "cut", "drop", "stand"} <= set(dos(session, campaign_id))


def test_out_of_sight_is_away(session: Session, hunted) -> None:
    campaign_id = ran(session, status="fled")
    state(session, campaign_id, gap=190, speed=20)
    assert chase.go(session, campaign_id, "dash", dice=Always(15))["over"] == "escaped"
    assert chase.pressing(session, campaign_id) == ""


def test_hiding_takes_a_lead_and_a_good_roll(session: Session, hunted) -> None:
    campaign_id = ran(session, status="fled")
    state(session, campaign_id, gap=40)
    assert "hide" not in dos(session, campaign_id)
    state(session, campaign_id, gap=90)
    chase.go(session, campaign_id, "hide", dice=Always(1))
    now = state(session, campaign_id)
    assert now["gap"] < 90
    state(session, campaign_id, gap=90, hurdle=None)
    assert chase.go(session, campaign_id, "hide", dice=Always(20))["over"] == "escaped"


def test_caught_or_tired_of_running_it_is_a_fight(session: Session, hunted) -> None:
    campaign_id = ran(session, status="fled")
    end = chase.go(session, campaign_id, "stand")
    assert end["over"] == "caught" and active_encounter(session, campaign_id) is not None


def test_somebody_with_a_grudge_always_comes_after_you(session: Session) -> None:
    campaign_id = make_party(session, companions=0)
    foe = Combatant(
        encounter_id=1,
        name="Vessa",
        side="enemy",
        max_hp=9,
        current_hp=9,
        armor_class=12,
        initiative=1,
    )
    nemesis._write(session, campaign_id, "made", name="Vessa", first="Vessa", kind="bandit", why="hates you", day=1, lessons=[], said="Vessa hates you.")  # fmt: skip
    assert chase._after_the_hero(session, campaign_id, [foe])


# --- Whether it is a fair race ---


def test_a_chase_can_go_either_way(session: Session) -> None:
    """Two runners who are as fast as each other: neither side has it for free."""
    ends: set[str] = set()
    for _time in range(40):
        campaign_id = ran(session)
        out = chase.go(session, campaign_id, "start")
        while "over" not in out:
            can = [one["do"] for one in out["choices"]]
            out = chase.go(session, campaign_id, "first" if "first" in can else random.choice(["dash", "cut"]))  # fmt: skip
        ends.add(out["over"])
        if ends >= {"caught", "lost"}:
            return
    raise AssertionError(f"40 chases, and all of them ended like this: {ends}")


def test_people_look_up_once(session: Session) -> None:
    campaign_id = ran(session)
    chase.go(session, campaign_id, "start")
    state(session, campaign_id, gap=200)
    chase.go(session, campaign_id, "shout", dice=Always(15))
    assert state(session, campaign_id)["gap"] == 200 - 90 + 60 and "shout" not in dos(session, campaign_id)  # fmt: skip


def test_a_story_move_waits_until_the_hero_is_safe(session: Session, hunted) -> None:
    from dndllm26.game.play import _not_while_hunted

    campaign_id = ran(session, status="fled")
    with pytest.raises(ConflictError):
        _not_while_hunted(session, campaign_id)
