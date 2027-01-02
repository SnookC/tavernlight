from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timezone
import json
import re

from sqlmodel import Session, select

from dndllm26.game.lifecycle import playable_campaign
from dndllm26.core.errors import ConflictError, NotFoundError, OperationInProgressError
from dndllm26.db.models import (
    CampaignAdventure,
    CampaignOpening,
    Character,
    GameEvent,
    Turn,
    now_utc,
)
from dndllm26.game.behind import ask_the_question, story_behind
from dndllm26.game.campaigns import (
    add_event,
    build_campaign_context,
    get_or_create_world_state,
    touch_campaign,
)
from dndllm26.game.stories.first_scenes import FIRST, FirstScene
from dndllm26.game.types import CampaignContext, WorldUpdate


@dataclass(frozen=True, slots=True)
class OpeningPreparation:
    opening_id: int
    campaign_id: int
    idempotency_key: str
    context: CampaignContext
    replay_status: str | None = None
    written: FirstScene | None = None  # an adventure of ours begins with our own words
    goal: str = ""


def _age_seconds(opening: CampaignOpening) -> float:
    updated = opening.updated_at
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    return max(0.0, (now_utc() - updated).total_seconds())


def prepare_opening(
    session: Session,
    *,
    campaign_id: int,
    idempotency_key: str,
    prompt_history_limit: int = 14,
    stale_seconds: int = 900,
) -> OpeningPreparation:
    playable_campaign(session, campaign_id)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).first()
    if not opening:
        has_dm = session.exec(
            select(Turn.id).where(Turn.campaign_id == campaign_id).where(Turn.speaker == "DM")
        ).first()
        opening = CampaignOpening(
            campaign_id=campaign_id,
            status="complete" if has_dm is not None else "needed",
        )
        session.add(opening)
        session.commit()
        session.refresh(opening)
    if opening.id is None:
        raise RuntimeError("Campaign opening id was not generated")
    if opening.status == "complete":
        return OpeningPreparation(
            opening.id,
            campaign_id,
            opening.idempotency_key or idempotency_key,
            build_campaign_context(session, campaign_id, turn_limit=prompt_history_limit),
            "complete",
        )
    if opening.status == "processing" and _age_seconds(opening) < stale_seconds:
        raise OperationInProgressError("The campaign opening is already being generated.")
    if opening.idempotency_key and opening.idempotency_key != idempotency_key:
        raise ConflictError("Retry the campaign opening with its original idempotency key.")
    opening.idempotency_key = idempotency_key
    opening.status = "processing"
    opening.error_code = None
    opening.error_message = None
    opening.updated_at = now_utc()
    session.add(opening)
    session.commit()
    written = first_scene(session, campaign_id)
    if written is not None:
        _at_its_hour(session, campaign_id, written)
    context = build_campaign_context(session, campaign_id, turn_limit=prompt_history_limit)
    behind = story_behind(session, campaign_id)
    return OpeningPreparation(
        opening.id,
        campaign_id,
        idempotency_key,
        replace(
            context,
            world=replace(context.world, beginning=_beginning(session, campaign_id, context)),
        ),
        written=written,
        goal=behind.goal if behind else "",
    )


RESET = "opening_reset"


def first_scene(session: Session, campaign_id: int) -> FirstScene | None:
    """How a ready-made adventure begins, as it was written. Whoever throws that away gets one from the storyteller."""
    link = session.get(CampaignAdventure, campaign_id)
    thrown_away = session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == RESET
        )
    ).first()
    if thrown_away is not None:
        return None
    if link is None:
        open_to_anything = story_behind(session, campaign_id)
        return open_to_anything.first if open_to_anything else None
    return None if link.current_position else FIRST.get(-link.document_id)


def _at_its_hour(session: Session, campaign_id: int, scene: FirstScene) -> None:
    """A story of one's own begins when its first scene does, unless somebody has set the clock already."""
    set_already = session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "clock"
        )
    ).first()
    if set_already is None:
        add_event(session, campaign_id, "clock", {"day": 1, "time": scene.time})
        session.commit()


def as_it_is_written(scene: FirstScene, context: CampaignContext, goal: str = "") -> WorldUpdate:
    """Where that is, who is there and what comes to mind: nobody has to be asked."""
    first = re.split(r"(?<=[.!?…”])\s+", scene.text.replace("\n", " "))[:3]
    return WorldUpdate(
        location=scene.place, objective=goal or context.world.active_objective, summary=" ".join(first)[:400],
        choices=scene.moves, npcs=scene.people,
    )  # fmt: skip


def _beginning(session: Session, campaign_id: int, context: CampaignContext) -> str:
    """The situation this campaign opens with; another one each time the opening is thrown away."""
    from dndllm26.game.backgrounds import background_of
    from dndllm26.game.beginnings import begins_with

    tries = len(
        session.exec(
            select(GameEvent.id).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == RESET
            )
        ).all()
    )
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    past = background_of(hero.resources_json) if hero else ""
    return begins_with(context, tries, past or "")


def fail_opening(
    session: Session,
    *,
    opening_id: int,
    code: str,
    message: str,
) -> None:
    opening = session.get(CampaignOpening, opening_id)
    if not opening or opening.status == "complete":
        return
    opening.status = "failed"
    opening.error_code = code[:80]
    opening.error_message = message[:500]
    opening.updated_at = now_utc()
    session.add(opening)
    session.commit()


def complete_opening(
    session: Session,
    *,
    opening_id: int,
    narration: str,
    world_update: WorldUpdate,
) -> None:
    opening = session.get(CampaignOpening, opening_id)
    if not opening:
        raise NotFoundError("Campaign opening not found.")
    if opening.status == "complete":
        return
    session.add(Turn(campaign_id=opening.campaign_id, speaker="DM", content=narration))
    state = get_or_create_world_state(session, opening.campaign_id)
    state.current_location = world_update.location
    state.active_objective = world_update.objective
    state.scene_summary = world_update.summary
    state.choices_json = json.dumps(list(world_update.choices), ensure_ascii=False)
    state.facts_json = json.dumps(list(world_update.facts), ensure_ascii=False)
    state.npcs_json = json.dumps(list(world_update.npcs), ensure_ascii=False)
    session.add(state)
    opening.status = "complete"
    opening.error_code = None
    opening.error_message = None
    opening.updated_at = now_utc()
    session.add(opening)
    ask_the_question(session, opening.campaign_id)
    add_event(
        session,
        opening.campaign_id,
        "campaign_intro_generated",
        {
            "location": world_update.location,
            "objective": world_update.objective,
            "choices": list(world_update.choices),
        },
    )
    touch_campaign(session, opening.campaign_id)
    session.commit()


def recover_openings(engine) -> int:
    with Session(engine) as session:
        rows = session.exec(
            select(CampaignOpening).where(CampaignOpening.status == "processing")
        ).all()
        for opening in rows:
            opening.status = "failed"
            opening.error_code = "process_restarted"
            opening.error_message = "Opening generation was interrupted and can be retried safely."
            opening.updated_at = now_utc()
            session.add(opening)
        if rows:
            session.commit()
        return len(rows)


def reset_opening(session: Session, campaign_id: int) -> None:
    """Throw away the opening scene so a new one can be told; only before the first move."""
    from dndllm26.db.models import ActionRequest, GameEvent

    playable_campaign(session, campaign_id)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).first()
    if opening is None or opening.status != "complete":
        raise ConflictError("There's no finished opening scene to replace.")
    if session.exec(
        select(ActionRequest.id).where(ActionRequest.campaign_id == campaign_id)
    ).first():
        raise ConflictError("The story has already begun, so the opening stays.")
    for turn in session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
    ).all():
        session.delete(turn)
    for event in session.exec(
        select(GameEvent).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == "campaign_intro_generated",
        )
    ).all():
        session.delete(event)
    from dndllm26.db.models import Campaign

    campaign = session.get(Campaign, campaign_id)
    state = get_or_create_world_state(session, campaign_id)
    state.current_location = "Campaign opening"
    state.active_objective = "Establish the first scene."
    state.scene_summary = f"{campaign.setting} Tone: {campaign.tone}" if campaign else ""
    state.facts_json = "[]"
    state.npcs_json = "[]"
    session.add(state)
    add_event(session, campaign_id, RESET, {})
    opening.status = "needed"
    opening.idempotency_key = None
    opening.updated_at = now_utc()
    session.add(opening)
    session.commit()
