"""New ideas: a fresh set of suggested actions for the scene as it stands, when the player
finds the ones on screen don't fit. The story doesn't move; only the suggestions change."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ModelResponseError, ModelUnavailableError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game.adventure_store import at_the_doorstep
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.delves.told import next_moves
from dndllm26.game.sensible import sensible
from dndllm26.game.text import clean_choice_list, fresh_choices

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)
SYSTEM = (
    "You suggest what the hero of a solo tabletop fantasy game could do next. Each suggestion is "
    "a short, concrete action that fits the scene exactly as narrated. Return only data matching "
    "the supplied JSON schema."
)


class SuggestionsOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    choices: list[str] = Field(default_factory=list)

    @field_validator("choices", mode="before")
    @classmethod
    def clean(cls, value: Any) -> list[str]:
        return clean_choice_list(value, limit=6)


def _latest_scene(session: Session, campaign_id: int) -> str:
    turn = session.exec(
        select(Turn)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc())
    ).first()
    return turn.content if turn else ""


async def new_suggestions(session: Session, models: ModelService, campaign_id: int) -> list[str]:
    from dndllm26.game.combat import active_encounter

    if active_encounter(session, campaign_id):
        raise ConflictError("In a fight, pick from the fight actions instead.")
    context = build_campaign_context(session, campaign_id, turn_limit=6)
    world = context.world
    scene = _latest_scene(session, campaign_id) or world.scene_summary
    recent = [*world.choices, *world.recent_choices, *world.recent_actions]
    user = (
        f"Where: {world.current_location}\nGoal: {world.active_objective}\n"
        f"Latest scene:\n<scene>{scene}</scene>\n"
        f"Already suggested or done (do not repeat or reword): {json.dumps(recent)}\n"
        "Give 3 or 4 new, different actions under 90 characters that fit this scene. Only "
        "suggest talking to someone who is actually present."
    )
    try:
        reply = await models.chat_structured(
            SYSTEM, user, SuggestionsOutput, model=models.utility_model, temperature=0.7,
            num_predict=300,
        )  # fmt: skip
        offered = reply.choices
    except (ModelUnavailableError, ModelResponseError) as exc:
        logger.warning("New ideas fell back to the scene: %s", exc)
        offered = []
    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    offered = sensible(offered, scene=scene, hero=hero, world=world)
    choices = fresh_choices(
        offered, recent, scene="" if world.delve_room else scene, minimum=3,
        errands=next_moves(world.delve_room) if world.delve_room else None,
        nobody=world.delve_room is not None,
    )[:4]  # fmt: skip
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state is not None:
        state.choices_json = json.dumps(choices, ensure_ascii=False)
        session.add(state)
        at_the_doorstep(session, campaign_id)  # the way into the next chapter stays an idea
        choices = [str(one) for one in json.loads(state.choices_json)]
    add_event(session, campaign_id, "choices_updated", {"choices": choices, "refreshed": True})
    session.commit()
    return choices
