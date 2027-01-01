"""The whole party, played by hand. Whoever's turn it is in a fight is the one the player plays; when it's over, the
hero is the hero again."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import object_session
from sqlmodel import Session

from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.evening.common import hero_of, keep, latest

CHOICE = "fight_by_hand"
LEAD = "fight_lead"  # who the hero is while somebody else is being played
HELPLESS = {"sleeping", "entranced", "paralyzed", "laughing", "stunned", "unconscious"}


def chosen(session: Session, campaign_id: int) -> bool:
    return bool(latest(session, campaign_id, CHOICE).get("on"))


def choose(session: Session, campaign_id: int, on: bool) -> None:
    keep(session, campaign_id, CHOICE, {"on": bool(on)}, alone=True)
    session.commit()


def _standing(session: Session, encounter: Encounter) -> dict[str, Any]:
    found = latest(session, encounter.campaign_id, LEAD)
    return found if found.get("encounter") == encounter.id else {}


def hero_in(
    session: Session, encounter: Encounter, combatants: Sequence[Combatant]
) -> Combatant | None:
    """The real hero, whoever is being played just now."""
    wanted = _standing(session, encounter).get("hero")
    for item in combatants:
        if not item.character_id:
            continue
        if wanted is not None and item.character_id == wanted:
            return item
        if wanted is None:
            who = session.get(Character, item.character_id)
            if who is not None and who.role == "protagonist":
                return item
    return None


def hands(session: Session, encounter: Encounter, combatants: Sequence[Combatant]) -> set[int]:
    """Whose turns are the player's, when that's more than the hero's. Empty: the fight runs as it always has."""
    hero = hero_in(session, encounter, combatants)
    away = bool(_standing(session, encounter)) and hero is not None and not _leads(session, hero)
    if not chosen(session, encounter.campaign_id):
        return {hero.id or 0} if away and hero is not None else set()
    found = {item.id or 0 for item in combatants if item.side == "party" and item.character_id}
    return found if len(found) > 1 else set()


def _leads(session: Session, item: Combatant) -> bool:
    who = session.get(Character, item.character_id) if item.character_id else None
    return who is not None and who.role == "protagonist"


def started(session: Session, encounter: Encounter) -> bool:
    """False until the hero's own first turn: what ends with a round hasn't begun yet."""
    return bool(_standing(session, encounter).get("started", True))


def give(session: Session, encounter: Encounter, item: Combatant, *, begun: bool) -> None:
    """From here on the player is this one."""
    now = hero_of(session, encounter.campaign_id)
    state = _standing(session, encounter)
    hero = state.get("hero") or (now.id if now else None)
    if state.get("hero") != hero or state.get("started") != begun:
        keep(session, encounter.campaign_id, LEAD, {"encounter": encounter.id, "hero": hero, "started": begun}, alone=True)  # fmt: skip
    _swap(session, now, session.get(Character, item.character_id))


def _swap(session: Session, old: Character | None, new: Character | None) -> None:
    if new is None or (old is not None and old.id == new.id):
        return
    if old is not None:
        old.role = "companion"
        session.add(old)
        session.flush()  # there's only ever one of them
    new.role = "protagonist"
    session.add(new)
    session.flush()


def home(session: Session, encounter: Encounter) -> None:
    """The fight is over: the hero is the hero again, before anybody counts what it came to."""
    wanted = _standing(session, encounter).get("hero")
    if wanted is not None:
        _swap(session, hero_of(session, encounter.campaign_id), session.get(Character, wanted))


@event.listens_for(Encounter.status, "set")
def _over(encounter: Encounter, value: str, _before: object, _how: object) -> None:
    # A fight can end in a dozen places. This is the one that they all go through.
    session = object_session(encounter)
    if value != "active" and encounter.id is not None and isinstance(session, Session):
        home(session, encounter)


def view(
    session: Session, encounter: Encounter, combatants: Sequence[Combatant]
) -> dict[str, object]:
    party = [item for item in combatants if item.side == "party" and item.character_id]
    hero = hero_in(session, encounter, combatants)
    playing = next((item for item in party if _leads(session, item)), None)
    return {
        "on": chosen(session, encounter.campaign_id),
        "can": len(party) > 1,
        "hero": hero.name if hero else "",
        "playing": playing.name if playing else "",
    }
