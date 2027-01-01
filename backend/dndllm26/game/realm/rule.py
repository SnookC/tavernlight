"""Holding a land: what a week does to it, who comes to the door, what's built, and what it makes of its holder.

There are three things to keep an eye on, each from 0 to 10. Grain goes up in autumn and down in winter. Order slips by
itself. Love has to be earned. Somebody comes every week, with a quarrel, a letter or a pig, and whatever's decided has its
price somewhere. When one of the three is nearly gone, that is who comes next.

None of it is in the rules, except that every roll is a check like any other, and every fight a fight."""

from __future__ import annotations

import random
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Encounter
from dndllm26.game.dice import RandomSource
from dndllm26.game.evening.common import coins, hero_of, into_the_pack, keep, latest
from dndllm26.game.realm import war
from dndllm26.game.realm.lands import LAND, LANDS, RANKS, WORK, WORKS, Land, Rank
from dndllm26.game.realm.petitions import PETITION, PETITIONS, Petition, So

STATE, LOG = "realm", "realm_log"
FROM_LEVEL = 5  # as with a bastion: nobody gives a chair to somebody they've never heard of
WAITS = 3  # weeks that anybody stands in the hall with a hat in both hands
LOW = 1.5  # nearly gone
TAXES = {
    "light": ("Light", 0.6, 0.15, "People like you for it"),
    "fair": ("Fair", 1.0, 0.0, "People don't talk about it"),
    "heavy": ("Heavy", 1.5, -0.35, "People talk about it"),
}
SEASONS = ("spring", "summer", "autumn", "winter")
GRAIN = {"spring": -0.15, "summer": -0.05, "autumn": 0.9, "winter": -0.55}
METERS = ("love", "order", "grain")


# --- What is written down -------------------------------------------------------------------------------


def read(session: Session, campaign_id: int) -> dict[str, Any]:
    """The land as it stands, with the last fight already counted."""
    state = latest(session, campaign_id, STATE)
    if state and state.get("fight"):
        _count_the_fight(session, campaign_id, state)
    return state


def _put(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    keep(session, campaign_id, STATE, state, alone=True)


def _logged(session: Session, campaign_id: int, what: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, LOG, {"what": what, "day": _day(session, campaign_id), **facts})
    session.flush()


def _tell(session: Session, campaign_id: int, line: str) -> None:
    from dndllm26.game.evening.common import tell

    tell(session, campaign_id, line)


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def season_of(day: int) -> str:
    """The year's as long as its feasts are (evening/calendar.py), and begins in spring."""
    from dndllm26.game.evening.feasts import YEAR

    return SEASONS[(day % YEAR) * 4 // YEAR]


def _note(state: dict[str, Any], line: str) -> None:
    state["log"] = [*state["log"], line][-12:]


def name_of(state: dict[str, Any]) -> str:
    return str(state.get("name") or LAND[state["land"]].name)


def rank_of(state: dict[str, Any]) -> Rank:
    return RANKS[min(len(RANKS) - 1, int(state.get("rank", 0)))]


def title_of(state: dict[str, Any]) -> str:
    rank = rank_of(state)
    return rank.she if state.get("style") == "she" else rank.he


def _clamp(value: float) -> float:
    return round(max(0.0, min(10.0, value)), 2)


def a_week(state: dict[str, Any]) -> int:
    """What a week of fair taxes brings: what every sum in the land is measured by."""
    return max(10, round(state["folk"] * 0.1))


def takings(state: dict[str, Any]) -> int:
    """What this week's taxes do bring."""
    roads = sum(WORK[key].keeps == "tax" for key in state["works"])
    return round(a_week(state) * TAXES[state["tax"]][1] * (0.5 + state["order"] / 10) * (1 + roads / 3))  # fmt: skip


def price_of(state: dict[str, Any], key: str) -> int:
    """A wall round nine villages is longer than one round three."""
    return max(50, round(WORK[key].cost * max(0.5, state["folk"] / 1000) / 10) * 10)


# --- Getting one -----------------------------------------------------------------------------------------


def _has_the_valley(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.holdings import owned

    return any(one.key == "valley" for one, _bad in owned(session, campaign_id))


def _price(session: Session, campaign_id: int, land: Land) -> int:
    return 0 if land.key == "roe" and _has_the_valley(session, campaign_id) else land.price


def _ready(session: Session, campaign_id: int) -> Character:
    """On their feet, with nobody swinging at them, and where a messenger can find them."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign, settled

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    hero = hero_of(session, campaign_id)
    if hero is None or hero.current_hp <= 0:
        raise ConflictError("The hero needs to be on their feet for this.")
    if not settled(session, campaign_id):
        raise ConflictError("No messenger finds you out here. Wait until you're among people.")
    return hero


def _purse(hero: Character) -> int:
    from dndllm26.game.market import purse_copper

    return purse_copper(hero) // 100


def take(session: Session, campaign_id: int, key: str, style: str = "he") -> str:
    """The chair, and everything that comes with it."""
    hero = _ready(session, campaign_id)
    if read(session, campaign_id).get("land"):
        raise ConflictError("One land at a time. Ask anybody who's got two.")
    if key not in LAND:
        raise ValidationError("Nobody's giving that away.")
    if hero.level < FROM_LEVEL:
        raise ConflictError(f"Come back at level {FROM_LEVEL}. They'd like somebody they've heard of.")  # fmt: skip
    land = LAND[key]
    price = _price(session, campaign_id, land)
    if _purse(hero) < price:
        raise ConflictError(f"That's {price:,} gp, and {hero.name} hasn't got it.")
    coins(hero, -price)
    session.add(hero)
    day = _day(session, campaign_id)
    state = {
        "land": key, "name": land.name, "style": "she" if style == "she" else "he", "since": day, "gold": 0, "folk": land.folk,
        "love": float(land.love), "order": float(land.order), "grain": float(land.grain), "tax": "fair", "works": [], "building": None,
        "card": None, "seen": [], "later": [], "log": [], "rank": 0, "heard": 0, "fight": None,
    }  # fmt: skip
    line = f"{hero.name} holds {land.name} now: {_many(len(land.villages), 'village')}, {land.folk:,} people, and a chair at {land.seat}. The title is {title_of(state)}. {rank_of(state).said}"  # fmt: skip
    _note(state, line)
    _next_card(campaign_id, state, day)
    _put(session, campaign_id, state)
    _logged(session, campaign_id, "took", land=key)
    _tell(session, campaign_id, line)
    _deeds(session, campaign_id)
    session.commit()
    return line


def _many(count: int, what: str) -> str:
    words = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    return f"{words[count] if count < len(words) else count} {what}{'' if count == 1 else 's'}"


def _mine(state: dict[str, Any]) -> Land:
    if not state.get("land"):
        raise ConflictError("You haven't any land to speak of.")
    return LAND[state["land"]]


def _deeds(session: Session, campaign_id: int) -> None:
    from dndllm26.game.deeds import award_deeds

    award_deeds(session, campaign_id)


# --- A week ------------------------------------------------------------------------------------------------


def weeks_pass(session: Session, campaign_id: int, before: int, day: int) -> list[str]:
    """New days: for every week's end among them the land goes on living. No commit."""
    weeks = range(before // 7 + 1, day // 7 + 1)
    state = read(session, campaign_id) if weeks else {}
    if not state.get("land"):
        return []
    news: list[str] = []
    for week in weeks:
        _a_week_goes_by(session, campaign_id, state, week * 7, news)
    _put(session, campaign_id, state)
    for line in news:
        _tell(session, campaign_id, line)
    if news:
        session.flush()
        _deeds(session, campaign_id)
    return news


def _a_week_goes_by(session: Session, campaign_id: int, state: dict[str, Any], day: int, news: list[str]) -> None:  # fmt: skip
    season = season_of(day)
    keeps = [WORK[key].keeps for key in state["works"]]
    state["gold"] += takings(state)
    grain = GRAIN[season]
    if grain < 0 and "winter" in keeps:
        grain /= 2
    if season == "autumn":
        grain += 0.35 * keeps.count("grain")
    state["grain"] = _clamp(state["grain"] + grain)
    love = TAXES[state["tax"]][2] - (0.3 if state["grain"] < 2 else 0)
    if state["love"] > 7:
        love -= 0.2  # one gets used to being happy
    if state["love"] < 6:
        love += 0.2 * keeps.count("love")
    state["love"] = _clamp(state["love"] + love)
    order = 0.2 if "order" in keeps and state["order"] < 6 else 0 if "order" in keeps else -0.12
    state["order"] = _clamp(state["order"] + order)
    _people(state, keeps)
    for line in war.a_week(campaign_id, state, day):
        _note(state, line)
        news.append(line)
    if (work := state["building"]) is not None:
        work["left"] -= 1
        if work["left"] <= 0:
            _stands(state, work["key"], news)
    _rises(session, campaign_id, state, news)
    _who_comes(campaign_id, state, day, news)


def _people(state: dict[str, Any], keeps: list[str]) -> None:
    """They come where there's bread and a good word, and go where there isn't."""
    share = 0.0
    if state["love"] >= 4 and state["grain"] >= 2:
        share = 1.5 + keeps.count("folk") + (1 if state["love"] >= 8 else 0)
    if state["grain"] < 1:
        share -= 2
    if state["love"] < 2:
        share -= 1
    state["folk"] = max(60, round(state["folk"] * (1 + share / 100)))


def _stands(state: dict[str, Any], key: str, news: list[str]) -> None:
    work = WORK[key]
    state["building"] = None
    state["works"] = [*state["works"], key]
    for meter in METERS:
        state[meter] = _clamp(state[meter] + getattr(work, meter))
    line = f"News from {name_of(state)}: {work.name[0].lower()}{work.name[1:]} stands. {work.done}"
    _note(state, line)
    news.append(line)


def _rises(session: Session, campaign_id: int, state: dict[str, Any], news: list[str]) -> None:
    at = state["rank"]
    if at + 1 >= len(RANKS):
        return
    after = RANKS[at + 1]
    if state["folk"] >= after.folk and len(state["works"]) >= after.works:
        state["rank"] = at + 1
        line = f"A letter with a great deal of wax on it: the holder of {name_of(state)} is {title_of(state)} from today. {after.said}"  # fmt: skip
        _note(state, line)
        news.append(line)
        _logged(session, campaign_id, "rose", rank=at + 1)


def _who_comes(campaign_id: int, state: dict[str, Any], day: int, news: list[str]) -> None:
    """Somebody every week, unless somebody's still waiting. Whoever waits too long goes home, and tells everybody."""
    if war.on(state):
        return  # nobody brings a pig to a war
    card = state["card"]
    if card and not state["fight"]:
        crisis = bool(PETITION[card["key"]].low)
        if day - card["came"] >= WAITS * 7 and not crisis:
            state["card"] = None
            state["love"], state["order"] = _clamp(state["love"] - 1), _clamp(state["order"] - 1)
            line = f"News from {name_of(state)}: whoever it was about “{PETITION[card['key']].title}” has gone home, and talks about it."  # fmt: skip
            _note(state, line)
            news.append(line)
        elif not crisis and (worse := _crisis(state)):
            state["card"] = {"key": worse.key, "came": day}
            news.append(_arrives(state, worse))
        return
    if card:
        return
    one = _next_card(campaign_id, state, day)
    if one:
        news.append(_arrives(state, one))


def _arrives(state: dict[str, Any], one: Petition) -> str:
    return f"Somebody has come from {name_of(state)} for a word with you: {one.title}."


def _crisis(state: dict[str, Any]) -> Petition | None:
    return next((one for one in PETITIONS if one.low and state[one.low] < LOW), None)


def _next_card(campaign_id: int, state: dict[str, Any], day: int) -> Petition | None:
    one = _crisis(state)
    due = next((later for later in state["later"] if later[1] <= day), None)
    if one is None and due:
        state["later"] = [later for later in state["later"] if later != due]
        one = PETITION[due[0]]
    if one is None:
        fits = [
            one
            for one in PETITIONS
            if not one.low
            and not one.only_then
            and one.season in {"", season_of(day)}
            and (not one.work or one.work in state["works"])
            and not (one.key == "ford" and "wall" in state["works"])
        ]
        fresh = [one for one in fits if one.key not in state["seen"]]
        if not fresh:
            state["seen"], fresh = [], fits
        # What only this season or this building brings goes first, more often than not.
        rare = [one for one in fresh if one.season or one.work]
        dice = random.Random(f"realm:{campaign_id}:{day}:{state['heard']}")
        one = dice.choice(rare if rare and dice.random() < 0.5 else fresh)
    state["card"] = {"key": one.key, "came": day}
    if not one.low:
        state["seen"] = [*state["seen"], one.key]
    return one


# --- Whoever is in the hall --------------------------------------------------------------------------------


def answer(session: Session, campaign_id: int, way: int, dice: RandomSource | None = None) -> str:
    """A word from whoever holds the land, and what comes of it."""
    from dndllm26.game.plain_checks import skill_check

    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    _mine(state)
    if not state["card"]:
        raise ConflictError("Nobody's waiting.")
    one = PETITION[state["card"]["key"]]
    if not 0 <= way < len(one.ways):
        raise ValidationError("That isn't one of the ways.")
    chosen = one.ways[way]
    costs = round(chosen.costs * a_week(state))
    if state["gold"] < costs:
        raise ConflictError(f"That's {costs:,} gp, and the coffers haven't got it. You can put some in.")  # fmt: skip
    state["gold"] -= costs
    shown, so = "", chosen.good
    if chosen.skill:
        wise = any(WORK[key].keeps == "wise" for key in state["works"])
        total, _natural, how = skill_check(hero, chosen.skill, dice, edge=wise)
        shown = f" ({how} against {chosen.dc})"
        if total < chosen.dc:
            so = chosen.bad or chosen.good
    state["heard"] += 1
    line = f"{one.title}. {chosen.label}{shown}. {so.said}"
    _tell(session, campaign_id, line)
    _logged(session, campaign_id, "heard", key=one.key, way=way)
    if so.fight:
        _note(state, line)
        _to_blows(session, campaign_id, state, so, one.key, way)
        session.commit()
        return line
    line += _comes_of_it(session, campaign_id, state, so, hero)
    _note(state, line)
    state["card"] = None
    _put(session, campaign_id, state)
    _deeds(session, campaign_id)
    session.commit()
    return line


def _softer(state: dict[str, Any], so: So) -> So:
    """A house for the sick and a deep well: what makes people fewer does half the harm."""
    from dataclasses import replace

    sick = sum(WORK[key].keeps == "sick" for key in state["works"])
    return replace(so, folk=-round(-so.folk / 2)) if so.folk < 0 and sick else so


def _comes_of_it(session: Session, campaign_id: int, state: dict[str, Any], so: So, hero: Character | None) -> str:  # fmt: skip
    """Put it into the land, and say so in numbers."""
    so, told = _softer(state, so), []
    for meter in METERS:
        by = getattr(so, meter)
        if by:
            state[meter] = _clamp(state[meter] + by)
            told.append(f"{meter} {by:+d}".replace("-", "−"))
    if so.gold:
        gold = round(so.gold * a_week(state))
        gold = max(gold, -state["gold"])
        state["gold"] += gold
        if gold:
            told.append(f"{gold:+,} gp".replace("-", "−"))
    if so.folk:
        before = state["folk"]
        state["folk"] = max(60, round(before * (1 + so.folk / 100)))
        told.append(f"{state['folk'] - before:+,} people".replace("-", "−"))
    if so.gift and hero is not None:
        into_the_pack(hero, so.gift)
        session.add(hero)
        told.append(f"you keep {'an' if so.gift[0] in 'aeiou' else 'a'} {so.gift}")
    if so.then:
        when = _day(session, campaign_id) + 7 * random.Random(f"{campaign_id}:{so.then}:{state['heard']}").randint(2, 4)  # fmt: skip
        state["later"] = [*state["later"], [so.then, when]]
    return f" ({', '.join(told)}.)" if told else ""


def among_their_own(session: Session, encounter: Encounter) -> bool:
    """A fight in the hero's own land, over the land: somebody carries them home."""
    state = latest(session, encounter.campaign_id, STATE)
    return bool(state.get("fight")) and state["fight"].get("id") == encounter.id


def _to_blows(session: Session, campaign_id: int, state: dict[str, Any], so: So, key: str, way: int) -> None:  # fmt: skip
    from dndllm26.game.combat import start_encounter
    from dndllm26.game.stories.shape import Foe, muster

    party = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    up = [one for one in party if one.current_hp > 0]
    kind, count = muster(Foe(so.fight, ""), sum(one.level for one in up), len(up))
    opening: list[str] = []
    fight = start_encounter(session, campaign_id, [kind] * count, [], opening, picked=True)
    state["fight"] = {"id": fight.id, "key": key, "way": way}
    _put(session, campaign_id, state)
    if opening:
        _tell(session, campaign_id, " ".join(opening))


def _count_the_fight(session: Session, campaign_id: int, state: dict[str, Any]) -> None:
    """Won, it was the right thing to do. Lost, it's the land that pays. Nothing is written down here: the next
    step does that."""
    fight = session.get(Encounter, state["fight"]["id"])
    if fight is not None and fight.status == "active":
        return
    if state["fight"].get("war"):
        war.after_the_fight(campaign_id, state, won=fight is not None and fight.status == "victory")
        return
    one = PETITION[state["fight"]["key"]]
    so = one.ways[state["fight"]["way"]].good
    state["fight"], state["card"] = None, None
    if fight is not None and fight.status == "victory":
        said = f"{one.title}: that's settled, and everybody saw it." + _comes_of_it(session, campaign_id, state, _only_numbers(so), None)  # fmt: skip
    else:
        lost = So("", love=-1, order=-2, grain=-1)
        said = f"{one.title}: it was settled the other way." + _comes_of_it(session, campaign_id, state, lost, None)  # fmt: skip
    _note(state, said)


def _only_numbers(so: So) -> So:
    return So("", love=so.love, order=so.order, grain=so.grain, gold=so.gold, folk=so.folk)


# --- Building, and money -----------------------------------------------------------------------------------


def build(session: Session, campaign_id: int, key: str) -> str:
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    _mine(state)
    if key not in WORK:
        raise ValidationError("Nobody knows how to build that.")
    if state["building"]:
        raise ConflictError("One thing at a time. They've only got the one ladder.")
    if key in state["works"]:
        raise ConflictError("There is one.")
    price = price_of(state, key)
    if state["gold"] < price:
        raise ConflictError(f"That's {price:,} gp, and there are {state['gold']:,} in the coffers.")
    state["gold"] -= price
    work = WORK[key]
    state["building"] = {"key": key, "left": work.weeks, "weeks": work.weeks}
    line = f"In {name_of(state)} they begin to build {work.name[0].lower()}{work.name[1:]}: {price:,} gp, and {_many(work.weeks, 'week')}."
    _note(state, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    session.commit()
    return line


def set_tax(session: Session, campaign_id: int, tax: str) -> str:
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    _mine(state)
    if tax not in TAXES:
        raise ValidationError("Light, fair or heavy.")
    state["tax"] = tax
    _put(session, campaign_id, state)
    session.commit()
    return f"Taxes are {TAXES[tax][0].lower()}. {TAXES[tax][3]}."


def move_gold(session: Session, campaign_id: int, gold: int) -> str:
    """Out of the coffers and into the purse, or the other way round when it's less than nothing."""
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    _mine(state)
    if not gold:
        raise ValidationError("How much?")
    if gold > state["gold"]:
        raise ConflictError(f"There are {state['gold']:,} gp in the coffers.")
    if -gold > _purse(hero):
        raise ConflictError(f"{hero.name} hasn't got {-gold:,} gp.")
    coins(hero, gold)
    session.add(hero)
    state["gold"] -= gold
    line = (
        f"{hero.name} takes {gold:,} gp out of the coffers of {name_of(state)}."
        if gold > 0
        else f"{hero.name} puts {-gold:,} gp into the coffers of {name_of(state)}."
    )
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    session.commit()
    return line


def call_it(session: Session, campaign_id: int, name: str, style: str) -> str:
    _ready(session, campaign_id)
    state = read(session, campaign_id)
    land = _mine(state)
    said = " ".join(name.split())[:40]
    state["name"] = said or land.name
    if style in {"he", "she"}:
        state["style"] = style
    _put(session, campaign_id, state)
    session.commit()
    return f"{title_of(state)} of {name_of(state)}, then."


def give_back(session: Session, campaign_id: int) -> str:
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    _mine(state)
    if state["fight"]:
        raise ConflictError("Not now.")
    if war.on(state):
        raise ConflictError("Not with an army in front of it. The crown would like it empty.")
    line = f"{hero.name} gives {name_of(state)} back to the crown, which sighs, and puts it on the pile."
    _tell(session, campaign_id, line)
    _put(session, campaign_id, {})
    _logged(session, campaign_id, "gave back", land=state["land"])
    session.commit()
    return line


# --- For the storyteller and the screen ---------------------------------------------------------------------


def _how(value: float, words: tuple[str, str, str, str]) -> str:
    return words[0 if value < 2.5 else 1 if value < 5 else 2 if value < 7.5 else 3]


def mood(state: dict[str, Any]) -> str:
    love = _how(state["love"], ("they spit when they hear the name", "they wait and see", "they like their holder well enough", "they'd go through fire for their holder"))  # fmt: skip
    order = _how(state["order"], ("nobody obeys anybody", "the law's asleep", "the law's kept", "a purse can lie in the road all night"))  # fmt: skip
    grain = _how(state["grain"], ("people are hungry", "the barns are low", "there's bread", "the barns are full"))  # fmt: skip
    return f"{love}; {order}; {grain}"


def line_for(session: Session, campaign_id: int) -> str:
    state = read(session, campaign_id)
    if not state.get("land"):
        return ""
    land = LAND[state["land"]]
    built = ", ".join(WORK[key].name[2:] for key in state["works"])
    return (
        f"The hero holds {name_of(state)} and is its {title_of(state)}: {', '.join(one['name'] for one in war.villages(state))}; {state['folk']:,} people; the seat "
        f"is {land.seat}. There {mood(state)}.{f' Built there: {built}.' if built else ''} {land.neighbour} would like to have it. People who know it may use the "
        "title. Taxes, buildings and petitions are the game's: invent none of them, and no gold comes out of it in the story."
        + war.line_for(state, _day(session, campaign_id))
    )


def worth(session: Session, campaign_id: int) -> int:
    """What the land would count for among the riches: what was paid for it, what's been built, what's in the coffers."""
    state = latest(session, campaign_id, STATE)
    if not state.get("land"):
        return 0
    return LAND[state["land"]].price + state["gold"] + sum(WORK[key].cost for key in state["works"])


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    from dndllm26.game.progression import settled

    hero = hero_of(session, campaign_id)
    if hero is None:
        return None
    state, here = read(session, campaign_id), settled(session, campaign_id)
    if not state.get("land"):
        if hero.level < FROM_LEVEL or not here:
            return None
        return {"land": None, "purse": _purse(hero), "offers": [
            {
                "key": one.key, "name": one.name, "country": LAND_SAID[one.country], "told": one.told, "price": _price(session, campaign_id, one),
                "folk": one.folk, "villages": len(one.villages), "love": one.love, "order": one.order, "grain": one.grain,
            }
            for one in LANDS
        ]}  # fmt: skip
    land, day = LAND[state["land"]], _day(session, campaign_id)
    rank = state["rank"]
    after = RANKS[rank + 1] if rank + 1 < len(RANKS) else None
    return {"land": {
        "key": land.key, "name": name_of(state), "country": land.country, "seat": land.seat, "title": title_of(state), "style": state["style"],
        "season": season_of(day), "folk": state["folk"], "gold": state["gold"], "week": takings(state), "tax": state["tax"],
        "love": state["love"], "order": state["order"], "grain": state["grain"], "mood": _up(mood(state)),
        "villages": war.villages(state), "war": war.view(session, campaign_id, state, hero, day), "neighbor": land.neighbour,
        "peace": max(0, (int(state.get("peace", 0)) - day + 6) // 7), "may_march": _may_march(state, day),
        "taxes": [{"key": key, "name": name, "note": note} for key, (name, _share, _love, note) in TAXES.items()],
        "works": [
            {
                "key": one.key, "name": one.name, "does": one.does, "price": price_of(state, one.key), "weeks": one.weeks, "stands": one.key in state["works"],
            }
            for one in WORKS
        ],
        "building": state["building"] and {**state["building"], "name": WORK[state["building"]["key"]].name},
        "next": after and {"title": after.she if state["style"] == "she" else after.he, "folk": after.folk, "works": after.works},
        "log": state["log"][-5:], "heard": state["heard"], "fight": bool(state["fight"]), "here": here,
        "card": _card(state) if state["card"] and not state["fight"] and not war.on(state) else None,
    }, "purse": _purse(hero), "offers": []}  # fmt: skip


LAND_SAID = {
    "swamp": "Marshes", "hills": "Hills", "grassland": "Plains and rivers", "forest": "Forest", "mountains": "Mountains", "coast": "Coast",
}  # fmt: skip


def _up(text: str) -> str:
    return text[:1].upper() + text[1:]


def _card(state: dict[str, Any]) -> dict[str, Any]:
    one, week = PETITION[state["card"]["key"]], a_week(state)
    ways = []
    for way in one.ways:
        costs = round(way.costs * week)
        how = [f"{way.skill}, DC {way.dc}"] if way.skill else []
        if costs:
            how.append(f"{costs:,} gp")
        if way.good.fight:
            how.append("may come to blows" if way.skill else "comes to blows")
        ways.append({"label": way.label, "how": ", ".join(how), "can": state["gold"] >= costs})
    return {
        "title": one.title,
        "who": one.who,
        "told": one.told,
        "crisis": bool(one.low),
        "ways": ways,
    }


def told_of(session: Session, campaign_id: int) -> str:
    """For the last page."""
    state = read(session, campaign_id)
    if not state.get("land"):
        return ""
    built = ", ".join(WORK[key].name for key in state["works"])
    return (
        f"Their land: {name_of(state)}, {state['folk']:,} people, of which they are {title_of(state)}; {mood(state)}."
        + (f" They built {built[0].lower()}{built[1:]}." if built else "")
        + "".join(
            f" They beat {one['foe']} in a war about {one['why']}."
            for one in state.get("won", [])
            if one["how"] in {"won", "duel"}
        )
    )


def ruled(session: Session, campaign_id: int) -> dict[str, int]:
    """For the deeds."""
    state = latest(session, campaign_id, STATE)
    if not state.get("land"):
        return {
            "land": 0,
            "rank": 0,
            "works": 0,
            "heard": 0,
            "loved": 0,
            "battles": 0,
            "letters": 0,
            "taken": 0,
        }
    return {
        "land": 1, "rank": state["rank"], "works": len(state["works"]), "heard": state["heard"], "loved": int(state["love"] >= 9.5),
        "battles": sum(one["how"] == "won" for one in state.get("won", [])), "letters": sum(one["how"] == "talked" for one in state.get("won", [])),
        "taken": int(state.get("taken", 0)),
    }  # fmt: skip


# --- War ------------------------------------------------------------------------------------------------------


def _may_march(state: dict[str, Any], day: int) -> bool:
    """On one's own account: with a title, without a paper that says peace, and while there's somewhere to march to."""
    return (
        not war.on(state) and state["rank"] >= 1 and day >= int(state.get("peace", 0))
        and int(state.get("taken", 0)) < len(war.THEIR_VILLAGES[state["land"]])
    )  # fmt: skip


def at_war(
    session: Session, campaign_id: int, what: str, way: int, dice: RandomSource | None = None
) -> str:
    """Everything about a war goes through here: the letter, the four weeks, the day, and going home."""
    hero = _ready(session, campaign_id)
    state = read(session, campaign_id)
    _mine(state)
    day = _day(session, campaign_id)
    if what == "declare":
        if not _may_march(state, day):
            raise ConflictError(
                "There's a paper that says peace."
                if day < int(state.get("peace", 0))
                else "Not just now."
            )
        begun = war.begin(campaign_id, state, day, mine=True)
        state["love"] = _clamp(state["love"] - 1)
        line = f"You write to {war.foe_of(state).name}. It's a short letter, and it's about {begun['why']}. They've got {war.WEEKS} weeks, and so have you."
    elif what == "reply":
        line = war.reply(session, campaign_id, state, hero, way, dice)
    elif what == "field":
        line = war.take_the_field(campaign_id, state, season_of(day))
    elif what == "act":
        line = war.act(session, campaign_id, state, hero, way, dice)
    elif what == "home":
        result = (war.on(state) or {}).get("result")
        line = war.home(campaign_id, state, hero)
        _logged(session, campaign_id, "war", result=result)
        if result == "won":
            _a_milestone(session, campaign_id, f"The war with {state['won'][-1]['foe']} is won.")
    elif what.startswith("prepare:"):
        line = war.prepare(session, campaign_id, state, hero, what.partition(":")[2], dice)
    else:
        raise NotFoundError("Nobody wages war like that.")
    _note(state, line)
    _tell(session, campaign_id, line)
    _put(session, campaign_id, state)
    if what.startswith("prepare:"):
        _a_week_at_home(session, campaign_id)
    _deeds(session, campaign_id)
    session.commit()
    return line


def _a_milestone(session: Session, campaign_id: int, why: str) -> None:
    from dndllm26.db.models import Campaign
    from dndllm26.game.progression import award_milestone

    if (campaign := session.get(Campaign, campaign_id)) is not None:
        award_milestone(session, campaign, why)


def _a_week_at_home(session: Session, campaign_id: int) -> None:
    from dndllm26.game.clock import sleep_until_morning
    from dndllm26.game.progression import rest_party

    rest_party(session, campaign_id, "long", 0, downtime=True, in_a_move=True, nights=7)
    for _night in range(6):
        sleep_until_morning(session, campaign_id)


def go(session: Session, campaign_id: int, do: str, *, what: str = "", way: int = 0, gold: int = 0, dice: RandomSource | None = None) -> dict[str, Any]:  # fmt: skip
    if do == "take":
        key, _colon, style = what.partition(":")
        return {"note": take(session, campaign_id, key, style)}
    if do == "answer":
        return {"note": answer(session, campaign_id, way, dice)}
    if do == "build":
        return {"note": build(session, campaign_id, what)}
    if do == "tax":
        return {"note": set_tax(session, campaign_id, what)}
    if do == "gold":
        return {"note": move_gold(session, campaign_id, gold)}
    if do in {"name", "style"}:
        state = read(session, campaign_id)
        name = what if do == "name" else str(state.get("name") or "")
        return {"note": call_it(session, campaign_id, name, what if do == "style" else "")}
    if do == "war":
        return {"note": at_war(session, campaign_id, what, way, dice)}
    if do == "give_back":
        return {"note": give_back(session, campaign_id)}
    raise NotFoundError("Nobody rules like that.")
