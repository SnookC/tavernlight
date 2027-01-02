"""The town's own sheet, for two coppers: what the hero has done, as somebody tells it who wasn't there, who's looking for help, and whose boot has been
found. It takes no storyteller, costs next to nothing, and a town that has one is a town."""

from __future__ import annotations

from collections import Counter
import json
import random
import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import (
    Campaign,
    Character,
    Combatant,
    Encounter,
    GameEvent,
    Turn,
    WorldState,
)
from dndllm26.game import news_text as text
from dndllm26.game.clock import current_time, weather_for

BOUGHT = "news_bought"
PRICE = 2  # copper
EVERY = 3  # days between two issues
KNOWN_AFTER = 2  # jobs and stories that are over: then the hero has a name in this town


def _rows(session: Session, campaign_id: int, kinds: tuple[str, ...], since: int = 0) -> list[GameEvent]:  # fmt: skip
    return list(
        session.exec(
            select(GameEvent).where(
                GameEvent.campaign_id == campaign_id, col(GameEvent.event_type).in_(kinds), col(GameEvent.id) > since
            ).order_by(col(GameEvent.id))
        ).all()
    )  # fmt: skip


def _last_bought(session: Session, campaign_id: int) -> dict[str, Any] | None:
    rows = _rows(session, campaign_id, (BOUGHT,))
    return json.loads(rows[-1].payload_json) if rows else None


class _Deck:
    """What has stood in a sheet once doesn't stand in it twice."""

    def __init__(self, dice: random.Random) -> None:
        self.dice, self.left = dice, {}  # type: ignore[var-annotated]

    def draw(self, pairs: tuple[tuple[str, str], ...]) -> tuple[str, str]:
        left = self.left.get(pairs) or self.dice.sample(pairs, len(pairs))
        self.left[pairs] = left[1:]
        return left[0]


def _filled(pair: tuple[str, str], **facts: str) -> dict[str, str]:
    """“{WHO}” in a headline is written large, and “{Hero}” begins a sentence."""
    facts |= {f"{name[0].upper()}{name[1:]}": f"{what[:1].upper()}{what[1:]}" for name, what in list(facts.items())}  # fmt: skip
    facts |= {name.upper(): what.upper() for name, what in list(facts.items()) if name.islower()}
    headline, told = (re.sub(r"\{(\w+)\}", lambda one: facts.get(one[1], ""), part) for part in pair)  # fmt: skip
    return {"headline": headline, "text": told}


_MANY = {"wolf": "wolves", "man": "men", "woman": "women", "mummy": "mummies", "harpy": "harpies"}


def _named(foes: list[str]) -> str:
    counted = Counter(re.sub(r" \d+$", "", one) for one in foes)
    said = []
    for name, many in counted.items():
        *front, last = name.split()
        plural = _MANY.get(last.casefold(), f"{last}s")
        own = name[:1].isupper() and len(name.split()) > 1 and name.split()[-1][:1].isupper()
        said.append(name if own and many == 1 else f"{many} {' '.join([*front, plural]).lower()}" if many > 1 else f"{'an' if name[:1].lower() in 'aeiou' else 'a'} {name.lower()}")  # fmt: skip
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}"


def _of_the_hero(session: Session, campaign_id: int, since: int, deck: _Deck) -> list[dict[str, str]]:  # fmt: skip
    """What there's to tell of them since the last sheet, the newest first."""
    from dndllm26.game.jobs import PAID, TAKEN

    hero = session.exec(
        select(Character).where(Character.campaign_id == campaign_id, Character.role == "protagonist")
    ).first()  # fmt: skip
    over = _rows(session, campaign_id, ("quest_completed",))
    known = bool(hero) and len(over) >= KNOWN_AFTER
    name = hero.name if hero and known else "a stranger"
    jobs = {json.loads(one.payload_json)["title"]: json.loads(one.payload_json) for one in _rows(session, campaign_id, (TAKEN,))}  # fmt: skip
    told: list[dict[str, str]] = []
    had: set[str] = set()
    for row in reversed(_rows(session, campaign_id, (PAID, "quest_completed", "fortune_passed"), since)):  # fmt: skip
        one = json.loads(row.payload_json or "{}")
        title = str(one.get("title") or "")
        if row.event_type == "fortune_passed":
            told.append(_filled(deck.draw(text.NEW_MONEY), who=one["name"], hero=name))
        elif not title or title in had:
            continue
        elif title in jobs:
            had.add(title)
            told.append(_filled(deck.draw(text.JOB_DONE), who=jobs[title]["who"], title=title, hero=name))  # fmt: skip
        elif row.event_type == "quest_completed":
            had.add(title)
            told.append(_filled(deck.draw(text.STORY_DONE), title=title, hero=name))
    return told[:3]


def _fights(session: Session, campaign_id: int, name: str, seen: int, deck: _Deck) -> list[dict[str, str]]:  # fmt: skip
    won = session.exec(
        select(Encounter).where(Encounter.campaign_id == campaign_id, Encounter.status == "victory", col(Encounter.id) > seen)
        .order_by(col(Encounter.id).desc())
    ).first()  # fmt: skip
    if won is None:
        return []
    foes = session.exec(
        select(Combatant.name).where(Combatant.encounter_id == won.id, Combatant.side == "enemy")
    ).all()
    return [_filled(deck.draw(text.FOUGHT), foes=_named(list(foes)), hero=name)] if foes else []


def _about_town(session: Session, campaign_id: int, day: int, deck: _Deck) -> list[dict[str, str]]:  # fmt: skip
    from dndllm26.game.crime import trade
    from dndllm26.game.evening.feasts import coming
    from dndllm26.game.nemesis import everybody

    told = []
    if trade.heat(trade.read(session, campaign_id), trade.town(session, campaign_id), day) >= 1:
        told.append(_filled(deck.draw(text.BURGLARY)))
    grudges = everybody(session, campaign_id)
    if grudges and not grudges[-1].ended:
        told.append(_filled(deck.draw(text.SEEN_AGAIN), who=grudges[-1].name))
    feast, days = coming(campaign_id, day)
    if days <= 4:
        told.append(_filled(text.FEAST_SOON, feast=feast.name, days=f"{days} day{'s' if days > 1 else ''}"))  # fmt: skip
    return told


def _sheet(session: Session, campaign_id: int) -> dict[str, Any]:
    """Today's issue. The same for three days, except that what the hero does gets into it."""
    from dndllm26.game.jobs import jobs_view

    campaign = session.get(Campaign, campaign_id)
    day, _hour = current_time(session, campaign_id)
    issue = (day - 1) // EVERY
    place = _town_name(session, campaign_id, campaign.setting if campaign else "")
    steady = random.Random(f"news:{campaign_id}:{place}")
    dice = random.Random(f"news:{campaign_id}:{place}:{issue}")
    deck = _Deck(dice)
    before = _last_bought(session, campaign_id) or {"upto": 0, "fights": 0}
    hero = session.exec(
        select(Character.name).where(Character.campaign_id == campaign_id, Character.role == "protagonist")
    ).first()  # fmt: skip
    over = len(_rows(session, campaign_id, ("quest_completed",)))
    name = hero if hero and over >= KNOWN_AFTER else "a stranger"
    stories = [
        *_of_the_hero(session, campaign_id, int(before["upto"]), deck),
        *_fights(session, campaign_id, name, int(before["fights"]), deck),
        *_about_town(session, campaign_id, day, deck),
    ][:4]  # fmt: skip
    general = [
        {"headline": one[0], "text": one[1]} for one in dice.sample(text.GENERAL, len(text.GENERAL))
    ]
    stories += general[: max(2, 5 - len(stories))]
    wanted = [
        f"{one['pitch']} Ask for {one['who']}."
        for one in jobs_view(session, campaign_id)["offers"][:3]
    ]
    writer, signed = dice.choice(text.LETTERS)
    about, advice = dice.choice(text.ADVICE)
    title = " ".join(filter(None, ("The", place, steady.choice(text.NAMES))))
    return {
        "title": title, "motto": steady.choice(text.MOTTOES), "issue": issue, "day": day, "number": 400 + steady.randrange(900) + issue,
        "stories": stories, "wanted": wanted, "notices": dice.sample(text.NOTICES, 5),
        "letter": {"text": writer, "signed": signed}, "advice": {"headline": about, "text": advice}, "weather": weather_for(campaign_id, day),
    }  # fmt: skip


_OF = re.compile(
    r"\b(?:[Tt]own|[Cc]ity|[Vv]illage|[Pp]ort|[Hh]amlet|[Mm]arket) of ((?:[A-Z][\w'’-]+ ?){1,2})"
)


def _town_name(session: Session, campaign_id: int, setting: str) -> str:
    from dndllm26.game.townmap import name_of

    state = session.exec(select(WorldState.current_location).where(WorldState.campaign_id == campaign_id)).first()  # fmt: skip
    found = _OF.search(f"{state or ''} {setting}")
    name = name_of(session, campaign_id, setting) or (found[1].strip() if found else "")
    return re.sub(r"^(?:The |Town of |City of |Village of )", "", name)


def _here(session: Session, campaign_id: int) -> bool:
    """Whether there's a town around the hero that would have one."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.rumours import people_about
    from dndllm26.game.townmap import _in_town

    return not active_encounter(session, campaign_id) and _in_town(session, campaign_id) and people_about(session, campaign_id)  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """For the journal: the sheet that lies there, and the one that has been read last."""
    last = _last_bought(session, campaign_id)
    if not _here(session, campaign_id):
        return {"sale": None, "sheet": last["sheet"]} if last else None
    now = _sheet(session, campaign_id)
    fresh = last is None or (last["sheet"]["issue"], last["sheet"]["title"]) != (now["issue"], now["title"])  # fmt: skip
    return {
        "sale": {"title": now["title"], "headline": now["stories"][0]["headline"], "price": f"{PRICE} cp"} if fresh else None,
        "sheet": last["sheet"] if last else None,
    }  # fmt: skip


def buy(session: Session, campaign_id: int) -> dict[str, Any]:
    """Two coppers into the boy's hand. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.market import purse_copper

    offer = view(session, campaign_id)
    if not offer or not offer["sale"]:
        raise ConflictError("There's nothing new to read here. The next sheet comes out in a day or three.")  # fmt: skip
    hero = session.exec(
        select(Character).where(Character.campaign_id == campaign_id, Character.role == "protagonist")
    ).one()  # fmt: skip
    if purse_copper(hero) < PRICE:
        raise ConflictError(f"The sheet costs {PRICE} cp, and the boy doesn't give credit.")
    sheet = _sheet(session, campaign_id)
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [], [f"{PRICE} cp"])
    )
    session.add(hero)
    newest = session.exec(
        select(GameEvent.id).where(GameEvent.campaign_id == campaign_id).order_by(col(GameEvent.id).desc())
    ).first()  # fmt: skip
    fight = session.exec(
        select(Encounter.id).where(Encounter.campaign_id == campaign_id).order_by(col(Encounter.id).desc())
    ).first()  # fmt: skip
    add_event(session, campaign_id, BOUGHT, {"sheet": sheet, "upto": newest or 0, "fights": fight or 0})  # fmt: skip
    session.add(
        Turn(campaign_id=campaign_id, speaker="System", content=f"You buy {sheet['title'].replace('The ', 'the ', 1)} for {PRICE} cp.")
    )  # fmt: skip
    return sheet


_ASKS = re.compile(
    r"\b(?:news ?(?:sheet|paper)s?|newspapers?|broadsheet|headlines?|(?:any|what's the|the latest|what) news|what's new|read the (?:paper|sheet|news))\b", re.I
)  # fmt: skip


def in_short(session: Session, campaign_id: int) -> tuple[str, ...]:
    """For the storyteller: what people here have read this morning."""
    if not _here(session, campaign_id):
        return ()
    now = _sheet(session, campaign_id)
    return (now["title"], *(f"{one['headline']}: {one['text']}" for one in now["stories"][:3]))


def news_line(action: str, known: tuple[str, ...]) -> str:
    if not known or not _ASKS.search(action.replace("’", "'")):
        return ""
    return (
        f"{known[0]}, the town's own sheet, has this in it today, and whoever is asked for news talks of one or two of these, in their own words and with an opinion: "
        f"{' / '.join(known[1:])}"
    )
