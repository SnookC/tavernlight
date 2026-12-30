"""Attunement: some magic items work only for someone bonded to them.

By the book: bonding takes a short rest spent with the item, nobody can be attuned to more than
three at once, and some items answer only to certain classes. Giving the item away ends the bond.
A rest fills any free places by itself with items the hero carries, unless the player set one
aside. Heroes from saves older than this rule are attuned to the first three they carry.
"""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.treasury import Item, carried, identify, may_attune, pack_name

MOST = 3


def most_items(character: Character) -> int:
    """Three items; four for a Thief who has learnt to Use Magic Device."""
    from dndllm26.game.subclasses import subclass_of

    clever = subclass_of(character.resources_json) == "thief" and character.level >= 13
    return MOST + clever


KEY = "attuned"
SET_ASIDE = "set_aside"


def _wanting(character: Character) -> list[str]:
    """Carried items this hero could attune to, in pack order."""
    found = []
    for name, _count in carried(character):
        item = identify(name)
        if item and item.attune and not may_attune(character, item) and name not in found:
            found.append(name)
    return found


def _harmless(names: list[str]) -> list[str]:
    """Nobody is bound to a cursed thing without having said so."""
    return [name for name in names if (item := identify(name)) is None or not item.curse]


def attuned(character: Character) -> list[str]:
    """The items this hero is attuned to and still carries."""
    held = json.loads(character.resources_json or "{}").get(KEY)
    wanting = _wanting(character)
    if held is None:
        return _harmless(wanting)[: most_items(character)]
    return [name for name in held if name in wanting][: most_items(character)]


def cursed(character: Character) -> list[str]:
    """The items whose curse has hold of this hero: they can't be let go of without Remove Curse."""
    return [
        name for name in attuned(character) if (item := identify(name)) is not None and item.curse
    ]


def lift_curses(character: Character) -> list[str]:
    """Remove Curse: the hero is free of every cursed thing they are bound to. Returns their names."""
    bound = cursed(character)
    if bound:
        aside = json.loads(character.resources_json or "{}").get(SET_ASIDE, [])
        _save(character, [one for one in attuned(character) if one not in bound], [*aside, *bound])
    return bound


def _save(character: Character, names: list[str], aside: list[str] | None = None) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources[KEY] = names
    if aside is not None:
        resources[SET_ASIDE] = aside
    character.resources_json = json.dumps(resources)


def settle(character: Character) -> bool:
    """Write down who is attuned to what: once for old saves, and again when an item leaves the
    pack. True if anything changed."""
    held = json.loads(character.resources_json or "{}").get(KEY)
    now = attuned(character)
    if held == now:
        return False
    _save(character, now)
    return True


def _listed(names: list[str]) -> str:
    said = [f"the {name}" for name in names]
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}"


def settle_at_rest(character: Character) -> list[str]:
    """A rest is time enough to bond with new finds, while there are places free."""
    settle(character)
    aside = set(json.loads(character.resources_json or "{}").get(SET_ASIDE, []))
    held = attuned(character)
    new = [
        name for name in _harmless(_wanting(character)) if name not in held and name not in aside
    ]
    new = new[: most_items(character) - len(held)]
    if not new:
        return []
    _save(character, [*held, *new])
    return [f"{character.name} attunes to {_listed(new)}."]


def _bearer(session: Session, campaign_id: int, character_id: int) -> Character:
    from dndllm26.game.combat import active_encounter

    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise NotFoundError("That hero is not in this party.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Attuning takes an hour of quiet. Finish the fight first.")
    return character


def _held(character: Character, name: str) -> tuple[str, Item | None]:
    wanted = pack_name(character, name)
    if not wanted:
        raise ValidationError(f"{character.name} isn't carrying that.")
    return wanted, identify(wanted)


def attune(session: Session, campaign_id: int, character_id: int, name: str) -> str:
    character = _bearer(session, campaign_id, character_id)
    if character.current_hp <= 0:
        raise ConflictError(f"{character.name} is in no state for that.")
    wanted, item = _held(character, name)
    if item is None or not item.attune:
        raise ValidationError("That item doesn't need attunement: it already works.")
    if barred := may_attune(character, item):
        raise ValidationError(barred)
    held = attuned(character)
    if wanted in held:
        raise ConflictError(f"{character.name} is already attuned to it.")
    limit = most_items(character)
    if len(held) >= limit:
        count = "four" if limit == 4 else "three"
        raise ConflictError(
            f"{character.name} is attuned to {count} items already, and that is the most anyone "
            "can manage. "
            "End one of those first."
        )
    aside = json.loads(character.resources_json or "{}").get(SET_ASIDE, [])
    _save(character, [*held, wanted], [other for other in aside if other != wanted])
    line = (
        f"{character.name} spends an hour with the {wanted} and attunes to it "
        f"({len(held) + 1} of {limit})."
    )
    if item.curse:
        line += f" It is cursed, and only now does it show: {item.curse}."
    return _tell(session, campaign_id, character, line)


def end_attunement(session: Session, campaign_id: int, character_id: int, name: str) -> str:
    character = _bearer(session, campaign_id, character_id)
    wanted, _item = _held(character, name)
    held = attuned(character)
    if wanted not in held:
        raise ConflictError(f"{character.name} isn't attuned to that.")
    if wanted in cursed(character):
        raise ConflictError(
            f"The {wanted} won't let go of {character.name}. It takes a Remove Curse: a caster's, or a "
            "temple's for 300 gp."
        )
    aside = json.loads(character.resources_json or "{}").get(SET_ASIDE, [])
    _save(character, [other for other in held if other != wanted], [*aside, wanted])
    return _tell(
        session, campaign_id, character, f"{character.name} lets go of the {wanted}'s magic."
    )


def _tell(session: Session, campaign_id: int, character: Character, line: str) -> str:
    from dndllm26.game.armor import sync_armor_class

    session.add(character)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    session.flush()
    sync_armor_class(session, campaign_id, commit=False)
    session.commit()
    session.refresh(character)
    return line
