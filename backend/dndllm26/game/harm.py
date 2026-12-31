"""Harm and healing outside fights: the GM names the dice, the game rolls them, 0 HP is deadly.

Fights handle their own damage, so nothing here runs while an encounter is active.
"""

from __future__ import annotations

import json
import re

from sqlmodel import Session, select

from dndllm26.db.models import Character, Encounter, Turn
from dndllm26.game.scores import modifier
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.story_magic import catch_a_fall
from dndllm26.game.types import WorldUpdate

CONDITIONS = frozenset(
    {
        "blinded",
        "charmed",
        "deafened",
        "exhausted",
        "frightened",
        "grappled",
        "incapacitated",
        "paralyzed",
        "poisoned",
        "prone",
        "restrained",
        "stunned",
        "wounded",
    }
)
_AMOUNT = re.compile(
    r"^\s*(?P<amount>(?P<count>\d{1,2})d(?P<sides>4|6|8|10|12|20)(?P<mod>[+-]\d{1,2})?|\d{1,3})"
    r"\b\s*(?:[-–—:,(]\s*|(?:damage|hp|hit points)\b[\s,:-]*)?(?P<reason>.*)$",
    re.I,
)
_FALL = re.compile(r"\b(?:fall|fell|falls|falling|fallen|plummet\w*|drop into)\b", re.I)
MAX_DICE = 10
MAX_FLAT = 60


def parse_amount(line: str) -> tuple[str, str, str] | None:
    """Read 'Name: 2d6 - cause' (or a plain number) as the GM writes it."""
    name, colon, rest = line.partition(":")
    name = " ".join(name.split())
    match = _AMOUNT.match(rest) if colon and name else None
    if match is None:
        return None
    amount = match.group("amount").lower()
    if match.group("count"):
        if not 1 <= int(match.group("count")) <= MAX_DICE:
            return None
    elif not 0 < int(amount) <= MAX_FLAT:
        return None
    reason = " ".join(match.group("reason").split()).strip(" .)")
    return name, amount, reason[:140]


def _roll(amount: str, dice: RandomSource | None) -> tuple[int, str]:
    if "d" not in amount:
        return int(amount), ""
    result = roll_formula(amount, random_source=dice)
    parts = " + ".join(str(value) for value in result.rolls)
    if result.modifier:
        parts += f" {'+' if result.modifier > 0 else '-'} {abs(result.modifier)}"
    return max(0, result.total), f" ({result.formula}: {parts})"


def _find(party: list[Character], name: str) -> Character | None:
    wanted = name.casefold()
    for character in party:
        full = character.name.casefold()
        if wanted in (full, full.split()[0]):
            return character
    return None


def _note(session: Session, campaign_id: int, text: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=text))


def _d20(dice: RandomSource | None) -> int:
    return roll_formula("1d20", random_source=dice).rolls[0]


def _dying(
    session: Session,
    campaign_id: int,
    character: Character,
    party: list[Character],
    cause: str,
    dice: RandomSource | None,
) -> None:
    """At 0 HP: a conscious friend may stabilise them; otherwise the death saves decide."""
    from dndllm26.game.history import record_fallen

    helper = next(
        (other for other in party if other.id != character.id and other.current_hp > 0), None
    )
    if helper is not None:
        natural = _d20(dice)
        bonus = modifier(helper, "wisdom")
        total = natural + bonus
        if total >= 10:
            character.current_hp = 1
            _note(
                session,
                campaign_id,
                f"{helper.name} stabilises {character.name} (Medicine {natural} "
                f"{'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} vs DC 10). "
                f"{character.name} comes to later with 1 HP.",
            )
            return
        _note(
            session,
            campaign_id,
            f"{helper.name} tries to stabilise {character.name} but fails (Medicine {total} vs DC 10).",
        )
    passes = fails = 0
    rolls: list[str] = []
    while passes < 3 and fails < 3:
        natural = _d20(dice)
        if natural == 20:
            rolls.append("20 wakes")
            character.current_hp = 1
            _note(
                session,
                campaign_id,
                f"Death saves: {', '.join(rolls)}. {character.name} wakes with 1 HP.",
            )
            return
        if natural == 1:
            fails += 2
            rolls.append("1 fail (counts twice)")
        elif natural >= 10:
            passes += 1
            rolls.append(f"{natural} pass")
        else:
            fails += 1
            rolls.append(f"{natural} fail")
    if passes >= 3:
        character.current_hp = 1
        _note(
            session,
            campaign_id,
            f"Death saves: {', '.join(rolls)}. {character.name} is stable and comes to later with 1 HP.",
        )
        return
    _note(session, campaign_id, f"Death saves: {', '.join(rolls)}. {character.name} dies.")
    record_fallen(session, character, f"Died of {cause or 'their wounds'}.")


def _harm_key(line: str) -> str:
    return " ".join(line.casefold().split())


def _last_harm(session: Session, campaign_id: int) -> set[str]:
    """The injuries reported on the previous turn that reported any."""
    from dndllm26.db.models import GameEvent

    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "harm_reported")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    return set(json.loads(payload).get("lines", [])) if payload else set()


def _set_conditions(character: Character, add: set[str], remove: set[str]) -> None:
    current = set(json.loads(character.conditions_json or "[]"))
    character.conditions_json = json.dumps(sorted((current | add) - remove))


AURA_OF_COURAGE_LEVEL = 10


def _courage(party: list[Character]) -> bool:
    """Aura of Courage: a conscious paladin of level 10 or more keeps the party from fear."""
    return any(
        member.character_class == "Paladin"
        and member.level >= AURA_OF_COURAGE_LEVEL
        and member.current_hp > 0
        for member in party
    )


def apply_harm(
    session: Session,
    campaign_id: int,
    update: WorldUpdate,
    dice: RandomSource | None = None,
) -> None:
    active = session.exec(
        select(Encounter.id).where(
            Encounter.campaign_id == campaign_id, Encounter.status == "active"
        )
    ).first()
    if active is not None:
        return
    party = list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
    )
    for line in update.conditions_gained + update.conditions_lost:
        name, _colon, condition = line.partition(":")
        condition = condition.strip(" .").casefold()
        character = _find(party, " ".join(name.split()))
        if character is None or condition not in CONDITIONS:
            continue
        gained = line in update.conditions_gained
        if gained and condition == "frightened" and _courage(party):
            continue
        if condition == "exhausted":
            from dndllm26.game.exhaustion import add_exhaustion, clear_exhaustion, exhaustion_level

            # The story marks exhaustion (level 1) but doesn't stack it: a GM repeating the
            # word each turn mustn't walk a hero to death. The clock's sleep rule stacks it.
            if gained and exhaustion_level(character) == 0:
                add_exhaustion(session, character)
            elif not gained:
                clear_exhaustion(character)
                session.add(character)
            continue
        _set_conditions(
            character, {condition} if gained else set(), set() if gained else {condition}
        )
        session.add(character)
    for line in update.healing:
        parsed = parse_amount(line)
        character = _find(party, parsed[0]) if parsed else None
        if parsed is None or character is None:
            continue
        amount, detail = _roll(parsed[1], dice)
        gained = min(character.max_hp - character.current_hp, amount)
        if gained <= 0:
            continue  # nothing left to heal
        character.current_hp += gained
        session.add(character)
        _note(
            session,
            campaign_id,
            f"{character.name} regains {gained} HP{detail}"
            f"{', ' + parsed[2] if parsed[2] else ''}. HP {character.current_hp}/{character.max_hp}.",
        )
    previous = _last_harm(session, campaign_id)
    if update.harm:
        from dndllm26.game.campaigns import add_event

        add_event(
            session, campaign_id, "harm_reported", {"lines": [_harm_key(x) for x in update.harm]}
        )
    for line in update.harm:
        if _harm_key(line) in previous:
            continue  # the same injury mentioned again, not a new one
        parsed = parse_amount(line)
        character = _find(party, parsed[0]) if parsed else None
        if parsed is None or character is None or character.current_hp <= 0:
            continue
        cause = parsed[2]
        if _FALL.search(cause) and (caught := catch_a_fall(session, campaign_id, party, character)):
            _note(session, campaign_id, caught)
            continue
        amount, detail = _roll(parsed[1], dice)
        if (
            _FALL.search(cause)
            and character.character_class == "Monk"
            and character.level >= 4
            and amount
        ):
            amount = max(0, amount - 5 * character.level)
            detail += f" (Slow Fall: {5 * character.level} less)"
            if not amount:
                _note(
                    session, campaign_id, f"{character.name} lands on their feet, unhurt{detail}."
                )
                continue
        from dndllm26.game.ancestry import resisted_element, stays_up

        if (element := resisted_element(character, cause)) and amount:
            amount //= 2
            detail += f" (halved: a {character.ancestry.lower()} resists {element})"
        left = character.current_hp - amount
        character.current_hp = max(0, left)
        session.add(character)
        _note(
            session,
            campaign_id,
            f"{character.name} takes {amount} damage{detail}{', ' + cause if cause else ''}. "
            f"HP {character.current_hp}/{character.max_hp}.",
        )
        if left > 0:
            continue
        if -left < character.max_hp and stays_up(character):
            session.add(character)
            _note(
                session,
                campaign_id,
                f"{character.name} refuses to fall and stays up with 1 HP (Relentless Endurance).",
            )
            continue
        if -left >= character.max_hp:
            from dndllm26.game.history import record_fallen

            _note(session, campaign_id, f"The blow is too much: {character.name} dies instantly.")
            record_fallen(session, character, f"Killed outright by {cause or 'a terrible blow'}.")
            party.remove(character)
            continue
        _note(session, campaign_id, f"{character.name} falls unconscious.")
        _dying(session, campaign_id, character, party, cause, dice)
        if character.current_hp <= 0:
            party.remove(character)
    session.flush()
