"""The feasts of the year. There's one every twenty days, in every town. The story hears of it, some of them
make the pit or the dice pay double, and on the day itself the hero may enter one of two contests: three
rounds against three others, each round either steadily or all out."""

from __future__ import annotations

import random
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.game.dice import RandomSource
from dndllm26.game.evening.calendar import BY_KEY, FEASTS, Contest, Feast
from dndllm26.game.evening.common import (
    among_people,
    check,
    coins,
    d,
    hero_of,
    keep,
    latest,
    tell,
)
from dndllm26.game.plain_checks import check_bonus

ENTERED, WON = "feast_contest", "feast_won"
FIRST, EVERY = 7, 20
YEAR = EVERY * len(FEASTS)
ROUNDS = 3
STUMBLES = 3  # going all out: either die this low, and the round is lost
RIVALS = (
    "Jessamine Pike", "Old Tolliver", "The Miller's Second Son", "Corporal Dunn", "Nan Applegarth", "Little Osk",
    "Father Emmerich", "Two-Hats Barnaby", "Sigrun the Dyer", "The Innkeeper's Niece", "Wat Tallow", "A Man Called Goose",
)  # fmt: skip
GIFTS = {
    "pit": "The pit pays double purses tonight.",
    "dice": "At the dice table a 21 pays double tonight.",
    "": "",
}
_PLACES = {1: "first", 2: "second", 3: "third", 4: "last"}


def on(campaign_id: int, day: int) -> Feast | None:
    """What is kept on that day. Every story's year begins somewhere else in the calendar."""
    since = day - FIRST
    if since < 0 or since % EVERY:
        return None
    return FEASTS[(since // EVERY + 7 * campaign_id) % len(FEASTS)]


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def today(session: Session, campaign_id: int) -> Feast | None:
    return on(campaign_id, _day(session, campaign_id))


def coming(campaign_id: int, day: int) -> tuple[Feast, int]:
    """The next one after today, and how many days it is until then."""
    for days in range(1, EVERY + FIRST + 1):
        feast = on(campaign_id, day + days)
        if feast is not None:
            return feast, days
    raise RuntimeError("The calendar has a hole in it")


def gift(session: Session, campaign_id: int) -> str:
    feast = today(session, campaign_id)
    return feast.gift if feast else ""


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def announce(session: Session, campaign_id: int) -> None:
    """On the morning of a feast, for whoever is in town. No commit."""
    feast = today(session, campaign_id)
    if feast and among_people(session, campaign_id):
        extra = f" {GIFTS[feast.gift]}" if feast.gift else ""
        tell(
            session, campaign_id,
            f"Today is {feast.name}: {feast.kept}. There are two contests, and you may enter one: {feast.contests[0].title} "
            f"({feast.contests[0].skill}) or {feast.contests[1].title} ({feast.contests[1].skill}).{extra}",
        )  # fmt: skip


def line_for(session: Session, campaign_id: int) -> str:
    """For the storyteller: today's feast, or tomorrow's."""
    if not among_people(session, campaign_id):
        return ""
    if feast := today(session, campaign_id):
        return (
            f"Today is {feast.name}, a feast that every town keeps: {feast.kept}. It's going on all around; show it in passing "
            "where it fits, and don't let it push aside what the player is doing."
        )
    feast, days = coming(campaign_id, _day(session, campaign_id))
    return f"Tomorrow is {feast.name}, a feast: {feast.eve}." if days == 1 else ""


# --- The contest --------------------------------------------------------------------------------------


def _state(session: Session, campaign_id: int) -> dict[str, Any]:
    state = latest(session, campaign_id, ENTERED)
    return state if state.get("day") == _day(session, campaign_id) else {}


def _rivals(campaign_id: int, day: int, level: int) -> list[dict[str, Any]]:
    dice = random.Random(f"feast:{campaign_id}:{day}")
    names = dice.sample(RIVALS, 3)
    return [
        {"name": name, "bonus": bonus + level // 3, "points": []}
        for name, bonus in zip(names, (1, 3, 5), strict=True)
    ]


def _standing(state: dict[str, Any], hero: str) -> list[dict[str, Any]]:
    rows = [{"name": hero, "points": sum(one["points"] for one in state["mine"]), "you": True}]
    rows += [
        {"name": one["name"], "points": sum(one["points"]), "you": False} for one in state["rivals"]
    ]
    # A tie goes to the hero: the crowd likes a stranger.
    return sorted(rows, key=lambda one: (-one["points"], not one["you"]))


def _prize(level: int, place: int) -> int:
    return {1: 10 * (level + 1), 2: 5 * (level + 1), 3: level + 1}.get(place, 0)


def _card(contest: Contest, bonus: int) -> dict[str, Any]:
    return {"title": contest.title, "skill": contest.skill, "bonus": bonus, "what": contest.what,
            "stages": list(contest.stages)}  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, Any]:
    hero = hero_of(session, campaign_id)
    feast, day = today(session, campaign_id), _day(session, campaign_id)
    ahead, days = coming(campaign_id, day)
    here = among_people(session, campaign_id)
    seen: dict[str, Any] = {
        "here": here, "today": None, "next": {"name": ahead.name, "days": days}, "contest": None,
        "prize": _prize(hero.level, 1) if hero else 0,
    }  # fmt: skip
    if feast is None or hero is None:
        return seen
    seen["today"] = {
        "name": feast.name, "kept": _up(feast.kept), "gift": GIFTS[feast.gift], "keepsake": feast.keepsake,
        "contests": [_card(one, check_bonus(hero, one.skill)) for one in feast.contests],
    }  # fmt: skip
    state = _state(session, campaign_id)
    if state:
        seen["contest"] = {
            "which": state["contest"], "round": len(state["mine"]), "mine": state["mine"],
            "standing": _standing(state, hero.name), "place": state.get("place"), "gold": state.get("gold", 0),
        }  # fmt: skip
    return seen


def go(
    session: Session, campaign_id: int, contest: int, how: str, *, dice: RandomSource | None = None
) -> dict[str, Any]:
    """One round of a contest; the first one enters it."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    feast, hero = today(session, campaign_id), hero_of(session, campaign_id)
    if feast is None or hero is None:
        raise ConflictError("There's no feast today.")
    if not among_people(session, campaign_id) or active_encounter(session, campaign_id):
        raise ConflictError("The feast is in town, and you aren't.")
    if how not in {"steady", "all_out"}:
        raise ValidationError("Steady, or all out.")
    if contest not in {0, 1}:
        raise NotFoundError("There's no such contest.")
    day = _day(session, campaign_id)
    state = _state(session, campaign_id) or {
        "day": day, "feast": feast.key, "contest": contest, "mine": [],
        "rivals": _rivals(campaign_id, day, hero.level),
    }  # fmt: skip
    if state["contest"] != contest:
        raise ConflictError("One contest a feast, and you've picked yours.")
    if state.get("place"):
        raise ConflictError("That contest is over.")
    skill = BY_KEY[state["feast"]].contests[contest].skill
    state["mine"].append(_round(hero, skill, how, dice))
    for rival in state["rivals"]:
        rival["points"].append(d(20, dice) + int(rival["bonus"]))
    if len(state["mine"]) == ROUNDS:
        _finish(session, campaign_id, feast, state)
    keep(session, campaign_id, ENTERED, state, alone=True)
    session.commit()
    return view(session, campaign_id)


def _round(hero: Any, skill: str, how: str, dice: RandomSource | None) -> dict[str, Any]:
    if how == "steady":
        points, shown = check(hero, skill, dice)
        return {"how": how, "points": max(0, points), "shown": shown}
    rolls = [d(20, dice), d(20, dice)]
    if min(rolls) <= STUMBLES:
        return {"how": how, "points": 0, "shown": f"{rolls[0]} and {rolls[1]}: a stumble, and the round is gone"}  # fmt: skip
    bonus = check_bonus(hero, skill)
    points = max(rolls) + bonus
    sign = "+" if bonus >= 0 else "−"
    return {"how": how, "points": max(0, points),
            "shown": f"{skill}, the better of {rolls[0]} and {rolls[1]} {sign} {abs(bonus)} = {points}"}  # fmt: skip


def _finish(session: Session, campaign_id: int, feast: Feast, state: dict[str, Any]) -> None:
    import json

    from dndllm26.game.inspiration import award_inspiration
    from dndllm26.game.inventory import apply_inventory_changes

    hero = hero_of(session, campaign_id)
    assert hero is not None
    standing = _standing(state, hero.name)
    place = next(at for at, one in enumerate(standing, start=1) if one["you"])
    gold = _prize(hero.level, place)
    state["place"], state["gold"] = place, gold
    coins(hero, gold)
    title = feast.contests[int(state["contest"])].title
    line = f"{feast.name}. {title}: {hero.name} comes {_PLACES[place]}"
    if place == 1:
        hero.inventory_json = json.dumps(
            apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [feast.keepsake], []),
            ensure_ascii=False,
        )
        line += f", ahead of {standing[1]['name']}, and wins {gold:,} gp and the {feast.keepsake}."
    elif gold:
        line += f", behind {standing[0]['name']}, and gets {gold:,} gp."
    else:
        line += f". {standing[0]['name']} wins, and stands everybody a drink."
    session.add(hero)
    session.flush()
    tell(session, campaign_id, line)
    if place == 1:
        from dndllm26.game.deeds import award_deeds

        award_inspiration(session, campaign_id, f"first place in {title}")
        keep(session, campaign_id, WON, {"feast": feast.key, "contest": title})
        award_deeds(session, campaign_id)
