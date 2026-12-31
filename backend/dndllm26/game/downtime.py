"""Downtime: a few days in a safe place spent working a trade, brewing healing potions,
carousing or researching. The days pass, the party sleeps every night, and the GM hears what
came of it."""

from __future__ import annotations

import json
import re

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.dice import RandomSource
from dndllm26.game.inventory import apply_inventory_changes, parse_entry
from dndllm26.game.skills import skill_bonus

MAX_DAYS = 7
ACTIVITIES = ("work", "brew", "carouse", "research", "wait", "craft", "learn")
LONGEST = {"work": 28, "wait": 28, "craft": 28, "learn": 28}  # the others take what a week holds
POTION_COST_GP = 25  # half a healing potion's 50 gp price, for the herbs
CAROUSE_GP_PER_DAY = 5
WORK_SKILLS = ("Athletics", "Performance", "Sleight of Hand", "Persuasion", "Survival")
BREW_DC = 10
CAROUSE_DC = 15
RESEARCH_DC = 12


def _gold(character: Character) -> int:
    """Total coin in gold pieces (rounded down)."""
    values = {"pp": 1000, "gp": 100, "ep": 50, "sp": 10, "cp": 1}
    copper = 0
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if parsed and parsed[0] in values:
            copper += values[parsed[0]] * parsed[1]
    return copper // 100


def _change(character: Character, gained: list[str], lost: list[str]) -> None:
    character.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(character.inventory_json or "[]"), gained, lost)
    )


def _check(character: Character, skill: str, dice: RandomSource | None) -> tuple[int, int]:
    from dndllm26.game.plain_checks import skill_check

    total, roll, _shown = skill_check(character, skill, dice)
    return roll, total


def _work(hero: Character, days: int, dice: RandomSource | None) -> tuple[str, bool]:
    skill = max(WORK_SKILLS, key=lambda name: skill_bonus(hero, name))
    roll, total = _check(hero, skill, dice)
    if total >= 21:
        pay, unit, how = 4 * days, "gp", "Word gets around and the work pays handsomely"
    elif total >= 15:
        pay, unit, how = 2 * days, "gp", "The work goes well"
    elif total >= 10:
        pay, unit, how = days, "gp", "Honest work at an honest wage"
    else:
        pay, unit, how = days, "sp", "Only odd jobs turn up"
    _change(hero, [f"{pay} {unit}"], [])
    return (
        f"{hero.name} spends {days} day{'s' if days > 1 else ''} working ({skill} {roll} → "
        f"{total}). {how}: {pay} {unit} earned.",
        total >= 10,
    )


def _brew(hero: Character, days: int, dice: RandomSource | None) -> tuple[str, bool]:
    cost = POTION_COST_GP * days
    if _gold(hero) < cost:
        raise ValidationError(
            f"Brewing {days} healing potion{'s' if days > 1 else ''} takes {cost} gp of herbs."
        )
    roll, total = _check(hero, "Medicine", dice)
    made = days if total >= BREW_DC else days // 2
    _change(
        hero,
        [f"{made} healing potion{'s' if made > 1 else ''}"] if made else [],
        [f"{cost} gp"],
    )
    outcome = (
        f"brews {made} healing potion{'s' if made > 1 else ''}"
        if made == days
        else f"botches part of the batch and brews only {made} healing potion{'s' if made != 1 else ''}"
    )
    return (
        f"{hero.name} spends {cost} gp on herbs and {days} day{'s' if days > 1 else ''} at the "
        f"kettle (Medicine {roll} → {total} vs DC {BREW_DC}) and {outcome}.",
        made == days,
    )


def _carouse(
    session: Session, campaign_id: int, hero: Character, days: int, dice: RandomSource | None
) -> tuple[str, bool]:
    cost = CAROUSE_GP_PER_DAY * days
    if _gold(hero) < cost:
        raise ValidationError(f"{days} day{'s' if days > 1 else ''} of carousing costs {cost} gp.")
    roll, total = _check(hero, "Persuasion", dice)
    _change(hero, [], [f"{cost} gp"])
    span = f"{days} night{'s' if days > 1 else ''}"
    if total >= CAROUSE_DC:
        from dndllm26.game.inspiration import award_inspiration

        session.add(hero)
        session.flush()
        award_inspiration(session, campaign_id, "the toast of the town after a night out")
        return (
            f"{hero.name} spends {cost} gp on {span} of carousing (Persuasion {roll} → {total} vs "
            f"DC {CAROUSE_DC}): good company, a friend or two made, and the hero comes away in "
            "high spirits. The GM may bring one of those new friends into the story.",
            True,
        )
    return (
        f"{hero.name} spends {cost} gp on {span} of carousing (Persuasion {roll} → {total} vs "
        f"DC {CAROUSE_DC}) and has little to show for it but a sore head.",
        False,
    )


def _research(
    hero: Character, days: int, topic: str, dice: RandomSource | None
) -> tuple[str, bool]:
    roll, total = _check(hero, "Investigation", dice)
    total += days - 1  # more days, more to go on
    span = f"{days} day{'s' if days > 1 else ''}"
    if total >= RESEARCH_DC:
        return (
            f"{hero.name} spends {span} asking around and poring over records about {topic} "
            f"(Investigation {roll}, {total} with the time spent, vs DC {RESEARCH_DC}) and turns "
            f"up a real lead. GM: share one true, useful piece of knowledge about {topic}.",
            True,
        )
    return (
        f"{hero.name} spends {span} looking into {topic} (Investigation {roll}, {total} with the "
        f"time spent, vs DC {RESEARCH_DC}) but finds nothing solid.",
        False,
    )


_DOING = {
    "work": "working",
    "brew": "brewing potions",
    "carouse": "carousing",
    "research": "researching",
    "wait": "letting the days go by",
    "home": "at the hero's own bastion",
    "craft": "at the workbench",
    "learn": "learning a trade",
}


def time_passed(session: Session, campaign_id: int) -> str:
    """'4 days of downtime (working)' when downtime happened since the GM last told a scene."""
    from sqlmodel import col

    from dndllm26.db.models import GameEvent

    last = session.exec(
        select(GameEvent)
        .where(
            GameEvent.campaign_id == campaign_id,
            col(GameEvent.event_type).in_(["downtime", "dm_response"]),
        )
        .order_by(col(GameEvent.id).desc())
    ).first()
    if last is None or last.event_type != "downtime":
        return ""
    payload = json.loads(last.payload_json)
    days = int(payload.get("days", 1))
    doing = _DOING.get(str(payload.get("activity")), "busy")
    return f"{days} day{'s' if days != 1 else ''} of downtime ({doing})"


_COUNTS = {word: n for n, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen".split()
)} | {"a": 1, "an": 1, "the": 1, "another": 1, "a full": 1, "a whole": 1, "the next": 1, "the whole": 1, "the rest of the": 1, "a few": 3, "a couple of": 2,
      "several": 4}  # fmt: skip
_COUNT = rf"(?P<n>\d{{1,2}}|{'|'.join(sorted(_COUNTS, key=len, reverse=True))})"
_SPAN = re.compile(
    rf"\b(?:(?P<for>for)|(?P<spend>spend(?:ing)?)|(?P<wait>wait(?:ing)?|until)) (?:about |around |the next |the )?"
    rf"{_COUNT} (?P<unit>days?|weeks?|fortnight|month)\b(?! (?:ago|old|from|away|walk|ride|journey|trip))",
    re.I,
)  # fmt: skip
_LIVES = (
    ("research", r"research\w*|stud(?:y|ies|ying)|dig(?:ging)? through|read(?:ing)?"),
    ("carouse", r"carous\w*|drink(?:ing)?|party(?:ing)?|celebrat\w*|feast(?:ing)?"),
    ("work", r"work(?:s|ing)?|labor|labour|help(?:s|ing)? out|perform(?:ing)?|run(?:ning)? (?:the|my)|serv(?:e|ing)|"
             r"mind(?:ing)? (?:the|my)|look(?:ing)? after (?:the|my)|tend(?:ing)?|apprentice|earn(?:ing)?|learn(?:ing)?"),
    ("wait", r"wait(?:s|ing)?|rest(?:s|ing)?|stay(?:s|ing)?|sleep(?:ing)?|lie low|lay low|relax\w*|recover\w*|"
             r"train(?:ing)?|practi[cs]\w*|live|spend|let the|take it easy|heal(?:ing)?|settle"),
)  # fmt: skip
_NOT_NOW = re.compile(
    r"\?|\b(?:pay|rent|hire|suppl(?:y|ies)|rations?|provisions?|food|promise|offer|ask|asks|if|will you|"
    r"could|would|travel|walk|ride|sail|march|journey|(?:every|each) (?:day|night|week|month|morning|evening|time))\b", re.I,
)  # fmt: skip


def days_in(sentence: str) -> int:
    """How many days a sentence says it takes: "for two weeks" is fourteen, no span is none."""
    span = _SPAN.search(sentence)
    if span is None:
        return 0
    count = span["n"].casefold()
    n = int(count) if count.isdigit() else _COUNTS[count]
    return n * {"d": 1, "w": 7, "f": 14, "m": 28}[span["unit"][0].casefold()]


def long_move(action: str) -> tuple[str, int]:
    """ "I work at his stall for a week": what kind of downtime a move is, and how many days."""
    for sentence in re.split(r"(?<=[.!?])\s+", re.sub(r"[\"“][^\"”]*[\"”]", " ", action)):
        days = days_in(sentence)
        if not days or _NOT_NOW.search(sentence):
            continue
        doing = next(
            (kind for kind, words in _LIVES if re.search(rf"\b(?:{words})\b", sentence, re.I)), ""
        )
        if not doing:
            continue
        return doing, min(days, LONGEST.get(doing, MAX_DAYS))
    return "", 0


def spend_days_in_words(session: Session, campaign_id: int, action: str) -> bool:
    """The move itself takes days, and the hero is somewhere they can: then those days pass, the
    way they do in the Downtime window. Returns whether they did. No commit of its own."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import settled

    activity, days = long_move(action)
    if not days or active_encounter(session, campaign_id) or not settled(session, campaign_id):
        return False
    if activity == "carouse" and _hero_gold(session, campaign_id) < CAROUSE_GP_PER_DAY * days:
        activity = "wait"
    if activity == "research":
        topic = action
    else:
        topic = ""
    try:
        spend_downtime(session, campaign_id, activity, days, topic=topic, in_a_move=True)
    except (ConflictError, ValidationError):
        return False
    return True


def _hero_gold(session: Session, campaign_id: int) -> int:
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    return _gold(hero) if hero else 0


def spend_downtime(
    session: Session,
    campaign_id: int,
    activity: str,
    days: int,
    *,
    topic: str = "",
    dice: RandomSource | None = None,
    in_a_move: bool = False,
) -> dict[str, object]:
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import (
        _require_idle,
        settled,
        playable_campaign,
        rest_party,
    )

    if activity not in ACTIVITIES:
        raise ValidationError("Choose work, brew, carouse, research or wait.")
    most = LONGEST.get(activity, MAX_DAYS)
    if not 1 <= days <= most:
        raise ValidationError(f"Downtime lasts from 1 to {most} days.")
    before = topic
    topic = " ".join(topic.split())[:120]
    if activity == "research" and not topic:
        raise ValidationError("Say what you want to research.")
    if not settled(session, campaign_id):
        raise ConflictError(
            "Downtime needs a safe place in a settlement: an inn, a temple, a home, a town."
        )
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None or hero.current_hp <= 0:
        raise ConflictError("The hero needs to be on their feet for downtime.")
    playable_campaign(session, campaign_id)
    if not in_a_move:
        _require_idle(session, campaign_id)
    from dndllm26.game.combat import active_encounter

    if active_encounter(session, campaign_id) is not None:
        raise ConflictError("Not in the middle of a fight.")
    if activity == "work":
        note, success = _work(hero, days, dice)
    elif activity == "brew":
        note, success = _brew(hero, days, dice)
    elif activity == "carouse":
        note, success = _carouse(session, campaign_id, hero, days, dice)
    elif activity in {"craft", "learn"}:
        from dndllm26.game.crafting import worked

        note, success = worked(hero, activity, days, before)
    elif activity == "wait":
        span = "a day" if days == 1 else f"{days} days"
        note, success = f"{hero.name} lets {span} go by.", True
    else:
        note, success = _research(hero, days, topic, dice)
    session.add(hero)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=f"Downtime: {note}"))
    from dndllm26.game.campaigns import add_event

    add_event(
        session,
        campaign_id,
        "downtime",
        {
            "activity": activity,
            "days": days,
            "success": success,
            "topic": topic if activity == "research" else "",
        },  # fmt: skip
    )
    session.flush()
    events = rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=in_a_move,
                        nights=max(1, days))  # fmt: skip
    for _ in range(days - 1):
        sleep_until_morning(session, campaign_id)
    if not in_a_move:
        session.commit()
    return {"activity": activity, "days": days, "success": success, "note": note, "events": events}
