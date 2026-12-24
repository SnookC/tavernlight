"""Listen for rumours: when the hero wants a lead, the GM offers three things they could chase,
heard where they stand. Nothing happens until the player follows one; the GM keeps them in mind."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import GameEvent
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.types import CampaignContext

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

EVENT = "rumours_heard"
COUNT = 3
RUMOUR_SYSTEM = (
    "You are the game master of a solo tabletop fantasy game. You write short rumours, job offers "
    "and strange happenings the hero could overhear. Output only the rumours, one per line."
)
_BULLET = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*")


def rumour_prompt(context: CampaignContext) -> str:
    world = context.world
    goal = (
        f"The hero's own goal: {world.hero_goal}. One rumour may hint toward it.\n"
        if world.hero_goal
        else ""
    )
    more = f"The player enjoys: {world.wanted_more}.\n" if world.wanted_more else ""
    avoid = f"Never mention or hint at: {world.avoid}.\n" if world.avoid else ""
    return f"""Setting: {context.setting} ({context.tone})
Where the hero is: {world.current_location}
Their current objective: {world.active_objective}
Active quests: {", ".join(world.active_quests) or "none"}
Established facts: {"; ".join(world.facts[-12:]) or "none yet"}
Known people: {", ".join(world.npcs[-10:]) or "no one yet"}
Groups: {"; ".join(world.factions) or "none yet"}
{goal}{more}{avoid}
Write three different rumours the hero could hear around {world.current_location}: a paying job,
a danger or mystery, and something tied to what is already established. Each one line, under 30
words, concrete (a name, a place, a reward or a strange detail), in plain words. Rumours can be
wrong. No numbering, no titles."""


def _clean(text: str, avoid: str) -> list[str]:
    banned = [word.strip().casefold() for word in avoid.split(",") if word.strip()]
    leads: list[str] = []
    for line in text.splitlines():
        lead = " ".join(_BULLET.sub("", line).split()).strip().strip('"').strip()
        if len(lead) < 12 or lead.endswith(":"):
            continue
        if any(re.search(rf"\b{re.escape(word)}", lead.casefold()) for word in banned):
            continue
        leads.append(lead[:240])
        if len(leads) == COUNT:
            break
    return leads


def people_about(session: Session, campaign_id: int) -> bool:
    """Whether there's anyone to gossip with: a town, an inn, or a trader met on the road."""
    from dndllm26.game.progression import in_the_wild
    from dndllm26.game.traders import shop_here

    return not in_the_wild(session, campaign_id) or shop_here(session, campaign_id) is not None


async def hear_rumours(session: Session, models: ModelService, campaign_id: int) -> list[str]:
    from dndllm26.game.combat import active_encounter

    if active_encounter(session, campaign_id):
        raise ConflictError("No time for gossip in the middle of a fight.")
    if not people_about(session, campaign_id):
        raise ConflictError("There's nobody out here to hear a rumour from.")
    context = build_campaign_context(session, campaign_id, turn_limit=6)
    text = await models.chat_text(
        RUMOUR_SYSTEM,
        rumour_prompt(context),
        model=models.chat_model or None,
        temperature=0.8,
        num_predict=260,
    )
    leads = _clean(text, context.world.avoid)
    add_event(session, campaign_id, EVENT, {"items": leads})
    session.commit()
    return leads


def current_rumours(session: Session, campaign_id: int) -> list[str]:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    return [str(item) for item in json.loads(payload).get("items", [])] if payload else []
