"""Spellcasting for hire (2024 rules): a temple in town casts for coin. A spell costs 50 gp at level 1,
200 at level 2, 300 at level 3, 2,000 at levels 4 and 5 and 20,000 from level 6, with whatever costly
thing it uses up on top. Whoever pays is the one it's cast on; the game carries it out at once."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource, roll_formula

SHELF = "Spells cast for you"


@dataclass(frozen=True)
class Hired:
    key: str
    name: str
    price: int  # in gold, what it uses up included
    what: str


HIRED = (
    Hired("cure_wounds", "Cure Wounds", 50, "Heals 2d8 + 4 HP."),
    Hired("lesser_restoration", "Lesser Restoration", 200, "Ends blindness, deafness, paralysis or poison."),
    Hired("remove_curse", "Remove Curse", 300, "Frees you from every cursed item you're bound to."),
    Hired("aid", "Aid", 200, "5 more HP for up to three of the party, until a long rest."),
    Hired("death_ward", "Death Ward", 2000, "The first blow that would drop you leaves you 1 HP."),
    Hired("greater_restoration", "Greater Restoration", 2100,
          "Ends a charm, petrification or a level of exhaustion. The diamond dust is in the price."),
    Hired("heroes_feast", "Heroes' Feast", 21000, "2d10 more HP for the whole party, until a long rest. Bowl included."),
)  # fmt: skip
BY_NAME = {one.name.casefold(): one for one in HIRED}


def hired_named(text: str) -> Hired | None:
    return BY_NAME.get(" ".join(text.casefold().replace("’", "'").split()))


def on_the_shelf() -> list[dict[str, Any]]:
    from dndllm26.game.market import price_text

    return [
        {"item": one.name, "price": price_text(one.price * 100), "price_cp": one.price * 100,
         "shelf": SHELF, "bundle": 1, "available": True}
        for one in HIRED
    ]  # fmt: skip


def _priest(campaign_id: int) -> Character:
    """Whoever does the casting: never written down, and never in the party."""
    return Character(
        campaign_id=campaign_id, name="The priest", character_class="Cleric", level=11, wisdom=18
    )


def hire(
    session: Session, campaign_id: int, character_id: int, spell: Hired,
    *, dice: RandomSource | None = None,
) -> str:  # fmt: skip
    """Pay for a spell and have it cast. Returns the line for the story. No commit."""
    from dndllm26.game.market import _note, price_text, purse_copper, purse_text
    from dndllm26.game.holdings import pay
    from dndllm26.game.spell_effects import LENT
    from dndllm26.game.story_magic import Cast, _done_now

    party = list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
    )
    hero = next((one for one in party if one.id == character_id), None)
    if hero is None:
        raise NotFoundError("That hero is not in this campaign.")
    if spell.price * 100 > purse_copper(hero):
        raise ConflictError(
            f"{hero.name} can't afford that: it costs {price_text(spell.price * 100)} and they have "
            f"{purse_text(hero)}."
        )
    friends = [one for one in party if one is not hero and one.current_hp > 0]
    on = [hero, *friends] if spell.key in {"aid", "heroes_feast"} else [hero]
    if spell.key in {"aid", "heroes_feast"}:
        lent = [one for one in on if json.loads(one.resources_json or "{}").get(LENT)]
        on = [one for one in on if one not in lent]
        if not on:
            raise ConflictError(
                f"{hero.name} has the good of such a spell already, until a long rest."
            )
    if spell.key == "death_ward" and "death_ward" in json.loads(hero.conditions_json or "[]"):
        raise ConflictError(f"{hero.name} is warded already.")
    cast = Cast(_priest(campaign_id), spell.key, on)
    cast.slot = cast.spell.level
    if spell.key == "cure_wounds":
        if hero.current_hp >= hero.max_hp:
            raise ConflictError(f"{hero.name} isn't hurt.")
        healed = roll_formula("2d8", random_source=dice).total + 4
        healed = min(healed, hero.max_hp - hero.current_hp)
        hero.current_hp += healed
        cast.lines.append(f"{hero.name} gets back {healed} HP.")
    else:
        _done_now(session, cast, dice)
    pay(hero, spell.price)
    session.add_all(party)
    line = (
        f"{hero.name} pays {price_text(spell.price * 100)} to have {spell.name} cast. {' '.join(cast.lines)} "
        f"Purse: {purse_text(hero)}."
    )
    _note(session, campaign_id, line)
    return line


_CASTERS = r"(?:priest\w*|temple|healer|cleric|shrine|acolyte|wizard|mage|druid|monk|abbot|abbess|chapel|church)"
_FOR_COIN = re.compile(
    r"\b(?:pay|hire|buy|purchase|order|gold|gp|coins?|price|fee|donat\w*)\b", re.I
)
_WORKS = re.compile(
    r"\b(?:heal|cure|cast|bless|restore|rid me|remove|take away|treat|end)\w*\b", re.I
)
_ENDS = {
    "lesser_restoration": ("blinded", "deafened", "paralyzed", "poisoned"),
    "greater_restoration": ("charmed", "petrified"),
}


def _wanted(said: str, hero: Character) -> Hired | None:
    """The spell the move names, or the one that puts right what is wrong with the hero."""
    low = said.casefold().replace("’", "'")
    for one in HIRED:
        if one.name.casefold() in low:
            return one
    states = {str(one) for one in json.loads(hero.conditions_json or "[]")}
    for key, ends in _ENDS.items():
        if states & set(ends):
            return next(one for one in HIRED if one.key == key)
    if json.loads(hero.resources_json or "{}").get("exhaustion"):
        return next(one for one in HIRED if one.key == "greater_restoration")
    return HIRED[0] if hero.current_hp < hero.max_hp else None


def hire_in_words(
    session: Session, campaign_id: int, action: str, *, dice: RandomSource | None = None
) -> str:
    """ "I pay the priest to cure the poison": done, at the going rate. Returns what the GM should know
    of it, or "". No commit."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.deals import _paid, _sums
    from dndllm26.game.progression import settled

    said = " ".join(re.findall(r"[^.!?]+(?:[.!]|$)", action.replace("’", "'")))  # no questions
    named = any(one.name.casefold() in said.casefold() for one in HIRED)
    if not (
        re.search(rf"\b{_CASTERS}\b", said, re.I)
        and _FOR_COIN.search(said)
        and (named or _WORKS.search(said))
    ) or re.search(r"\b(?:i|we) cast\b|\bif\b|\bask (?:what|how much|whether)\b", said, re.I):
        return ""
    if active_encounter(session, campaign_id) or not settled(session, campaign_id):
        return ""
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None or hero.current_hp <= 0 or (spell := _wanted(said, hero)) is None:
        return ""
    sums = _sums(said)
    if sums and max(sums) < spell.price * 100:
        return ""  # another price than theirs: that takes talking
    try:
        line = hire(session, campaign_id, hero.id or 0, spell, dice=dice)
    except ConflictError:
        return ""
    _paid(session, campaign_id, spell.price)
    return (
        f"The game has played this already: {line} Tell of the casting in a sentence or two: the words, the "
        "hands, what it feels like. The coin has been paid."
    )
