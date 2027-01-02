from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
import logging
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from sqlmodel import Session

from dndllm26.api.deps import get_resources
from dndllm26.api.schemas import PlayerAction, RollResolveRequest, validate_idempotency_key
from dndllm26.api.sse import SseEmitter, stream_headers
from dndllm26.core.errors import AppError, ModelResponseError, where_it_broke
from dndllm26.core.resources import AppResources
from dndllm26.db.models import DiceRoll
from dndllm26.game.gestures import LATELY, nothing_twice
from dndllm26.game.combat import (
    CombatAssessment,
    apply_combat_roll,
    assess_combat,
    active_encounter,
    encounter_detail,
    normalise_npc_identity,
    start_encounter,
)
from dndllm26.game.campaigns import add_event
from dndllm26.game.cuts import note_cut
from dndllm26.game.delves import run as delves
from dndllm26.game.foes_at_large import with_the_fallen
from dndllm26.game.play import (
    create_pending_roll,
    mark_request_failed,
    persist_narrative,
    prepare_action,
    prepare_roll_resolution,
)
from dndllm26.game.spine import after_a_move
from dndllm26.game.narration import (
    bounded_narration,
    collect_dm_narration,
    ensure_second_person,
    told_afresh,
)
from dndllm26.game.arrivals import (
    first_words,
    goes_on_from,
    in_period,
    without_a_line_from_the_book,
)
from dndllm26.game.on_paper import in_its_own_words, now_read, shown_whole
from dndllm26.game.price_tag import no_more_than_new
from dndllm26.game.right_names import not_from_the_guide, right_names
from dndllm26.game.plain_air import whole_again
from dndllm26.game.behind import not_to_be_told
from dndllm26.game.in_the_dark import nobody_there
from dndllm26.game.missed import nobody_says_what_was_missed
from dndllm26.game.up_front import only_shown
from dndllm26.game.prompts import (
    build_dm_prompt,
    build_combat_transition_retry_messages,
    build_lore_query,
    build_roll_resolution_prompt,
    became_of,
    how_it_ended,
    before_the_first_blow,
    combat_transition_violations,
    build_fight_beat_prompt,
    ground_combat_narration,
    last_scenes,
    turn_goes_on,
    safe_combat_transition,
    safe_second_person_narration,
)
from dndllm26.game.rules import REPEAT_FAILURE_EVENT, decide_roll
from dndllm26.game.types import CampaignContext
from dndllm26.game.telling import AS_ALWAYS, Manner
from dndllm26.game.text import (
    called_rightly,
    in_its_time,
    leave_to_player,
    in_paragraphs,
    mend_quotes,
    plainly_noticed,
    trim_dm_text,
    without_echoes,
    without_your_move,
)
from dndllm26.game.delves.told import true_to_the_room
from dndllm26.game.finds import opens
from dndllm26.game.lairs import plunders
from dndllm26.game.no_magic import nobody_changed, nothing_comes
from dndllm26.game import inner
from dndllm26.game.spoken import addressed_rightly
from dndllm26.rehearsal.slips import Scene
from dndllm26.game.the_dead import names_of
from dndllm26.game.weapons import weapon_in_hand
from dndllm26.game.world import analyse_world_update, nothing_changed

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/campaigns/{campaign_id}", tags=["play"])


def _idempotency_key(value: str | None) -> str:
    if value is None:
        return uuid4().hex
    try:
        return validate_idempotency_key(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _error_payload(exc: BaseException) -> tuple[str, str, str | None, bool]:
    if isinstance(exc, AppError):
        return exc.code, exc.message, exc.detail, exc.retryable
    return (
        "unexpected_error",
        "The local operation failed unexpectedly. It can be retried without duplicating the action.",
        where_it_broke(exc),
        True,
    )


def _mark_failure(
    resources: AppResources,
    request_id: int,
    exc: BaseException,
    *,
    interrupted: bool = False,
) -> tuple[str, str, str | None, bool]:
    code, message, detail, retryable = _error_payload(exc)
    stored_message = f"{message} {detail}"[:500] if detail else message
    with Session(resources.engine) as session:
        mark_request_failed(
            session,
            request_id=request_id,
            code=code,
            message=stored_message,
            retryable=retryable or interrupted,
            interrupted=interrupted,
        )
    return code, message, detail, retryable or interrupted


def _set_upon(session: Session, campaign_id: int, opening_events: list[str]) -> bool:
    """In an old place some don't wait to be spoken to: the scene is told, and the fight is on."""
    if active_encounter(session, campaign_id) or not delves.they_attack(session, campaign_id):
        return False
    session.flush()
    keys, names = delves.dwellers(session, campaign_id) or ([], [])
    start_encounter(session, campaign_id, keys, names, opening_events)
    return True


def _ancestry(context: CampaignContext) -> str:
    """The hero's folk, for whoever calls them by it; '' when there's company of another kind."""
    folk = {one.ancestry for one in context.characters}
    return folk.pop() if len(folk) == 1 else ""


def _still_alive(context: CampaignContext) -> tuple[str, ...]:
    """Whom the adventure needs: nobody finds them dead, unless they've fallen in a fight."""
    if context.adventure is None:
        return ()
    fallen = " ".join(context.world.fallen_foes)
    return tuple(one for one in context.adventure.alive if one.split()[-1] not in fallen)


def _by_the_book(told: str, context: CampaignContext) -> str:
    there = context.adventure
    if there is None:
        return not_from_the_guide(told, not_to_be_told(context.world.behind))
    told = right_names(told, there.alive, "\n".join(last_scenes(context, 12)))
    told = not_from_the_guide(
        told,
        [
            *(one for one in there.hooks if "the hero" in one),
            *there.secrets,
            there.summary,
            there.ends,
        ],
    )
    return without_a_line_from_the_book(told, there.read_aloud, last_scenes(context, 12)) if there.read_aloud else told  # fmt: skip


def _at_a_price(told: str, context: CampaignContext, action: str) -> str:
    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    return no_more_than_new(told, action, hero.inventory) if hero else told


def _has_read(context: CampaignContext) -> CampaignContext:
    """The chapter's first words are on the screen: the storyteller isn't asked to read them out as well."""
    if context.adventure is None:
        return context
    return replace(context, adventure=replace(context.adventure, read_aloud=""))


def _under_the_lid(context: CampaignContext, action: str) -> str:
    """What is in the chest that this very move opens, or "". A dragon's hoard has no lid."""
    return "" if plunders(action) and not opens(action) else context.world.find_inside


def _spoken_of(context: CampaignContext) -> str:
    return next((one.spoken_of for one in context.characters if one.role == "protagonist"), "")


def _as_taught(resources: AppResources, system: str, prompt: str) -> tuple[str, str, Manner]:
    """What the storyteller is asked, and how it tells, with what came out of the rehearsals."""
    if resources.lessons is None:
        return system, prompt, AS_ALWAYS
    return resources.lessons.taught(system, prompt, resources.models.chat_model)


def _noted(resources: AppResources, scene: Scene, draft: str) -> None:
    """The scene as it was first written, and what was wrong with it: that's what lessons come from."""
    if resources.notebook is not None and draft:
        resources.notebook.add(scene, draft)


@router.post("/actions/stream")
async def stream_action(
    campaign_id: int,
    payload: PlayerAction,
    request: Request,
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
    resources: AppResources = Depends(get_resources),
) -> StreamingResponse:
    key = _idempotency_key(idempotency_header)
    if len(payload.content) > resources.settings.request_max_chars:
        raise HTTPException(
            status_code=422,
            detail=f"Action exceeds the configured {resources.settings.request_max_chars} character limit.",
        )
    with Session(resources.engine) as session:
        preparation = prepare_action(
            session,
            campaign_id=campaign_id,
            idempotency_key=key,
            action=payload.content,
        )

    correlation_id = request.state.request_id
    emitter = SseEmitter(correlation_id, campaign_id)

    async def events():
        yield emitter.emit(
            "stream_started",
            {
                "operation": "action",
                "operation_id": preparation.request_id,
                "idempotency_key": key,
                "replayed": preparation.replay_status is not None,
            },
        )
        if preparation.replay_status == "complete":
            yield emitter.emit("replay", {"status": "complete"})
            yield emitter.emit("done", {"status": "complete", "authoritative_refresh": True})
            return
        if preparation.replay_status == "roll_required" and preparation.pending_roll:
            yield emitter.emit("roll_required", asdict(preparation.pending_roll))
            yield emitter.emit("done", {"status": "roll_required", "authoritative_refresh": True})
            return

        try:
            yield emitter.emit("phase", {"status": "checking_action"})
            decision = await decide_roll(
                resources.models,
                preparation.context,
                preparation.action_text,
            )
            combat_context = "\n".join(
                (
                    preparation.context.world.scene_summary,
                    *(turn.content for turn in preparation.context.turns[-2:]),
                )
            )
            # Whoever strikes at a ghost that has only been spoken of strikes at nobody.
            blow = "" if nobody_there(preparation.action_text, preparation.context) else preparation.action_text  # fmt: skip
            combat = assess_combat(
                blow,
                model_enemy_keys=decision.encounter_enemies,
                model_names=decision.encounter_names,
                known_npcs=preparation.context.world.npcs,
                context_text=combat_context,
            )
            hero_name = next(
                (
                    character.name
                    for character in preparation.context.characters
                    if character.role == "protagonist"
                ),
                "The hero",
            )

            async def validate_transition(source: str) -> str:
                violations = combat_transition_violations(source)
                if not violations:
                    return source
                if prefix := before_the_first_blow(source):
                    return prefix
                retry_system, retry_prompt = build_combat_transition_retry_messages(
                    source,
                    violations,
                    hero_name=hero_name,
                    opponent_names=combat.display_names,
                )
                try:
                    retry_text = await collect_dm_narration(
                        resources.models, retry_system, retry_prompt, narration_style="focused"
                    )
                except AppError:
                    logger.warning(
                        "Combat transition rewrite failed; using deterministic correction"
                    )
                    retry_text = ""
                if retry_text and not combat_transition_violations(retry_text):
                    return retry_text
                return safe_combat_transition(
                    retry_text or source,
                    hero_name=hero_name,
                    opponent_names=combat.display_names,
                )

            if decision.requires_roll and not combat.starts:
                with Session(resources.engine) as session:
                    pending = create_pending_roll(
                        session,
                        request_id=preparation.request_id,
                        decision=decision,
                    )
                if pending.narration:
                    yield emitter.emit("narration", {"content": pending.narration})
                yield emitter.emit("roll_required", asdict(pending))
                yield emitter.emit(
                    "done", {"status": "roll_required", "authoritative_refresh": True}
                )
                return

            lore = []
            if preparation.context.lore_documents:
                try:
                    lore = await resources.rag.search(
                        build_lore_query(
                            preparation.context,
                            preparation.action_text,
                            decision.lore_query,
                        ),
                        limit=4,
                        documents=preparation.context.lore_documents,
                    )
                except AppError:
                    logger.warning(
                        "Lore retrieval failed; continuing without RAG",
                        exc_info=True,
                        extra={
                            "campaign_id": campaign_id,
                            "action_request_id": preparation.request_id,
                        },
                    )
            opens = paper = ""
            if not (combat.starts or decision.claims_too_much):
                opens = first_words(preparation.context, preparation.action_text)
                if not opens:
                    opens = paper = now_read(
                        preparation.context, preparation.action_text, hero_name, last_scenes(preparation.context, 4)
                    )  # fmt: skip
            system, prompt = build_dm_prompt(
                _has_read(preparation.context) if opens and not paper else preparation.context,
                preparation.action_text,
                lore,
                resources.narration_style,
                combat_transition=combat.starts,
                combatants=(hero_name, *combat.display_names),
                outcome_events=(REPEAT_FAILURE_EVENT,)
                if decision.repeat_of_failed and not combat.starts
                else (),
                claim=decision.claims_too_much and not combat.starts,
            )
            prompt += shown_whole(paper) if paper else goes_on_from(opens) if opens else ""
            scene = Scene(
                system, prompt, preparation.context, preparation.action_text,
                resources.narration_style, _under_the_lid(preparation.context, preparation.action_text),
            )  # fmt: skip
            system, prompt, manner = _as_taught(resources, system, prompt)
            yield emitter.emit("phase", {"status": "dm_streaming"})
            if opens:
                yield emitter.emit("narration_delta", {"content": f"{opens}\n\n"})
            parts: list[str] = []
            async for fragment in bounded_narration(
                resources.models, system, prompt, narration_style=resources.narration_style,
                action="" if combat.starts else preparation.action_text, manner=manner, named=preparation.context.named,
            ):  # fmt: skip
                parts.append(fragment)
                if not combat.starts:
                    yield emitter.emit("narration_delta", {"content": fragment})
            dm_text = trim_dm_text("".join(parts))
            if not dm_text:
                raise ModelResponseError("The narrator returned no playable text.")
            if combat.starts:
                dm_text = await validate_transition(dm_text)
                dm_text = await ensure_second_person(resources.models, dm_text, hero_name)
                yield emitter.emit("narration", {"content": dm_text})
            if not combat.starts:
                _noted(resources, scene, dm_text)
                combat = assess_combat(
                    blow,
                    dm_text,
                    model_enemy_keys=decision.encounter_enemies,
                    model_names=decision.encounter_names,
                    known_npcs=preparation.context.world.npcs,
                    context_text=combat_context,
                )
                corrected = await validate_transition(dm_text) if combat.starts else dm_text
                if not combat.starts:
                    corrected = await told_afresh(
                        resources.models, system, prompt, corrected,
                        last_scenes(preparation.context), narration_style=resources.narration_style,
                        action=preparation.action_text, dead=names_of(preparation.context.world.fallen_foes, preparation.context.world.lying_here),
                        inside=_under_the_lid(preparation.context, preparation.action_text), named=preparation.context.named, alive=_still_alive(preparation.context),
                    )  # fmt: skip
                corrected = await ensure_second_person(resources.models, corrected, hero_name)
                corrected = leave_to_player(corrected, preparation.action_text)
                corrected = in_its_time(
                    corrected, preparation.action_text, preparation.context.world.clock
                )
                corrected = true_to_the_room(corrected, preparation.context.world.delve_room)
                corrected = nothing_comes(corrected, preparation.context.world.just_cast)
                corrected = nobody_changed(corrected, preparation.context.world.just_played)
                corrected = called_rightly(corrected, _ancestry(preparation.context))
                corrected = addressed_rightly(corrected, _spoken_of(preparation.context))
                corrected = _by_the_book(corrected, preparation.context)
                corrected = in_period(only_shown(corrected, preparation.context.world))
                corrected = _at_a_price(corrected, preparation.context, preparation.action_text)
                if not paper:
                    corrected = in_its_own_words(corrected, preparation.context, hero_name, last_scenes(preparation.context, 1))  # fmt: skip
                corrected = mend_quotes(
                    without_echoes(corrected, [opens, *last_scenes(preparation.context)])
                )
                corrected = in_paragraphs(
                    whole_again(
                        nothing_twice(
                            without_your_move(plainly_noticed(corrected), preparation.action_text),
                            last_scenes(preparation.context, LATELY),
                            preparation.action_text,
                        )
                    )
                )
                if corrected != dm_text:
                    dm_text = corrected
                    yield emitter.emit("narration_replace", {"content": "\n\n".join(filter(None, (opens, dm_text)))})  # fmt: skip
                dm_text = "\n\n".join(filter(None, (opens, dm_text)))

            yield emitter.emit("phase", {"status": "utility_analyzing"})
            world_update = await analyse_world_update(
                resources.models,
                dm_text,
                preparation.context.world,
                action=preparation.action_text,
                protagonist=hero_name,
                party_names=tuple(character.name for character in preparation.context.characters),
                adventure=preparation.context.adventure,
                party=preparation.context.characters,
                context=preparation.context,
                claim=decision.claims_too_much,
            )
            if combat.starts and combat.display_names:
                participants = list(world_update.npcs)
                known_keys = {normalise_npc_identity(value).casefold() for value in participants}
                for name in combat.display_names:
                    identity_key = normalise_npc_identity(name).casefold()
                    if identity_key and identity_key not in known_keys and name != "Opponent":
                        participants.append(name)
                        known_keys.add(identity_key)
                world_update = replace(world_update, npcs=tuple(participants[:20]))
            opening_events: list[str] = []
            with Session(resources.engine) as session:
                note_cut(session, campaign_id, "".join(parts), dm_text)
                persist_narrative(
                    session,
                    request_id=preparation.request_id,
                    dm_text=dm_text,
                    world_update=world_update,
                )
                if combat.starts and not active_encounter(session, campaign_id):
                    start_encounter(
                        session,
                        campaign_id,
                        combat.enemy_keys,
                        combat.display_names,
                        opening_events,
                        picked=combat.trigger == "player_commitment",
                    )
                    add_event(
                        session,
                        campaign_id,
                        "combat_classified",
                        {
                            "trigger": combat.trigger,
                            "evidence": combat.evidence,
                            "enemy_templates": list(combat.enemy_keys),
                            "display_names": list(combat.display_names),
                            "duel": combat.duel,
                        },
                        action_request_id=preparation.request_id,
                    )
                ambushed = not combat.starts and _set_upon(session, campaign_id, opening_events)
                if not combat.starts and not ambushed:
                    inner.listen(session, campaign_id)
                session.commit()
                logger.info(
                    "Action finalization committed",
                    extra={
                        "campaign_id": campaign_id,
                        "action_request_id": preparation.request_id,
                        "operation_stage": "finalized",
                    },
                )
                started_encounter = (
                    encounter_detail(session, campaign_id) if combat.starts or ambushed else None
                )
            yield emitter.emit(
                "choices_updated",
                {
                    "choices": list(world_update.choices),
                    "location": world_update.location,
                    "objective": world_update.objective,
                    "summary": world_update.summary,
                },
            )
            if started_encounter:
                yield emitter.emit("encounter_started", started_encounter)
            if opening_events:
                yield emitter.emit("combat_log", {"events": opening_events})
            yield emitter.emit("done", {"status": "complete", "authoritative_refresh": True})
        except asyncio.CancelledError as exc:
            _mark_failure(resources, preparation.request_id, exc, interrupted=True)
            raise
        except Exception as exc:
            logger.exception(
                "Action stream failed",
                extra={
                    "campaign_id": campaign_id,
                    "action_request_id": preparation.request_id,
                },
            )
            code, message, detail, retryable = _mark_failure(resources, preparation.request_id, exc)
            yield emitter.emit(
                "error",
                {
                    "code": code,
                    "message": message,
                    "detail": detail,
                    "retryable": retryable,
                },
            )
            yield emitter.emit("done", {"status": "failed", "authoritative_refresh": True})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers=stream_headers(correlation_id),
        background=BackgroundTask(after_a_move, resources.engine, resources.models, campaign_id),
    )


@router.post("/rolls/{pending_roll_id}/resolve/stream")
async def resolve_roll_stream(
    campaign_id: int,
    pending_roll_id: int,
    request: Request,
    payload: RollResolveRequest | None = Body(default=None),
    idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
    resources: AppResources = Depends(get_resources),
) -> StreamingResponse:
    key = _idempotency_key(idempotency_header)
    with Session(resources.engine) as session:
        preparation = prepare_roll_resolution(
            session,
            campaign_id=campaign_id,
            pending_roll_id=pending_roll_id,
            idempotency_key=key,
            use_inspiration=bool(payload and payload.use_inspiration),
            manual_rolls=payload.manual_rolls if payload else None,
            portent=payload.portent if payload else None,
        )

    correlation_id = request.state.request_id
    emitter = SseEmitter(correlation_id, campaign_id)

    async def events():
        yield emitter.emit(
            "stream_started",
            {
                "operation": "roll_resolution",
                "operation_id": preparation.request_id,
                "idempotency_key": key,
                "replayed": preparation.replay_status is not None,
            },
        )
        yield emitter.emit("roll_result", asdict(preparation.dice_roll))
        if preparation.replay_status == "complete":
            yield emitter.emit("replay", {"status": "complete"})
            yield emitter.emit("done", {"status": "complete", "authoritative_refresh": True})
            return

        try:
            combat_events: list[str] = []
            with Session(resources.engine) as session:
                stored_roll = session.get(DiceRoll, preparation.dice_roll.id)
                if stored_roll:
                    combat_events = apply_combat_roll(session, pending_roll_id, stored_roll)
                updated_encounter = (
                    encounter_detail(session, campaign_id) if combat_events else None
                )
                wields = weapon_in_hand(session, campaign_id) if combat_events else ""
            fighting = bool(updated_encounter and updated_encounter["status"] == "active")
            lore = []
            if preparation.context.lore_documents and not fighting:
                try:
                    lore = await resources.rag.search(
                        build_lore_query(
                            preparation.context,
                            preparation.pending_roll.action_text,
                        ),
                        limit=4,
                        documents=preparation.context.lore_documents,
                    )
                except AppError:
                    logger.warning(
                        "Lore retrieval failed during roll resolution; continuing without RAG",
                        exc_info=True,
                        extra={
                            "campaign_id": campaign_id,
                            "action_request_id": preparation.request_id,
                        },
                    )
            hero_name = next(
                (
                    character.name
                    for character in preparation.context.characters
                    if character.role == "protagonist"
                ),
                "The hero",
            )
            narrative_combat_events = tuple(
                safe_second_person_narration(event, hero_name) for event in combat_events
            )
            style = resources.narration_style
            if fighting and updated_encounter:
                style = "beat"
                system, prompt = build_fight_beat_prompt(
                    preparation.context, narrative_combat_events, updated_encounter, wields
                )
            else:
                system, prompt = build_roll_resolution_prompt(
                    preparation.context,
                    preparation.pending_roll,
                    preparation.dice_roll,
                    lore,
                    narrative_combat_events,
                    resources.narration_style,
                    fight=how_it_ended(updated_encounter, combat_events),
                    wields=wields,
                    foes=became_of(updated_encounter),
                )
            inside = (
                _under_the_lid(preparation.context, preparation.pending_roll.action_text)
                if "success" in preparation.dice_roll.outcome
                else ""
            )
            scene = Scene(
                system, prompt, preparation.context, preparation.pending_roll.action_text, style, inside
            )  # fmt: skip
            manner = AS_ALWAYS
            if not fighting:
                system, prompt, manner = _as_taught(resources, system, prompt)
            paper = ""
            if "success" in preparation.dice_roll.outcome and not (fighting or combat_events):
                paper = now_read(
                    preparation.context, preparation.pending_roll.action_text, hero_name, last_scenes(preparation.context, 4)
                )  # fmt: skip
                prompt += shown_whole(paper) if paper else ""
            yield emitter.emit("phase", {"status": "dm_streaming"})
            if paper:
                yield emitter.emit("narration_delta", {"content": f"{paper}\n\n"})
            parts: list[str] = []
            if not (fighting and turn_goes_on(narrative_combat_events)):
                async for fragment in bounded_narration(
                    resources.models, system, prompt, narration_style=style,
                    action="" if combat_events else preparation.pending_roll.action_text, manner=manner, named=preparation.context.named,
                ):  # fmt: skip
                    parts.append(fragment)
                    if not combat_events:
                        yield emitter.emit("narration_delta", {"content": fragment})
            dm_text = trim_dm_text("".join(parts))
            if not dm_text and not fighting:
                raise ModelResponseError("The narrator returned no playable text.")
            written = dm_text
            if not fighting:
                if not combat_events:
                    _noted(resources, scene, dm_text)
                dm_text = await told_afresh(
                    resources.models, system, prompt, dm_text,
                    last_scenes(preparation.context), narration_style=style,
                    action=preparation.pending_roll.action_text, dead=names_of(preparation.context.world.fallen_foes, preparation.context.world.lying_here),
                    inside=inside, won="success" in preparation.dice_roll.outcome, named=preparation.context.named, alive=_still_alive(preparation.context),
                )  # fmt: skip
            corrected = await ensure_second_person(resources.models, dm_text, hero_name)
            corrected = leave_to_player(corrected, preparation.pending_roll.action_text)
            corrected = in_its_time(
                corrected, preparation.pending_roll.action_text, preparation.context.world.clock
            )
            corrected = true_to_the_room(corrected, preparation.context.world.delve_room)
            corrected = called_rightly(corrected, _ancestry(preparation.context))
            corrected = addressed_rightly(corrected, _spoken_of(preparation.context))
            if not combat_events and preparation.dice_roll.outcome == "failure":
                corrected = nobody_says_what_was_missed(corrected)
            corrected = _by_the_book(corrected, preparation.context)
            corrected = in_period(only_shown(corrected, preparation.context.world))
            corrected = _at_a_price(
                corrected, preparation.context, preparation.pending_roll.action_text
            )
            if not (paper or combat_events) and preparation.dice_roll.outcome != "failure":
                corrected = in_its_own_words(corrected, preparation.context, hero_name, last_scenes(preparation.context, 1))  # fmt: skip
            corrected = mend_quotes(
                without_echoes(corrected, [paper, *last_scenes(preparation.context)])
            )
            if not combat_events:
                corrected = in_paragraphs(
                    whole_again(
                        nothing_twice(
                            without_your_move(
                                plainly_noticed(corrected), preparation.pending_roll.action_text
                            ),
                            last_scenes(preparation.context, LATELY),
                            preparation.pending_roll.action_text,
                        )
                    )
                )
            strikes = CombatAssessment(starts=False)
            if not combat_events and not fighting and not preparation.context.world.delve:
                strikes = assess_combat(
                    "", corrected, known_npcs=preparation.context.world.npcs,
                    context_text=next(iter(last_scenes(preparation.context)), ""),
                )  # fmt: skip
                if strikes.starts:  # how the first blow goes, the dice say
                    corrected = before_the_first_blow(corrected) or corrected
            identity_changed = corrected != written
            dm_text = "\n\n".join(filter(None, (paper, corrected)))
            if combat_events:
                dm_text = ground_combat_narration(
                    preparation.context, dm_text, narrative_combat_events
                )
                yield emitter.emit("narration", {"content": dm_text})
            elif identity_changed:
                yield emitter.emit("narration_replace", {"content": dm_text})

            if fighting:  # the game keeps the books of a fight; the world waits for its end
                world_update = nothing_changed(preparation.context.world)
            else:
                yield emitter.emit("phase", {"status": "utility_analyzing"})
                world_update = await analyse_world_update(
                    resources.models,
                    dm_text,
                    with_the_fallen(preparation.context.world, updated_encounter),
                    action=preparation.pending_roll.action_text,
                    authoritative_events=narrative_combat_events,
                    protagonist=hero_name,
                    party_names=tuple(
                        character.name for character in preparation.context.characters
                    ),
                    adventure=preparation.context.adventure,
                    party=preparation.context.characters,
                    context=preparation.context,
                    failed=preparation.dice_roll.outcome == "failure",
                )
            with Session(resources.engine) as session:
                if not combat_events:
                    note_cut(session, campaign_id, "".join(parts), dm_text)
                persist_narrative(
                    session,
                    request_id=preparation.request_id,
                    dm_text=dm_text,
                    world_update=world_update,
                )
                if strikes.starts and not active_encounter(session, campaign_id):
                    start_encounter(session, campaign_id, strikes.enemy_keys, strikes.display_names, [])  # fmt: skip
                    add_event(
                        session, campaign_id, "combat_classified",
                        {"trigger": strikes.trigger, "evidence": strikes.evidence, "enemy_templates": list(strikes.enemy_keys),
                         "display_names": list(strikes.display_names), "duel": False},
                        action_request_id=preparation.request_id,
                    )  # fmt: skip
                ambushed = not combat_events and (
                    strikes.starts or _set_upon(session, campaign_id, [])
                )
                if not combat_events and not ambushed:
                    inner.listen(session, campaign_id)
                session.commit()
                started_encounter = encounter_detail(session, campaign_id) if ambushed else None
                logger.info(
                    "Roll narration finalization committed",
                    extra={
                        "campaign_id": campaign_id,
                        "action_request_id": preparation.request_id,
                        "operation_stage": "finalized",
                    },
                )
            yield emitter.emit(
                "choices_updated",
                {
                    "choices": list(world_update.choices),
                    "location": world_update.location,
                    "objective": world_update.objective,
                    "summary": world_update.summary,
                },
            )
            if started_encounter:
                yield emitter.emit("encounter_started", started_encounter)
            if combat_events:
                yield emitter.emit("combat_log", {"events": combat_events})
            if updated_encounter:
                yield emitter.emit("encounter_updated", updated_encounter)
                if updated_encounter.get("status") == "defeat":
                    yield emitter.emit(
                        "party_recovered",
                        {"message": "The party survived with a lasting setback."},
                    )
            yield emitter.emit("done", {"status": "complete", "authoritative_refresh": True})
        except asyncio.CancelledError as exc:
            _mark_failure(resources, preparation.request_id, exc, interrupted=True)
            raise
        except Exception as exc:
            logger.exception(
                "Roll resolution stream failed",
                extra={
                    "campaign_id": campaign_id,
                    "action_request_id": preparation.request_id,
                },
            )
            code, message, detail, retryable = _mark_failure(resources, preparation.request_id, exc)
            yield emitter.emit(
                "error",
                {
                    "code": code,
                    "message": message,
                    "detail": detail,
                    "retryable": retryable,
                    "dice_result_saved": True,
                },
            )
            yield emitter.emit("done", {"status": "failed", "authoritative_refresh": True})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers=stream_headers(correlation_id),
        background=BackgroundTask(after_a_move, resources.engine, resources.models, campaign_id),
    )
