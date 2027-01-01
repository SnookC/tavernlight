"""Whose eyes the player sees through. A party of one's own: whoever's in it can be played, one at a time, and the
others go along as companions do."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Character, Turn
from dndllm26.game.evening.common import hero_of
from dndllm26.game.history import fallen_heroes
from dndllm26.game.inventory import apply_inventory_changes

STANDING = "player_lead"


def why_not(session: Session, campaign_id: int, who: Character | None) -> str:
    from dndllm26.game import one_life
    from dndllm26.game.combat import active_encounter

    if who is None or who.campaign_id != campaign_id:
        return "Nobody like that is in the party."
    if who.role == "protagonist":
        return f"You're playing {who.name} already."
    if one_life.vowed(session, campaign_id):
        return "One life means one hero. Nobody swaps with them."
    if active_encounter(session, campaign_id):
        return "Not in the middle of a fight."
    if who.current_hp <= 0:
        return f"{who.name} isn't on their feet."
    return ""


def _heir(session: Session, campaign_id: int, who: Character) -> str:
    """The last hero is dead. A friend who goes on takes up what they carried."""
    gone = [one for one in fallen_heroes(session, campaign_id) if one.role == "protagonist"]
    if not gone:
        return ""
    sheet = json.loads(gone[-1].sheet_json or "{}")
    pack = [str(one) for one in sheet.get("inventory") or []]
    if not pack:
        return ""
    who.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(who.inventory_json or "[]"), pack, []),
        ensure_ascii=False,
    )
    sheet["inventory"] = []  # so that nobody has it twice, if they're ever raised
    gone[-1].sheet_json = json.dumps(sheet, ensure_ascii=False)
    session.add(gone[-1])
    return f" You take up {gone[-1].name}'s pack."


def take_over(session: Session, campaign_id: int, character_id: int) -> Character:
    """From now on the player is this one, and the last one comes along."""
    from dndllm26.game.campaigns import add_event, touch_campaign
    from dndllm26.game.progression import _require_idle

    who = session.get(Character, character_id)
    if who is None or who.campaign_id != campaign_id:
        raise NotFoundError("Nobody like that is in the party.")
    _require_idle(session, campaign_id)
    if why := why_not(session, campaign_id, who):
        raise ConflictError(why)
    before = hero_of(session, campaign_id)
    if before is not None:
        before.role = "companion"
        session.add(before)
        session.flush()  # there's only ever one of them
    who.role = "protagonist"
    session.add(who)
    along = f" {before.name} comes along." if before is not None else _heir(session, campaign_id, who)  # fmt: skip
    session.add(
        Turn(campaign_id=campaign_id, speaker="System", content=f"You're {who.name} from here on.{along}")
    )  # fmt: skip
    add_event(session, campaign_id, STANDING, {"name": who.name, "before": before.name if before else ""})  # fmt: skip
    touch_campaign(session, campaign_id)
    session.commit()
    return who
