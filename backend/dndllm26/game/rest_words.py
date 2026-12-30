""" "I find an inn and sleep": a rest the player asks for in their own words is a real one."""

from __future__ import annotations

import re

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, WorldState
from dndllm26.game.dice import RandomSource

_LONG = re.compile(
    r"\b(?:(?:go|going|head|walk|ride|return|retire|trudge|stagger|hurry|come|off) (?:[\w']+ ){0,5}?to (?:sleep|bed)|(?<!to )sleep(?:ing)?|get (?:some|a good night's) (?:sleep|rest)|"
    r"turn in|call it a (?:night|day)|(?:make|set up|pitch) (?:a |our |my )?camp|camp (?:here|out|for the night)|"
    r"(?:take|have|do|finish) a (?:long|full|good night's) (?:rest|sleep)|long rest|bed down|lie down to sleep|"
    r"rest (?:for|through|until|till) (?:the )?(?:night|morning|dawn|tomorrow|next day)|"
    r"(?:spend|stay|sleep) (?:for )?the night)\b", re.I,
)  # fmt: skip
_SHORT = re.compile(
    r"\b(?:short rest|catch my breath|(?:take|have) a (?:quick |little |brief )?(?:rest|breather|break)|"
    r"rest (?:here )?(?:for )?(?:an hour|a (?:while|bit|moment|little)|a couple of hours))\b", re.I,
)  # fmt: skip
# Somebody else's sleep, a spell, a plan, or a wish.
_NOT_MINE = re.compile(
    r"\?|\b(?:before|while|without|instead of) (?:[\w']+ ){0,5}?(?:sleep(?:ing|s)?|bed|rest)\b|"
    r"\bafter (?:i|we|a|the|my|our) (?:[\w']+ ){0,3}?(?:sleep(?:ing)?|bed|rest)\b|\bafter sleeping\b|"
    r"\bwhen (?!(?:the )?(?:night|evening|sun|dark)|it['’ ]|i(?:['’]m| am))|"
    r"\b(?:if|unless|pretend\w*|cast\w*|spell|scroll|don't|"
    r"do not|can't|cannot|won't|never|ask|asks|tell|says?(?! good ?(?:night|bye)| farewell| thank)|where|dream|look(?:ing)? for|search|find a place|"
    r"somewhere|(?:he|she|they|guards?|everyone|everybody|baby|child|them|him|her) \w* ?(?:goes|go|falls?|is|are)? ?"
    r"(?:to )?(?:sleep|bed|asleep))\b|\b(?:he|she|they|guards?|everyone|everybody|baby|child(?:ren)?|men|people|others) "
    r"(?:go|goes|head|heads|walk|walks|come|comes|went) (?:[\w']+ ){0,4}?to (?:sleep|bed)\b|\bput\b.*\bto (?:sleep|bed)\b|\b(?:the|with|among) sleep", re.I,
)  # fmt: skip


_MANNERS = re.compile(
    r"\bif (?:i may|i might|you don't mind|you (?:will |would )?(?:let|allow) me|that's (?:all right|okay|ok|fine)"
    r"(?: with you)?|it's (?:all right|no trouble))\b", re.I,
)  # fmt: skip


_NEXT_DAY = re.compile(
    r"^\W*(?:(?:early )?in the morning|(?:the )?next (?:morning|day)|the following (?:morning|day)|"
    r"(?:at|after|over) breakfast|when (?:the sun|morning) (?:rises|comes)|at first light)\b"
    r"(?!,? (?:i promise|he|she|they|you))", re.I,
)  # fmt: skip


_A_DAY_LATER = re.compile(
    r"(?:^\W*|[.!?]\s+)(?:then )?(?:early |late )?(?:the )?(?:next|following) (?:morning|day)\b(?!,? (?:he|she|they|you))",
    re.I,
)


_LATE = frozenset({"afternoon", "evening", "night"})
_AND_NEXT_DAY = re.compile(
    r",? (?:and|then|and then) (?:early )?(?:in the morning|(?:on )?(?:the )?(?:next|following) (?:morning|day))"
    r"(?= (?:i|we)\b(?!['’]| will\b| would\b| can\b))", re.I,
)  # fmt: skip


# "I look for the tower. In the morning I ...", said in the evening: a night lies between.
_THEN_MORNING = re.compile(
    r"[.!?][\"”]?\s+(?:then )?(?:early )?in the morning,? (?:i|we)\b(?!['’]| will\b| would\b| can\b)",
    re.I,
)


def rest_asked(action: str) -> str:
    """ "long" or "short" when the move is a rest, else nothing."""
    from dndllm26.game.downtime import long_move

    if long_move(action)[1]:
        return ""
    plain = _MANNERS.sub(" ", re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'")))
    for sentence in re.split(r"(?<=[.!?])\s+", plain):
        # "I sleep, and next morning I buy it, if it's for sale": the rest comes first.
        first = _AND_NEXT_DAY.split(sentence)[0]
        sentence = first if _LONG.search(first) else sentence
        if _NOT_MINE.search(sentence):
            continue
        if _SHORT.search(sentence):
            return "short"
        if _LONG.search(sentence):
            return "long"
    return ""


_LATER = re.compile(
    r"\b(?:(?:my|the|all|whole) day|tonight|supper|dinner|evening|night(?:fall)?|sunset|dusk|dark)\b",
    re.I,
)


def _dice() -> RandomSource | None:
    return None


def _hit_dice(hero: Character) -> int:
    """As many as it takes, on average: nobody asked how many."""
    from dndllm26.game.catalog import CLASSES

    each = int(CLASSES[hero.character_class]["hit_die"]) / 2 + 0.5 + (hero.constitution - 10) // 2
    return max(1, round((hero.max_hp - hero.current_hp) / max(1.0, each)))


_HOMEWARD = re.compile(
    r"\b(?:go|head|walk|ride|return|travel|hurry|get|come|stagger|turn|back|trudge)\b[^.!?;]{0,30}?\bhome\b|"
    r"\b(?:at|in) (?:home|my own bed)\b", re.I,
)  # fmt: skip


def _go_home(session: Session, campaign_id: int, action: str) -> None:
    """ "I go home and sleep", in town: the bed is the hero's own, and not one at an inn."""
    from dndllm26.game.bastions.house import at_home, read
    from dndllm26.game.progression import in_the_wild, settled

    house = read(session, campaign_id)
    if house is None or at_home(session, campaign_id, house):
        return
    named = str(house["name"]).replace("’", "'").rpartition("'s ")[2]
    if not _HOMEWARD.search(action) and named.casefold() not in action.casefold():
        return
    world = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    # The bazaar is in town at night too, when nobody is selling.
    if world is not None and (
        settled(session, campaign_id)
        or re.search(
            r"\b(?:bazaar|market\w*|shops?|stalls?|town|city)\b", world.current_location, re.I
        )
        and not in_the_wild(session, campaign_id)
    ):
        world.current_location = str(house["name"])
        session.add(world)
        session.flush()


def rest_in_words(session: Session, campaign_id: int, action: str) -> str:
    """Take the rest the move asks for. Returns what the GM should know of it. No commit."""
    from dndllm26.game.clock import _set, current_time
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.market import own_inn, purse_copper, rent_room, room_price
    from dndllm26.game.progression import (
        _rested_this_morning,
        _safe_to_rest,
        rest_party,
        settled,
    )

    kind = rest_asked(action)
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action)
    a_day_later = _A_DAY_LATER.search(action) or _AND_NEXT_DAY.search(said)
    next_day = not kind and (_NEXT_DAY.search(action) or a_day_later) is not None
    if not kind and _THEN_MORNING.search(action) and current_time(session, campaign_id)[1] in _LATE:
        kind = "long"
    if next_day and (current_time(session, campaign_id)[1] in {"evening", "night"} or a_day_later):
        kind = "long"  # "In the morning I tell her": then there has been a night
    if not kind or active_encounter(session, campaign_id) is not None:
        return ""
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None or hero.current_hp <= 0:
        return ""
    if kind == "long":
        _go_home(session, campaign_id, said)
    day, time = current_time(session, campaign_id)
    late = time == "afternoon" or (time == "morning" and (_LATER.search(action) or a_day_later))
    if kind == "long" and late and _rested_this_morning(session, campaign_id):
        _set(session, campaign_id, day, "evening")  # supper first, and the hours until bedtime
        session.flush()
    if (
        kind == "long"
        and not _rested_this_morning(session, campaign_id)
        and not _safe_to_rest(session, campaign_id)
        and settled(session, campaign_id)
        and purse_copper(hero) >= (price := room_price(session, campaign_id))
    ):
        rent_room(session, campaign_id, hero, price)
        if bed := own_inn(session, campaign_id):  # "I go to my inn and sleep", said at the harbor
            state = session.exec(
                select(WorldState).where(WorldState.campaign_id == campaign_id)
            ).first()
            if state is not None:
                state.current_location = bed
                session.add(state)
        session.flush()
    try:
        events = rest_party(
            session, campaign_id, kind, _hit_dice(hero) if kind == "short" else 0,
            dice=_dice(), in_a_move=True,
        )  # fmt: skip
    except (ConflictError, ValidationError) as refused:
        return f"The move is a rest, but there is none to be had: {refused}"
    told = "The move is a rest, and the game has played it. " + " ".join(events)
    if "rest is broken" in told:
        return (
            f"{told} The hero never got their rest: tell what came in the night, close by and "
            "definite, and stop where they must do something about it."
        )
    if kind == "short":
        return (
            f"{told} An hour's rest is over now. Tell it in a sentence or two, then what the hero "
            "sees or hears when they get up."
        )
    if next_day:
        return (
            f"{told} The night is over and it is morning now. Pass over the night in half a sentence, and "
            "tell what the hero does this morning."
        )
    return (
        f"{told} The night is over and it is morning now. Tell the night in a sentence, where the "
        "hero slept included. Then the morning: something new, with somebody or something in it that "
        "the hero can do something about."
    )
