from __future__ import annotations

from datetime import timezone
from collections.abc import Sequence
from dataclasses import replace
import itertools
import json
import logging
import re
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from dndllm26.game.adventure_store import is_story_quest
from dndllm26.game.stories import story_of
from dndllm26.game.skills import (
    feat_edge,
    psi_knack,
    ability_check_bonus,
    reliable_talent,
    skill_bonus,
    tool_bonus,
)
from dndllm26.game.caster_paths import lifts
from dndllm26.game.class_fights import lifts as class_lifts
from dndllm26.game.class_fights import mighty
from dndllm26.game.portents import use_portent
from dndllm26.game.influence import good_turn
from dndllm26.game.npc_memory import record_attitudes
from dndllm26.game.spellcasting import spend_spells
from dndllm26.game.story_magic import least_on, party_stealth
from dndllm26.game.harm import apply_harm
from dndllm26.game.coins import (
    _coin,
    numbers_in,
    count_coins,
    only_shown,
    gave_in_words,
    money_left,
    paid_in_words,
    right_way_round,
    took_in_words,
    hired_in_words,
    settle_payments,
    still_haggling,
    without_echo,
    without_promises,
)
from dndllm26.game.dice import RandomSource
from dndllm26.game.clock import (
    advance_clock,
    current_time,
    day_wears_on,
    set_since,
    time_in_words,
)
from dndllm26.game.recruits import apply_recruits
from dndllm26.game.paying import not_taken
from dndllm26.game.inspiration import award_inspiration, spend_inspiration
from dndllm26.game.lifecycle import playable_campaign
from dndllm26.core.errors import (
    ConflictError,
    NotFoundError,
    OperationInProgressError,
    ValidationError,
)
from dndllm26.db.models import (
    Campaign,
    GameEvent,
    Quest,
    AdventureSection,
    CampaignAdventure,
    ActionRequest,
    CampaignOpening,
    Character,
    Combatant,
    DiceRoll,
    Encounter,
    PendingRoll,
    Turn,
    WorldState,
    now_utc,
)
from dndllm26.game.help_action import helper_in
from dndllm26.game.ancestry import (
    SAVE_TRAITS,
    is_saving_throw,
    kept_d20,
    lucky,
    save_advantage,
)
from dndllm26.game.road import check_note, is_travel, trouble_check, whom_they_meet
from dndllm26.game.campaigns import (
    add_event,
    build_campaign_context,
    choices_from_state,
    get_or_create_world_state,
    get_pending_roll,
    pending_roll_snapshot,
    touch_campaign,
    with_finds,
)
from dndllm26.game.dice import (
    ROLL_RE,
    RollResult,
    normalize_formula,
    outcome_for,
    roll_formula,
)
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.progression import award_milestone, finish_quest
from dndllm26.game.text import is_similar_choice
from dndllm26.game.catalog import SKILL_ABILITIES, proficiency_bonus
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.types import (
    ActionPreparation,
    DiceRollSnapshot,
    RollPreparation,
    WorldSnapshot,
    WorldUpdate,
    PendingRollSnapshot,
)

logger = logging.getLogger(__name__)


def _request_by_key(
    session: Session,
    campaign_id: int,
    idempotency_key: str,
    operation: str,
) -> ActionRequest | None:
    return session.exec(
        select(ActionRequest)
        .where(ActionRequest.campaign_id == campaign_id)
        .where(ActionRequest.idempotency_key == idempotency_key)
        .where(ActionRequest.operation == operation)
    ).first()


def _request_age_seconds(request: ActionRequest) -> float:
    updated = request.updated_at
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    return max(0.0, (now_utc() - updated).total_seconds())


def dice_roll_snapshot(roll: DiceRoll) -> DiceRollSnapshot:
    if roll.id is None:
        raise ValueError("Dice roll has not been persisted")
    try:
        raw_rolls = json.loads(roll.rolls_json)
    except json.JSONDecodeError:
        raw_rolls = []
    rolls = tuple(int(value) for value in raw_rolls if isinstance(value, int))
    return DiceRollSnapshot(
        id=roll.id,
        pending_roll_id=roll.pending_roll_id,
        formula=roll.formula,
        rolls=rolls,
        modifier=roll.modifier,
        total=roll.total,
        dc=roll.dc,
        outcome=roll.outcome,
        reason=roll.reason,
    )


def recover_stale_operations(engine: Engine) -> int:
    """Mark every operation left by a previous process as retryable.

    Startup owns the database exclusively, so no processing row can still have a
    live producer regardless of its age.
    """

    with Session(engine) as session:
        rows = session.exec(select(ActionRequest).where(ActionRequest.status == "processing")).all()
        for request in rows:
            request.status = "interrupted"
            request.error_code = "process_restarted"
            request.error_message = "The operation was interrupted and can be retried safely."
            request.retryable = True
            request.updated_at = now_utc()
            session.add(request)
        if rows:
            session.commit()
        return len(rows)


ROAD_DIE: RandomSource | None = None  # tests swap in a fixed die
# Conditions that give disadvantage on ability checks outside fights (fights use their own -2).
# What a saving throw is against, when an item (a belt of dwarvenkind, a mantle of spell
# resistance) helps with some and not others.
SAVE_CAUSES = {
    "poison": ("poison", "venom", "toxin", "toxic"),
    "spells": ("spell", "magic", "enchant", "curse", "charm", "arcane", "hex"),
}


def _plain(hindrance: str) -> str:
    """Conditions in lower case; "Kael is hostile" keeps its name."""
    return hindrance if " is " in hindrance else hindrance.casefold()


CHECK_DISADVANTAGE = frozenset({"poisoned", "frightened"})  # exhaustion: -2 a level instead


class _GivenDice:
    """Numbers the player rolled on real dice, handed out in order."""

    def __init__(self, values: Sequence[int]) -> None:
        self.values = list(values)

    def randint(self, low: int, high: int) -> int:
        # A reroll the player didn't type (a lucky halfling's) is rolled by the app.
        if not self.values:
            import secrets

            return low + secrets.randbelow(high - low + 1)
        return self.values.pop(0)


def _group_check(
    session: Session,
    campaign_id: int,
    pending: PendingRoll,
    hero_outcome: str,
    dice: RandomSource | None,
) -> tuple[str, str]:
    """Sneaking as a party: everyone rolls, and it works if at least half of them pass."""
    companions = [
        character
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
        if character.role != "protagonist" and character.current_hp > 0
    ]
    if not companions:
        return hero_outcome, ""
    passes = int(hero_outcome == "success")
    parts = []
    from dndllm26.game.armor import stealth_hindrance

    for companion in companions:
        bonus = skill_bonus(companion, "Stealth") + party_stealth(session, campaign_id)
        natural = roll_formula("1d20", random_source=dice).total
        noisy = stealth_hindrance(companion, "Stealth")
        if noisy:
            natural = min(natural, roll_formula("1d20", random_source=dice).total)
        total = natural + bonus
        passed = total >= pending.dc
        passes += passed
        parts.append(
            f"{companion.name} {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} "
            f"({'passes' if passed else 'fails'}{f', {noisy}' if noisy else ''})"
        )
    size = len(companions) + 1
    outcome = "success" if passes * 2 >= size else "failure"
    return outcome, f" Group check: {'; '.join(parts)}. {passes} of {size} pass: {outcome}."


def _given_dice(formula: str, values: Sequence[int], use_inspiration: bool) -> _GivenDice:
    match = ROLL_RE.match(normalize_formula(formula))
    if not match:
        raise ValidationError("This roll cannot be entered by hand.")
    count, sides = int(match.group(1) or "1"), int(match.group(2))
    allowed = {count, count + 1} if use_inspiration and count == 1 and sides == 20 else {count}
    if len(values) not in allowed:
        raise ValidationError(f"Enter {count} die result{'s' if count > 1 else ''} for {formula}.")
    if any(not 1 <= int(value) <= sides for value in values):
        raise ValidationError(f"Each die must show a number from 1 to {sides}.")
    return _GivenDice([int(value) for value in values])


def _not_while_hunted(session: Session, campaign_id: int) -> None:
    """Somebody is right behind the hero: first things first. Whoever the hero was after is gone, though."""
    from dndllm26.game import chase

    from dndllm26.game.crime import trade

    if why := chase.pressing(session, campaign_id) or trade.busy(session, campaign_id):
        raise ConflictError(why)
    chase.let_go(session, campaign_id)


def prepare_action(
    session: Session,
    *,
    campaign_id: int,
    idempotency_key: str,
    action: str,
    prompt_history_limit: int = 24,
    stale_seconds: int = 900,
) -> ActionPreparation:
    playable_campaign(session, campaign_id)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).first()
    if opening and opening.status != "complete":
        raise ConflictError("Generate the campaign opening before submitting an action.")

    existing = _request_by_key(session, campaign_id, idempotency_key, "action")
    if existing:
        if existing.action_text != action:
            raise ConflictError("This idempotency key was already used for a different action.")
        if existing.id is None:
            raise RuntimeError("Action request is missing its id")
        pending = (
            session.get(PendingRoll, existing.pending_roll_id) if existing.pending_roll_id else None
        )
        if existing.status in {"complete", "roll_required"}:
            context = build_campaign_context(
                session,
                campaign_id,
                turn_limit=prompt_history_limit,
                exclude_turn_id=existing.player_turn_id,
            )
            return ActionPreparation(
                request_id=existing.id,
                campaign_id=campaign_id,
                idempotency_key=idempotency_key,
                action_text=action,
                context=context,
                replay_status=existing.status,
                pending_roll=pending_roll_snapshot(pending) if pending else None,
            )
        if existing.status == "processing":
            if _request_age_seconds(existing) < stale_seconds:
                raise OperationInProgressError("This action is already being processed.")
            # A stale in-process request can be resumed safely because the player turn
            # is linked to this request and will not be inserted again.
        elif existing.status not in {"failed", "interrupted"} or not existing.retryable:
            raise ConflictError("This action cannot be retried with the same idempotency key.")
        existing.status = "processing"
        existing.error_code = None
        existing.error_message = None
        existing.retryable = False
        existing.updated_at = now_utc()
        session.add(existing)
        session.commit()
        context = build_campaign_context(
            session,
            campaign_id,
            turn_limit=prompt_history_limit,
            exclude_turn_id=existing.player_turn_id,
        )
        return ActionPreparation(
            request_id=existing.id,
            campaign_id=campaign_id,
            idempotency_key=idempotency_key,
            action_text=action,
            context=context,
        )

    if get_pending_roll(session, campaign_id):
        raise ConflictError("Resolve the pending dice roll before submitting another action.")
    recoverable = session.exec(
        select(ActionRequest)
        .where(ActionRequest.campaign_id == campaign_id)
        .where(ActionRequest.status.in_(["failed", "interrupted"]))
        .where(ActionRequest.retryable.is_(True))
        .order_by(ActionRequest.updated_at.desc(), ActionRequest.id.desc())
    ).first()
    if recoverable:
        raise ConflictError(
            "Retry the interrupted campaign operation before submitting another action."
        )

    from dndllm26.game.combat import active_encounter

    if active_encounter(session, campaign_id) is not None:
        raise ConflictError(
            "You're in a fight. Pick an action, or write what you do under Try anything."
        )
    _not_while_hunted(session, campaign_id)
    from dndllm26.game.evening.bones import get_up

    get_up(session, campaign_id)  # whoever does something else has left the dice table
    from dndllm26.game.spirits import reckon

    reckon(session, campaign_id)

    context = build_campaign_context(
        session,
        campaign_id,
        turn_limit=prompt_history_limit,
    )
    request = ActionRequest(
        campaign_id=campaign_id,
        idempotency_key=idempotency_key,
        operation="action",
        status="processing",
        action_text=action,
        request_payload_json=json.dumps({"action": action}, sort_keys=True, separators=(",", ":")),
    )
    try:
        session.add(request)
        session.flush()
        if request.id is None:
            raise RuntimeError("Action request id was not generated")
        from dndllm26.game.retell import snapshot_turn

        snapshot_turn(session, campaign_id, request.id)
        player_turn = Turn(
            campaign_id=campaign_id,
            action_request_id=request.id,
            speaker="Player",
            content=action,
        )
        session.add(player_turn)
        session.flush()
        from dndllm26.game.delves import run as delves
        from dndllm26.game.progression import settled

        from dndllm26.game.delves.sealed import answer_in_words
        from dndllm26.game.journeys.travel import afoot
        from dndllm26.game.ships.voyage import aboard

        answered = answer_in_words(session, campaign_id, action)
        stepped = "answered" if answered else delves.walk(session, campaign_id, action)
        travels = (
            not delves.inside(session, campaign_id)
            and not delves.nearly_there(session, campaign_id, action)
            and not aboard(session, campaign_id)
            and not afoot(session, campaign_id)
            and is_travel(action, in_town=settled(session, campaign_id))
        )
        met_on_the_way = False
        if travels:
            roll, trouble = trouble_check(current_time(session, campaign_id)[1], ROAD_DIE)
            session.add(
                Turn(campaign_id=campaign_id, speaker="System", content=check_note(roll, trouble))
            )
            session.flush()
            met = whom_they_meet(session, campaign_id)
            from dndllm26.game.wayside import come_upon, last_note, wayside_line

            note = last_note(session, campaign_id)
            come_upon(session, campaign_id, action, trouble=trouble, note=note)
            session.flush()
            context = replace(context, world=replace(
                context.world, trouble=trouble, wandering=met, wayside=wayside_line(session, campaign_id),
            ))  # fmt: skip
            met_on_the_way = bool(trouble or context.world.wayside)
        if met_on_the_way:
            delves.held_up(session, campaign_id, action)
        elif not stepped:
            stepped = "entered" if delves.enter_in_words(session, campaign_id, action) else ""
        if stepped:
            context = build_campaign_context(
                session, campaign_id, turn_limit=prompt_history_limit,
                exclude_turn_id=player_turn.id,
            )  # fmt: skip
        from dndllm26.game.wild_shape import shape_in_words

        if changed := shape_in_words(session, campaign_id, action):
            was = context.world
            context = build_campaign_context(
                session, campaign_id, turn_limit=prompt_history_limit,
                exclude_turn_id=player_turn.id,
            )  # fmt: skip
            context = replace(
                context, world=replace(context.world, trouble=was.trouble, wandering=was.wandering)
            )
        from dndllm26.game.story_magic import cast_in_words, magic_lines

        if told := cast_in_words(session, campaign_id, request.id, action):
            if any("Knock" in one for one in told):
                delves.open_by_magic(session, campaign_id, action)
            context = replace(
                build_campaign_context(
                    session, campaign_id, turn_limit=prompt_history_limit,
                    exclude_turn_id=player_turn.id,
                ),
            )  # fmt: skip
            context = replace(
                context,
                world=replace(
                    context.world, just_cast=told, magic_at_work=magic_lines(session, campaign_id),
                    trouble=bool(travels and trouble),
                ),
            )  # fmt: skip
        from dndllm26.game.downtime import spend_days_in_words

        from dndllm26.game.crafting import learn_in_words, make_in_words

        from dndllm26.game.deals import close_in_words, peace_at_the_door

        from dndllm26.game.campaigns import as_if_in_town
        from dndllm26.game.hired_spells import hire_in_words

        made = peace_at_the_door(session, campaign_id, action)
        with as_if_in_town(session, campaign_id, action, context.world.places_visited):
            made = (
                made
                or learn_in_words(session, campaign_id, action)
                or make_in_words(session, campaign_id, action)
                or hire_in_words(session, campaign_id, action)
            )
        with as_if_in_town(session, campaign_id, action, context.world.places_visited, near=True):
            made = made or close_in_words(session, campaign_id, action)
        from dndllm26.game.holdings import see_to_it

        with as_if_in_town(session, campaign_id, action, context.world.places_visited):
            looks_in = see_to_it(session, campaign_id, action)
        if made or spend_days_in_words(session, campaign_id, action) or looks_in:
            session.flush()
            context = build_campaign_context(
                session, campaign_id, turn_limit=prompt_history_limit,
                exclude_turn_id=player_turn.id,
            )  # fmt: skip
            context = replace(context, world=replace(context.world, just_played=made))
        from dndllm26.game.finds import look_ahead, take_in_words

        look_ahead(session, campaign_id, action)
        from dndllm26.game.charts import named_at_last

        unfolded = named_at_last(session, campaign_id)
        carried_off = take_in_words(session, campaign_id, action)
        carried_off = f"{carried_off} {unfolded}".strip() if unfolded else carried_off
        session.flush()
        context = replace(context, world=with_finds(session, campaign_id, context.world))
        if carried_off:
            context = build_campaign_context(
                session, campaign_id, turn_limit=prompt_history_limit,
                exclude_turn_id=player_turn.id,
            )  # fmt: skip
            context = replace(context, world=replace(context.world, just_played=carried_off))
        from dndllm26.game.venoms import harvest_ahead, harvesting, used_in_words

        dosed = used_in_words(session, campaign_id, action)
        refused = harvest_ahead(session, campaign_id, action)
        from dndllm26.game.plagues import in_the_filth, ointment

        salved = ointment(session, campaign_id, action)
        in_the_filth(session, campaign_id, action)
        for said in filter(None, (dosed, salved)):
            session.add(Turn(
                campaign_id=campaign_id, action_request_id=request.id, speaker="System", content=said
            ))  # fmt: skip
        session.flush()
        context = replace(context, world=replace(
            context.world, just_dosed=dosed, milking=harvesting(session, campaign_id),
            just_played=salved or refused or context.world.just_played,
        ))  # fmt: skip
        from dndllm26.game.rest_words import rest_in_words

        if rested := rest_in_words(session, campaign_id, action):
            session.flush()
            context = build_campaign_context(
                session, campaign_id, turn_limit=prompt_history_limit,
                exclude_turn_id=player_turn.id,
            )  # fmt: skip
            context = replace(context, world=replace(context.world, just_played=rested))
        from dndllm26.game.campaigns import on_the_way_to

        context = replace(context, world=on_the_way_to(session, campaign_id, action, context.world))
        from dndllm26.game.temple import first_waking

        if woke := first_waking(session, campaign_id):
            before = context.world.just_played
            context = replace(
                context,
                world=replace(context.world, just_played=f"{woke} {before}".strip()),
            )
        if changed:
            context = replace(
                context,
                world=replace(
                    context.world, just_played=f"{changed} {context.world.just_played}".strip()
                ),
            )
        from dndllm26.game.offers import accept_in_words

        if sold := accept_in_words(session, campaign_id, action):
            context = replace(context, world=replace(context.world, just_sold=sold))
        else:
            from dndllm26.game.buy_words import trade_in_words

            traded = trade_in_words(
                session, campaign_id, action, player_turn, context.world.places_visited
            )
            if traded.lines or traded.note:
                context = replace(
                    context,
                    world=replace(
                        context.world, just_sold=traded.lines,
                        just_played=f"{context.world.just_played} {traded.note}".strip(),
                    ),
                )  # fmt: skip
        request.player_turn_id = player_turn.id
        request.updated_at = now_utc()
        session.add(request)
        add_event(
            session,
            campaign_id,
            "player_action",
            {"content": action},
            action_request_id=request.id,
        )
        touch_campaign(session, campaign_id)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise OperationInProgressError(
            "Another campaign operation is already in progress."
        ) from exc
    if stepped:
        context = replace(context, world=replace(context.world, delve_step=stepped))
    return ActionPreparation(
        request_id=request.id,
        campaign_id=campaign_id,
        idempotency_key=idempotency_key,
        action_text=action,
        context=context,
    )


def create_pending_roll(
    session: Session,
    *,
    request_id: int,
    decision: RollDecisionOutput,
) -> PendingRollSnapshot:
    request = session.get(ActionRequest, request_id)
    if not request:
        raise NotFoundError("Action request not found.")
    if request.pending_roll_id:
        existing = session.get(PendingRoll, request.pending_roll_id)
        if existing:
            return pending_roll_snapshot(existing)
    if request.status != "processing":
        raise ConflictError("Action request is no longer awaiting a roll decision.")
    active = get_pending_roll(session, request.campaign_id)
    if active:
        raise ConflictError("A dice roll is already pending for this campaign.")

    protagonist = session.exec(
        select(Character)
        .where(Character.campaign_id == request.campaign_id)
        .where(Character.role == "protagonist")
    ).first()
    ability_name = decision.ability.casefold().split()[0]
    skill_name = (
        next(
            (known for known in SKILL_ABILITIES if known.casefold() == decision.skill.casefold()),
            decision.skill.title(),
        )
        if decision.skill
        else None
    )
    if skill_name in SKILL_ABILITIES:
        ability_name = SKILL_ABILITIES[skill_name]
    modifier = 0
    if protagonist and hasattr(protagonist, ability_name):
        modifier = (
            skill_bonus(protagonist, skill_name, ability_name)
            if skill_name
            else ability_check_bonus(protagonist, ability_name)
        )
        if ability_name == "dexterity":
            modifier += tool_bonus(protagonist, skill_name, request.action_text)
    party = session.exec(
        select(Character).where(Character.campaign_id == request.campaign_id)
    ).all()
    saving = is_saving_throw(decision.ability, decision.skill)
    trait = None
    if saving and protagonist and hasattr(protagonist, ability_name):
        from dndllm26.game.magic_items import save_bonus, save_edge
        from dndllm26.game.saves import DANGER_SENSE_LEVEL, aura_bonus, trained_saves
        from dndllm26.game.scores import modifier as score_modifier

        trained = trained_saves(protagonist)
        modifier = (
            score_modifier(protagonist, ability_name)
            + save_bonus(protagonist)
            + (proficiency_bonus(protagonist.level) if ability_name in trained else 0)
            + aura_bonus(party)
        )
        trait = save_advantage(
            protagonist.ancestry,
            ability_name,
            f"{decision.reason} {decision.narration} {request.action_text}",
        )
        if (
            trait is None
            and ability_name == "dexterity"
            and protagonist.character_class == "Barbarian"
            and protagonist.level >= DANGER_SENSE_LEVEL
        ):
            trait = "Danger Sense"
        if trait is None:
            from dndllm26.game.bastions.house import steeled

            trait = "Inner peace" if steeled(protagonist, ability_name) else None
        if trait is None:
            cause = f"{decision.reason} {decision.narration} {request.action_text}".casefold()
            against = next(
                (
                    what
                    for what, words in SAVE_CAUSES.items()
                    if any(word in cause for word in words)
                ),
                "",
            )
            trait = save_edge(protagonist, against) if against else None
    lacking = ""
    if protagonist:
        from dndllm26.game.exhaustion import exhaustion_penalty
        from dndllm26.game.skills import tools_missing

        modifier -= exhaustion_penalty(protagonist)
        if not saving:
            lacking = tools_missing(protagonist, skill_name, request.action_text)
    formula = f"1d20{modifier:+d}" if modifier else "1d20"
    helper = trait or (None if saving else helper_in(request.action_text, party))
    if not helper and not saving and protagonist:
        from dndllm26.game.wondrous import advantage_item

        helper = advantage_item(protagonist, skill_name) or feat_edge(
            protagonist, skill_name, request.action_text
        )
    hindrance = (
        next(
            (
                condition
                for condition in json.loads(protagonist.conditions_json or "[]")
                if str(condition).casefold() in CHECK_DISADVANTAGE and not saving
            ),
            None,
        )
        if protagonist
        else None
    )
    if protagonist:
        from dndllm26.game.curios import luck_today

        luck = luck_today(protagonist)
        helper = helper or ("The Jester" if luck == "jester" else None)
        hindrance = hindrance or ("The Fool" if luck == "fool" else None)
    if hindrance is None and protagonist:
        from dndllm26.game.armor import stealth_hindrance

        hindrance = stealth_hindrance(protagonist, decision.skill)
    if hindrance is None and protagonist and not saving:
        from dndllm26.game.open_air import hides_things

        hindrance = hides_things(session, request.campaign_id, skill_name) or None
    if not saving:
        from dndllm26.game.influence import edge_from_feelings

        likes, dislikes = edge_from_feelings(
            session, request.campaign_id, skill_name, request.action_text
        )
        helper, hindrance = helper or likes or None, hindrance or dislikes or None
    boosts: dict[str, str] = {}
    if protagonist and not saving:
        from dndllm26.game.goods import gear_bonus
        from dndllm26.game.story_magic import help_on_check

        lift, thing = gear_bonus(protagonist, skill_name, request.action_text)
        if lift:
            modifier += lift
            formula = f"1d20{modifier:+d}" if modifier else "1d20"
            lacking = f"{thing} is worth {lift:+d}."

        magic = help_on_check(
            session, request.campaign_id, protagonist, ability_name, skill_name,
            request.action_text,
        )  # fmt: skip
        helper, boosts = helper or magic.edge or None, magic.dice
        if magic.flat:
            modifier += magic.flat
            formula = f"1d20{modifier:+d}" if modifier else "1d20"
    pending = PendingRoll(
        campaign_id=request.campaign_id,
        action_request_id=request.id,
        action_text=request.action_text,
        formula=formula,
        ability=decision.ability,
        skill=decision.skill,
        dc=decision.dc,
        reason=" ".join(
            part for part in (decision.reason or "Resolve the uncertain outcome.", lacking) if part
        ),
        narration=decision.narration,
        status="pending",
        context_json=json.dumps(
            {
                **({"helped_by": helper} if helper else {}),
                **({"hindered_by": _plain(str(hindrance))} if hindrance else {}),
                **({"bonus_dice": boosts} if boosts else {}),
            }
        ),
    )
    try:
        session.add(pending)
        session.flush()
        request.pending_roll_id = pending.id
        request.status = "roll_required"
        request.updated_at = now_utc()
        session.add(request)
        add_event(
            session,
            request.campaign_id,
            "roll_required",
            {
                "pending_roll_id": pending.id,
                "formula": pending.formula,
                "ability": pending.ability,
                "skill": pending.skill,
                "dc": pending.dc,
                "reason": pending.reason,
            },
            action_request_id=request.id,
        )
        session.commit()
        session.refresh(pending)
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError("A dice roll is already pending for this campaign.") from exc
    return pending_roll_snapshot(pending)


def mark_request_failed(
    session: Session,
    *,
    request_id: int,
    code: str,
    message: str,
    retryable: bool,
    interrupted: bool = False,
) -> None:
    request = session.get(ActionRequest, request_id)
    if not request or request.status == "complete":
        return
    request.status = "interrupted" if interrupted else "failed"
    request.error_code = code[:80]
    request.error_message = message[:500]
    request.retryable = retryable
    request.updated_at = now_utc()
    session.add(request)
    add_event(
        session,
        request.campaign_id,
        "operation_interrupted" if interrupted else "operation_failed",
        {"code": code, "retryable": retryable},
        action_request_id=request.id,
    )
    session.commit()


def _world_snapshot(state: WorldState) -> WorldSnapshot:
    return WorldSnapshot(
        current_location=state.current_location,
        active_objective=state.active_objective,
        scene_summary=state.scene_summary,
        choices=tuple(choices_from_state(state)),
        facts=tuple(json.loads(state.facts_json)),
        npcs=tuple(json.loads(state.npcs_json)),
    )


def current_world_snapshot(session: Session, campaign_id: int) -> WorldSnapshot:
    return _world_snapshot(get_or_create_world_state(session, campaign_id))


FIGHT_CHECKS = {"hide", "cunning hide", "shove", "grapple", "study", "surrender", "flee"}
COINS_COUNTED = "coins_counted"
RETOLD_FOR = 3  # moves for which coins without a number are the ones just counted


def _just_counted(session: Session, campaign_id: int, within: int = RETOLD_FOR) -> bool:
    last = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == COINS_COUNTED)
        .order_by(GameEvent.id.desc())
    ).first()
    if last is None:
        return False
    moves = select(GameEvent.id).where(
        GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action"
    )
    return len(session.exec(moves.where(GameEvent.id > last)).all()) < within


def earned_inspiration(reason: str, outcome: str | None) -> str:
    """Why the hero earns Inspiration, if they do: a move that just failed doesn't."""
    return "" if outcome == "failure" else reason


_AGAIN = re.compile(r"\b(?:again|another|more|second|also|other)\b", re.I)


# "jewels valued": what was done with them, and nothing new.
_LOOKED_AT = re.compile(
    r" (?:valued|appraised|examined|inspected|counted|identified|sold|returned|delivered|opened|read|cleaned)$"
)


_ONE_MORE = re.compile(
    r"\b(?:another|second|third|two|three|four|several|both|more|extra|new|identical|pair of|a few|handful)\b",
    re.I,
)


def _the_same_one(item: str, pack: Sequence[str], told: str) -> bool:
    """The small wooden box that the hero has carried since the harbor, looked at again: not a third box. Arrows, rations and
    whatever else a shop sells by the dozen may come twice."""
    from dndllm26.game.goods import GOODS
    from dndllm26.game.inventory import parse_entry

    mine = parse_entry(item)
    if mine is None or mine[1] != 1 or _coin(item) is not None or _ONE_MORE.search(told):
        return False
    sold = {name for name, *_rest in GOODS}
    if mine[0] in sold or len(mine[0].split()) < 2:
        return False
    return any(have[0] == mine[0] for have in map(parse_entry, pack) if have)


def _not_twice(session: Session, campaign_id: int, gained: list[str], said: str) -> list[str]:
    """ "Thank you," says the sergeant in the next scene, "here are your 50 gold": the same sum told
    twice is one reward. Unless the player asked for another."""
    if _AGAIN.search(said):
        return gained
    moves = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .order_by(GameEvent.id.desc())
        .limit(2)
    ).all()
    if len(moves) < 2:
        return gained
    paid: set[tuple[str, int]] = set()
    had: set[str] = set()  # "a fine rapier in the chest", and then "I take the rapier": one rapier
    for payload in session.exec(
        select(GameEvent.payload_json).where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type == "inventory_changed",
            GameEvent.id > moves[-1],
        )
    ).all():
        things = [str(item) for item in json.loads(payload).get("gained", [])]
        coins = [_coin(item) for item in things]
        paid |= {(name, amount) for name, amount in filter(None, coins) if amount}
        had |= {_plain_name(item) for item in things if _coin(item) is None}
    return [
        item
        for item in gained
        if not ((coin := _coin(item)) and coin in paid)
        and not (coin is None and _LOOKED_AT.sub("", _plain_name(item)) in had)
    ]


_ABOUT_PAY = re.compile(
    r"\b(?:pay\w*|paid|gold|coins?|money|reward\w*|collect\w*|earn\w*|wages?|jobs?|work\w*|sell\w*|sold|bring\w*|deliver\w*|"
    r"owe\w*|bet\w*|win\w*|perform\w*|play\w*|gp|sp)\b", re.I,
)  # fmt: skip
_PAYS_OUT = re.compile(r"\b(?:hand\w*|giv\w+|gave|pay\w*|paid|count\w*|press\w*|drop\w*)\b", re.I)


def _paid_already(
    session: Session, campaign_id: int, gained: list[str], said: str, told: str
) -> list[str]:
    """The boy with the kite paid his twenty gold on the hill, and again at the quay when the hero had only come
    for her supper. Coins that somebody hands over a second time, within ten moves and without having been
    asked, are the same coins. Returns those."""
    coins = [(item, coin) for item in gained if (coin := _coin(item)) and (coin[1] or 0) > 1]
    if not coins or not told or _ABOUT_PAY.search(said) or _AGAIN.search(said):
        return []
    moves = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .order_by(GameEvent.id.desc())
        .limit(10)
    ).all()
    had = {
        coin
        for payload in session.exec(
            select(GameEvent.payload_json).where(
                GameEvent.campaign_id == campaign_id,
                GameEvent.event_type == "inventory_changed",
                GameEvent.id > (moves[-1] if moves else 0),
            )
        ).all()
        for item in json.loads(payload).get("gained", [])
        if (coin := _coin(str(item)))
    }
    before = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM", Turn.content != told)
        .order_by(Turn.id.desc())
        .limit(10)
    ).all()

    def payers(scene: str, amount: int) -> set[str]:
        sentences = re.split(r"(?<=[.!?])[\"”]?\s+", scene)
        if not any(amount in numbers_in(one) and _PAYS_OUT.search(one) for one in sentences):
            return set()
        return set(re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", scene))

    return [
        item
        for item, (name, amount) in coins
        if (name, amount) in had
        and any(payers(told, amount or 0) & payers(scene, amount or 0) for scene in before)
    ]


def _plain_name(item: str) -> str:
    """ "the finely crafted Rapier (1)" -> "finely crafted rapier"."""
    return re.sub(r"^(?:an?|the|your) |\s*\(\d+\)$", "", item.casefold().strip()).strip()


_SALE = re.compile(r"\b(?:sold|auction\w*|the sale|bid(?:s|ding|der)?|buyer)\b", re.I)
_CHANGES_HANDS = r"(?:sold|hand(?:s|ed)? over|handed|rolls? (?:it )?up|carr(?:y|ies) (?:it )?(?:off|away)|takes?|goes to|wraps?)"


def _sold_in_story(
    session: Session, campaign_id: int, gained: Sequence[str], told: str, pack: Sequence[str]
) -> list[str]:
    """What somebody has just paid for in the story and carried off, but nobody took out of the pack:
    the painting that brought 400 gold at the auction."""
    if not any(_coin(item) for item in gained):
        return []
    scenes = f"{_last_told(session, campaign_id)} {told}"
    if not _SALE.search(told) and not _SALE.search(scenes):
        return []
    gone = []
    for item in pack:
        if _coin(item) is not None:
            continue
        thing = _plain_name(item).split()[-1]
        near = rf"\b{re.escape(thing)}\b[^.!?]{{0,60}}\b{_CHANGES_HANDS}\b"
        after = rf"\b{_CHANGES_HANDS}\b[^.!?]{{0,30}}\b(?:the|your|his|her) (?:\w+ )?{re.escape(thing)}\b"
        if (
            len(thing) > 3
            and re.search(
                rf"\b{re.escape(thing)}\b[^.!?]*(?:[.!?][^.!?]*){{0,3}}\bsold\b|\bsold\b[^.!?]*(?:[.!?][^.!?]*){{0,3}}\b{re.escape(thing)}\b",
                scenes,
                re.I,
            )
            and re.search(f"{near}|{after}", scenes, re.I)
        ):
            gone.append(item)
    return gone if len(gone) == 1 else []


def _last_told(session: Session, campaign_id: int) -> str:
    """The scenes the player has just read, for what "the map" was."""
    return " ".join(
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc())
            .limit(3)
        ).all()
    )


ON_THE_COUNTER = "shown_for_sale"


def _off_the_counter(
    session: Session, campaign_id: int, gained: Sequence[str], lost: Sequence[str], told: str
) -> list[str]:
    """What a seller had laid on the counter a scene or two ago, now that it's paid for: "Fifteen hundred,
    then. The amulet is yours."""
    if not any(_coin(item) for item in lost):
        return []
    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == ON_THE_COUNTER)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if last is None:
        return []
    moves = session.exec(
        select(GameEvent.id).where(
            GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action",
            col(GameEvent.id) > (last.id or 0),
        )
    ).all()  # fmt: skip
    if len(moves) > 3:
        return []
    scene, have = told.casefold(), " ".join(gained).casefold()
    items = []
    for item in json.loads(last.payload_json).get("items", []):
        noun = str(item).casefold().split(" of ")[0].split()[-1]
        if noun in scene and noun not in have and re.search(
            r"\b(?:yours|slides?|hands?|gives?|passes|wraps?|takes?|deal)\b", scene
        ):  # fmt: skip
            items.append(str(item))
    return items


def _apply_inventory(
    session: Session,
    campaign_id: int,
    world_update: WorldUpdate,
    dm_text: str = "",
    dice: RandomSource | None = None,
) -> None:
    """Put what the story says the hero gained or lost into their inventory."""
    from dndllm26.game.loot import without_paid_loot
    from dndllm26.game.inventory import COIN_VALUES
    from dndllm26.game.market import purse_copper, purse_text

    from dndllm26.game.holdings import (
        bought_in_story,
        found_again,
        settled_in_story,
        without_buildings,
        without_takings,
        without_titles,
    )
    from dndllm26.game.offers import closed_in_scene, find_offers, without_settled
    from dndllm26.game.price_tag import paid_for

    if dm_text:
        closed_in_scene(session, campaign_id, dm_text, world_update.said)
    came, went = right_way_round(
        world_update.items_gained, world_update.items_lost, dm_text, world_update.said
    )
    came += paid_in_words(came, dm_text, world_update.said)
    world_update = replace(world_update, items_gained=tuple(came), items_lost=tuple(went))
    gained = without_paid_loot(session, campaign_id, world_update.items_gained)
    if shown := only_shown(gained, world_update.items_lost, dm_text, world_update.said):
        gained = [item for item in gained if item not in shown]
        add_event(session, campaign_id, ON_THE_COUNTER, {"items": shown})
    else:
        gained = [*gained, *_off_the_counter(session, campaign_id, gained, went, dm_text)]
    gained = _not_twice(session, campaign_id, gained, world_update.said)
    if same := _paid_already(session, campaign_id, gained, world_update.said, dm_text):
        gained = [item for item in gained if item not in same]
        line = f"The {' and '.join(same)} are in the purse already, from before."
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    gained, lost = without_settled(session, campaign_id, gained, list(world_update.items_lost))
    world_update = replace(world_update, items_gained=tuple(gained), items_lost=tuple(lost))
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None:
        return
    if dm_text:
        given_up = without_promises(world_update.items_lost, dm_text)
        pack = [str(one) for one in json.loads(hero.inventory_json)]
        gained = [item for item in gained if not _the_same_one(item, pack, dm_text)]
        world_update = replace(world_update, items_gained=tuple(gained))
        offered = bool(find_offers(dm_text, world_update.said, pack, hero.level))
        from dndllm26.game.buy_words import at_the_shelf_price, only_asks_price

        asks_only = (
            only_asks_price(world_update.said)
            and any(_coin(one) for one in gained)
            and any(_coin(one) is None for one in given_up)
        )
        haggling = asks_only or still_haggling(gained, dm_text, on_the_table=offered)
        if asks_only and not still_haggling(gained, dm_text, on_the_table=offered):
            line = f"{hero.name} has only asked: nothing is sold yet, and the goods are still in the pack."
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        if haggling:
            given_up = [item for item in given_up if _coin(item) is not None]
            gained = [item for item in gained if _coin(item) is None]  # it isn't paid yet
        gained += took_in_words(world_update.said, _last_told(session, campaign_id), pack, gained)
        if world_update.said and not haggling:
            named = " ".join(given_up).casefold()
            given_up += [
                item
                for item in gave_in_words(world_update.said, dm_text, pack)
                if item.casefold() not in named and item not in gained
            ]
        gained = without_echo(gained, world_update.items_lost, dm_text)
        gained, counted = count_coins(
            without_promises(gained, dm_text),
            dm_text,
            hero.level,
            dice,
            said=world_update.said,
            recount=not _just_counted(session, campaign_id),
        )
        if not lost and not world_update.quest_completed:
            from dndllm26.game.talk_money import worth_of_talk

            gained, note = worth_of_talk(
                session, campaign_id, gained, dm_text, world_update.said, hero.level
            )
            if note:
                counted = ""
                session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
        if not money_left(world_update.said, dm_text):
            given_up = [item for item in given_up if _coin(item) is None]
        lost, paid = settle_payments(
            given_up,
            dm_text,
            world_update.said,
            purse_copper(hero),
        )
        if dear := [
            coin for item in given_up
            if item not in lost and (coin := _coin(item)) and coin[1]
            and coin[1] * COIN_VALUES[coin[0]] > purse_copper(hero)
        ]:  # fmt: skip
            # The scene may have paid it all the same: then the player should know that it didn't happen.
            line = (
                f"{hero.name} hasn't got {dear[0][1]:,} {dear[0][0]} (the purse holds {purse_text(hero)}): "
                "no coin has changed hands, and the deal isn't done."
            )
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        elif not haggling:
            gained, lost, bill, note = paid_for(
                world_update.said, dm_text, gained, lost, purse_copper(hero), purse_text(hero), hero.name,
                _last_told(session, campaign_id),
            )  # fmt: skip
            paid = bill or paid
            if note:
                session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
        gained, lost, note = at_the_shelf_price(session, campaign_id, hero, gained, list(lost))
        if note:
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
        if hired := hired_in_words(world_update.said, dm_text, lost, purse_copper(hero)):
            lost, paid = [*lost, hired], hired
        gained = without_takings(
            session, campaign_id, without_buildings(gained), dm_text, world_update.location
        )
        if not bought_in_story(session, campaign_id, world_update.said, dm_text, lost):
            found_again(session, campaign_id)
        settled_in_story(session, campaign_id, world_update.said, dm_text)
        gained = without_titles(session, campaign_id, gained)
        from dndllm26.game.deals import into_ventures

        lost = into_ventures(session, campaign_id, world_update.said, dm_text, list(lost))
        from dndllm26.game.jobs import after_advances
        from dndllm26.game.owing import on_credit, paid_in_a_move

        gained = after_advances(
            session, campaign_id, gained, dm_text, done=bool(world_update.quest_completed)
        )
        gained = on_credit(
            session, campaign_id, hero.level, gained, lost, world_update.said, dm_text
        )
        paid_in_a_move(session, campaign_id, lost, world_update.said, dm_text)
        named = " ".join(lost).casefold()
        lost = [*lost, *(item for item in _sold_in_story(session, campaign_id, gained, dm_text, pack)
                         if _plain_name(item) not in named)]  # fmt: skip
        world_update = replace(world_update, items_gained=tuple(gained), items_lost=tuple(lost))
        if paid:
            line = f"You hand over {paid}."
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
        if counted:
            add_event(session, campaign_id, COINS_COUNTED, {"gold": counted})
            line = f"You count the coins: {counted}."
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    if not (world_update.items_gained or world_update.items_lost):
        return
    hero.inventory_json = json.dumps(
        apply_inventory_changes(
            json.loads(hero.inventory_json), world_update.items_gained, world_update.items_lost
        ),
        ensure_ascii=False,
    )
    session.add(hero)
    add_event(
        session,
        campaign_id,
        "inventory_changed",
        {
            "character": hero.name,
            "gained": list(world_update.items_gained),
            "lost": list(world_update.items_lost),
        },
    )


def _drop_stale_ideas(session: Session, campaign_id: int, state: WorldState) -> None:
    """A quest that has just ended is no longer an idea for the next move."""
    session.flush()
    over = session.exec(
        select(Quest.title).where(Quest.campaign_id == campaign_id, Quest.status != "active")
    ).all()
    ideas = [str(one) for one in json.loads(state.choices_json or "[]")]
    kept = [one for one in ideas if not any(f"“{title}”" in one for title in over)]
    if kept and len(kept) < len(ideas):
        state.choices_json = json.dumps(kept, ensure_ascii=False)
        session.add(state)


MAX_ACTIVE_QUESTS = 5


def _same_quest(first: str, second: str) -> bool:
    a, b = first.casefold().strip(" ."), second.casefold().strip(" .")
    return bool(a and b) and (a == b or a in b or b in a or is_similar_choice(first, second))


_LITTLE = frozenset(
    "about after again back before bring find from have help into investigate learn meet more must "
    "need some someone somewhere speak talk that their them then there these they this those with "
    "your hero quest task truth what when where which who will gold coin silver earn sell buy pays "
    "money price".split()
)


def _words(text: str) -> set[str]:
    found = re.findall(r"[a-z]{4,}", text.casefold().replace("'s", ""))
    return {word.removesuffix("s") for word in found} - _LITTLE


def _a_step_of(
    quest: Quest, title: str, objective: str, *, job: bool = False, about: str = ""
) -> bool:
    """ "Find Old Man Harrow" is a step of the job about Harrow Bridge, not a quest of its own.
    `about`: what else the job is known to be about, down to its secret."""
    if job and _words(title) & _words(quest.title):  # "Cellar Investigation", for the cellar job
        return True
    if job and (_words(title) - _DOING) & _words(about):  # "Rescue the clerk of dues"
        return True
    return len(_words(f"{title} {objective}") & _words(f"{quest.title} {quest.objective}")) >= 2


_DOING = frozenset(
    "ask banish catch chase clear confront deal defeat deliver discover end escort examine explore "
    "expose follow free gather haunt hunt kill lift locate meet protect question recover remove rescue "
    "retrieve return reveal rid save search secret solve stop trace track uncover unmask visit watch "
    "missing lost strange mysteriou matter case problem trouble truth behind about".split()
)


# Seeing somebody is a step, and nobody goes up a level for it.
_ONLY_A_TALK = re.compile(r"(?:meet(?:ing)?|see|visit|speak|talk)\b", re.I)


def _same_subject(first: str, second: str) -> bool:
    """ "Investigate the ghost" and "Banish the ghost" are one piece of business."""
    subject = [_words(title) - _DOING for title in (first, second)]
    if subject[0] and subject[0] == subject[1]:
        return True
    # "Handle Red Annis" and "Wanted: Red Annis"; "See to A Tooth in the Pie" and the job itself.
    if _full_names(first) & _full_names(second):
        return True
    short, long = sorted((first.casefold(), second.casefold()), key=len)
    return (
        len(_words(short) - _DOING) > 1
        and re.search(rf"\b{re.escape(short)}(?![\w-])", long) is not None
    )


def _much_alike(first: str, second: str) -> bool:
    """ "Night Work: take a passenger over the river without a lamp" is the ferryman's job, whatever it's called."""
    both = [{one.rstrip("s") for one in re.findall(r"[a-z]{4,}", text.casefold())} - _JOB_WORDS for text in (first, second)]  # fmt: skip
    return len(both[0] & both[1]) >= 2


_JOB_WORDS = set("offer offers job jobs pays when where with from that this they them their have help find will what after before into over about work need someone somebody hero gold piece".split())  # fmt: skip


def _full_names(title: str) -> set[str]:
    words = re.findall(r"[\w'’-]+[^\w\s]?", title)
    return {
        f"{one} {two}".rstrip(".,!?")
        for one, two in itertools.pairwise(words)
        if one[:1].isupper() and two[:1].isupper() and one[-1:].isalnum()
        and one not in {"The", "A", "An", "Of", "In", "Old"}
    }  # fmt: skip


def _is_about(quest: Quest, told: str) -> bool:
    """Whether a scene has anything to do with a quest: selling wine doesn't finish the business
    with Varrick's herbs. The opening's own quest is too general to tell."""
    if quest.title == "Answer the opening call" or len(told.split()) < 12:
        return True
    # "Duel as second" has nothing to do with buying The Second-Best Inn.
    about = _words(f"{quest.title} {quest.objective}") - {"first", "second", "third"}
    return bool(about & _words(told))


def _is_the_one(quest: Quest, active: Sequence[Quest], told: str) -> bool:
    """Whether a scene is about this quest, and about none of the others more. To lose one takes more than to win it."""
    if len(told.split()) < 12:
        return True
    there = _words(told)
    about = {one.title: len(_words(f"{one.title} {one.objective}") & there) for one in active}
    return about.get(quest.title, 0) >= max(2, *about.values())


_MEET = re.compile(
    r"^(?:find|locate|meet|see|visit|speak (?:with|to)|talk (?:with|to)|confront|question|interrogate|warn|"
    r"thank|apologi[sz]e to|ask)\s+(?P<who>.+)$",
    re.I,
)


def _met(title: str, told: str) -> bool:
    """A quest to find somebody is done once they are there, talking."""
    found = _MEET.match(title.strip(" ."))
    if not found or not found["who"][:1].isupper():
        return False
    spoken = re.search(r"[\"“”]", told)
    # There in person: "I don't know who wrote of Sabine Thorne," says the cook's boy, and she's nowhere.
    teller = re.sub(r"[\"“][^\"”]*[\"”]", " ", told)
    name = re.escape(found["who"])
    says_so = rf"\b(?:I['’]m|I am|name(?:['’]s| is)|call me|they call me) {name}\b"
    return bool(
        spoken and (re.search(rf"\b{name}\b", teller, re.I) or re.search(says_so, told, re.I))
    )


_GO_THERE = re.compile(
    r"^(?P<how>meet|go|travel|head|return|walk|sail|ride|journey|get|reach|visit|make (?:my|your) way)\b(?P<rest>.+)$",
    re.I,
)
_BY_THEN = re.compile(
    r" (?:at|by|before|after|on|in the) (?:midnight|night|dusk|dawn|noon|sunset|sunrise|morning|evening|nightfall)\b.*$",
    re.I,
)
_AT_THE_HOUR = (
    (re.compile(r"\b(?:midnight|tonight|after dark|nightfall|at night)\b", re.I), ("night",)),
    (re.compile(r"\b(?:dusk|sunset|evening)\b", re.I), ("evening", "night")),
    (re.compile(r"\b(?:dawn|daybreak|sunrise|first light)\b", re.I), ("dawn", "morning")),
    (re.compile(r"\b(?:noon|midday)\b", re.I), ("morning", "afternoon")),
)


def _been_there(quest: Quest, place: str, hour: str, told: str) -> bool:
    """ "Meet at the old mill", at midnight: it's night, the hero's at the mill, and somebody is talking."""
    from dndllm26.game.places import same_place

    found = _GO_THERE.match(_BY_THEN.sub("", quest.title.strip(" .")))
    there = re.split(r"\b(?:at|to)\b", found["rest"])[-1].strip() if found else ""
    if not there or not place or not same_place(there, place):
        return False
    when = f"{quest.title} {quest.objective}"
    if any(asked.search(when) and hour not in hours for asked, hours in _AT_THE_HOUR):
        return False
    if found["how"].casefold() == "meet":
        return bool(re.search(r"[\"“]", told))
    # "Visit the abbey and learn who rings the bell" isn't done at the gate.
    return not re.search(
        r"\b(?:and|find|learn|discover|bring|ask|speak|talk|get|see what|investigate|retrieve|recover|who|what|why)\b",
        quest.objective, re.I,
    )  # fmt: skip


_TREASURE = re.compile(
    r"\b(?:treasure|hoard|buried|loot)\b.*\b(?:hunt|map|gold|chest|treasure)\b|"
    r"\b(?:find|dig up|seek|recover|hunt for|search for|unearth|locate)\b.*\b(?:treasure|hoard|gold|loot|chest)\b", re.I,
)  # fmt: skip
_COMES_UP = re.compile(
    r"\b(?:chest|coffer|strongbox|casket|vault|hoard|treasure|X mark\w*)\b", re.I
)


def _dug_up(title: str, told: str) -> bool:
    """A treasure hunt is over when the chest is open and the coins are counted."""
    return bool(_TREASURE.search(title) and _COMES_UP.search(told))


# Somebody saying no isn't the end of a quest: something has to be over.
_LOST_FOR_GOOD = re.compile(
    r"\b(?:dead|dies|died|kill\w*|destroy\w*|too late|never (?:again|be)|gone for good|lost forever|forever|"
    r"burn(?:s|ed|t)|ash(?:es)?|sinks?|sank|collaps\w*|shatter\w*|vanish\w*|sealed|no longer|execut\w*|"
    r"impossible|for ever|has left|have left|is over)\b", re.I,
)  # fmt: skip

QUEST_COOLDOWN_TURNS = 3


def _quest_cooldown_over(session: Session, campaign_id: int) -> bool:
    """At most one new quest every few turns, so the quest list cannot flood."""
    last = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "quest_started")
        .order_by(GameEvent.id.desc())
    ).first()
    if last is None:
        return True
    since = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .where(GameEvent.id > last.id)
    ).all()
    return len(since) >= QUEST_COOLDOWN_TURNS


QUEST_MIN_TURNS = 2


def _nothing_dared(session: Session, campaign_id: int, title: str) -> bool:
    """A task that the story made up on the way, and that ended without a single check won or a fight: shoveling snow
    beside a blacksmith is done, and nobody is a better druid for it. Jobs and the book's own chapters are never small."""
    started = next(
        (
            event
            for event in session.exec(
                select(GameEvent)
                .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "quest_started")
                .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
            ).all()
            if _same_quest(str(json.loads(event.payload_json or "{}").get("title", "")), title)
        ),
        None,
    )  # fmt: skip
    if started is None:
        return False
    since = session.exec(
        select(GameEvent.event_type, GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.id > started.id)
        .where(GameEvent.event_type.in_(("dice_rolled", "combat_resolved", "job_taken")))  # type: ignore[attr-defined]
    ).all()
    return not any(
        kind != "dice_rolled" or json.loads(payload or "{}").get("outcome") == "success"
        for kind, payload in since
    )


def _quest_old_enough(session: Session, campaign_id: int, title: str) -> bool:
    """A quest the GM opened must stay open for two of the hero's turns before it can be done."""
    started = [
        event
        for event in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "quest_started")
            .order_by(GameEvent.id.desc())
        ).all()
        if _same_quest(str(json.loads(event.payload_json or "{}").get("title", "")), title)
    ]
    if not started:
        return True  # quests from the campaign's opening have no start event
    since = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "player_action")
        .where(GameEvent.id > started[0].id)
    ).all()
    return len(since) >= QUEST_MIN_TURNS


def _same_riddle(
    session: Session, campaign_id: int, title: str, active: Sequence[Quest]
) -> list[Quest]:
    """Other open quests with the very same answer behind them."""
    from dndllm26.game.mysteries import mysteries

    known = mysteries(session, campaign_id)
    one = known.get(title)
    return [
        quest for quest in active
        if one is not None and quest.title != title
        and (other := known.get(quest.title)) and other.clues == one.clues
    ]  # fmt: skip


def _is_on_the_board(session: Session, campaign_id: int, title: str, told: str) -> bool:
    """A job that somebody here has on offer becomes a quest when it is taken, with its own name and
    pay: "Duel as second" is Garrick Stone's "A Second at Dawn"."""
    from dndllm26.game.jobs import meant, on_offer

    return any(
        _words(title) & _words(f"{job} {line}")
        for _who, job, line in meant(told, on_offer(session, campaign_id))
    )


def _without_solved(
    session: Session, campaign: Campaign, active: Sequence[Quest], dm_text: str
) -> list[Quest]:
    """Close what is still open although its riddle was solved under another name."""
    over = session.exec(
        select(Quest.title).where(Quest.campaign_id == campaign.id, Quest.status == "complete")
    ).all()
    for title in over:
        for quest in _same_riddle(session, campaign.id or 0, title, active):
            quest.milestone_reward = 0
            finish_quest(session, campaign, quest, dm_text)
            add_event(session, campaign.id or 0, "quest_completed", {"title": quest.title})
    return [quest for quest in active if quest.status == "active"]


def _track_quests(
    session: Session, campaign_id: int, world_update: WorldUpdate, dm_text: str = ""
) -> None:
    """The GM opens and completes quests from the story; the player never awards themselves."""
    from dndllm26.game.history import needs_successor

    campaign = session.get(Campaign, campaign_id)
    if campaign is None or needs_successor(session, campaign_id):  # nobody finishes a job by dying
        return
    active = session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all()
    for quest in active:
        if not re.search(r"[^\W\d_]", quest.title):  # once, one was called ","
            session.delete(quest)
    active = [quest for quest in active if re.search(r"[^\W\d_]", quest.title)]
    active = _without_solved(session, campaign, active, dm_text)
    rich_now = bool(dm_text) and _just_counted(session, campaign_id, within=1)
    by_force = by_rule = ""
    if not (world_update.quest_completed or world_update.quest_not_yet) and dm_text:
        rich = _just_counted(session, campaign_id, within=1)
        hour = current_time(session, campaign_id)[1]
        met = next(
            (one.title for one in active
             if _met(one.title, dm_text) or (rich and _dug_up(one.title, dm_text))
             or _been_there(one, world_update.location, hour, dm_text)), ""
        )  # fmt: skip
        from dndllm26.game.jobs import delivered, said_there

        met = met or said_there(
            session, campaign_id, world_update.said, world_update.location, dm_text
        )
        met = met or delivered(
            session, campaign_id, world_update.said, world_update.location, dm_text
        )
        from dndllm26.game.wanted import brought_back

        met = met or brought_back(session, campaign_id, world_update.said, dm_text)
        from dndllm26.game.what_waits import beaten

        met = met or (by_force := beaten(session, campaign_id))
        from dndllm26.game.see_it_through import ended

        met = met or (by_force := ended(session, campaign_id, world_update.said))
        by_rule = met
        world_update = replace(world_update, quest_completed=met) if met else world_update
    if world_update.quest_completed:
        done = next(
            (quest for quest in active if _same_quest(quest.title, world_update.quest_completed)),
            None,
        )
        if done is not None and is_story_quest(session, campaign_id, done.title):
            done = None
        found_it = done is not None and _dug_up(done.title, dm_text)
        if (
            done
            and not found_it
            and done.title != by_force
            and not _is_about(done, f"{world_update.said} {dm_text}")
        ):
            done = None
        # What was dug up is dug up, also when the hunt was only written down a move ago.
        from dndllm26.game.jobs import under_way

        if done is not None and not (by_rule or found_it) and not under_way(
            session, campaign_id, done.title, world_update.location
        ):  # fmt: skip
            done = None
        if done is not None and (
            found_it and rich_now or _quest_old_enough(session, campaign_id, done.title)
        ):
            if _nothing_dared(session, campaign_id, done.title):
                done.milestone_reward = 0
            finish_quest(session, campaign, done, dm_text)
            for twin in _same_riddle(session, campaign_id, done.title, active):
                twin.milestone_reward = 0  # one ghost, one reward
                finish_quest(session, campaign, twin, dm_text)
            add_event(session, campaign_id, "quest_completed", {"title": done.title})
            active = [quest for quest in active if quest.status == "active"]
    if world_update.quest_failed and (not dm_text or _LOST_FOR_GOOD.search(dm_text)):
        lost = next(
            (quest for quest in active if _same_quest(quest.title, world_update.quest_failed)),
            None,
        )
        if lost is not None and is_story_quest(session, campaign_id, lost.title):
            lost = None
        if lost is not None and dm_text and not _is_the_one(lost, active, f"{world_update.said} {dm_text}"):  # fmt: skip
            lost = None  # a letter that nobody will take says nothing of the baron's dinner
        if lost is not None and _quest_old_enough(session, campaign_id, lost.title):
            lost.status = "failed"
            session.add(lost)
            session.add(
                Turn(
                    campaign_id=campaign_id,
                    speaker="System",
                    content=f"Quest failed: {lost.title}.",
                )
            )
            add_event(session, campaign_id, "quest_failed", {"title": lost.title})
            active = [quest for quest in active if quest.id != lost.id]
    from dndllm26.game.progression import NO_END

    title = world_update.quest_started.strip()
    if NO_END.match(title):
        title = ""  # that's life, and has no end to reach
    from dndllm26.game.no_thanks import lets_it_lie, turns_down

    if turns_down(world_update.said):
        title = ""  # they have just said that they want no part of it
        if left := lets_it_lie(session, campaign_id, active):
            active = [quest for quest in active if quest.title != left]
    if title and (twin := next((one for one in active if _same_subject(one.title, title)), None)):
        if world_update.quest_objective:  # "Banish the ghost", after "Investigate the ghost"
            twin.objective = world_update.quest_objective[:500]
            session.add(twin)
        title = ""
    from dndllm26.game.jobs import is_called, on_offer, open_jobs
    from dndllm26.game.places import at_the_spot

    working = open_jobs(session, campaign_id)
    jobs = {str(job["title"]) for job in working}
    if title and any(
        _same_subject(title, one[1]) or is_called(one[0], f"{world_update.said} {world_update.quest_objective}")
        or is_called(one[0], dm_text) and _much_alike(f"{title} {world_update.quest_objective}", one[2])
        for one in on_offer(session, campaign_id)
    ):  # fmt: skip
        title = (
            ""  # heard of, and not taken: it's on the board, with its pay, until somebody says yes
        )
    if any(at_the_spot(job["spot"], world_update.location) for job in working):
        title = (
            ""  # "Confront Ral", heard from the kitchen boy in the guild kitchen: that's the job
        )
    behind = {
        str(job["title"]): f"{job.get('pitch', '')} {job.get('twist', '')}" for job in working
    }
    if title and any(
        _a_step_of(
            one, title, world_update.quest_objective,
            job=one.title in jobs, about=behind.get(one.title, ""),
        )
        for one in active
    ):  # fmt: skip
        title = ""
    if title and any(
        _same_subject(one.title, title)
        for one in session.exec(
            select(Quest)
            .where(Quest.campaign_id == campaign_id, Quest.status == "complete")
            .order_by(col(Quest.updated_at).desc())
            .limit(3)
        ).all()
    ):
        title = ""  # the red salt is white again: nobody starts that over
    from dndllm26.game.aside import is_mine, put_away

    if title and is_mine(session, campaign_id, title, world_update.quest_objective):
        title = ""  # "Investigate the Amber Fleet", says the storyteller to the one who owns it
    session.flush()
    if gone := put_away(session, campaign_id):
        active = [quest for quest in active if quest.title not in gone]
    if (
        title
        and _quest_cooldown_over(session, campaign_id)
        and len(active) < MAX_ACTIVE_QUESTS
        and not any(_same_quest(quest.title, title) for quest in active)
        and not _is_on_the_board(session, campaign_id, title, f"{world_update.said} {dm_text}")
    ):
        session.add(
            Quest(
                campaign_id=campaign_id,
                title=title[:160],
                objective=(world_update.quest_objective or title)[:500],
                status="active",
                milestone_reward=0 if _ONLY_A_TALK.match(title) else 1,
            )
        )
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=f"New quest: {title}."))
        add_event(session, campaign_id, "quest_started", {"title": title})


def _parts_of(session: Session, document_id: int) -> list[tuple[str, int]]:
    """Every part of an adventure in order: its title and how deep it sits in the book."""
    if story := story_of(document_id):
        return [(part.title, 0) for part in story.parts]
    return [
        (section.title, section.depth)
        for section in session.exec(
            select(AdventureSection)
            .where(AdventureSection.document_id == document_id)
            .order_by(AdventureSection.position)
        ).all()
    ]


def _chapter_milestones(
    session: Session, campaign_id: int, parts: list[tuple[str, int]], left: int, reached: int
) -> None:
    """Leaving a top-level chapter for a later one completes it: one milestone per chapter, once."""
    campaign = session.get(Campaign, campaign_id)
    finished = [title for title, depth in parts[: min(left + 1, reached)] if depth == 0]
    if campaign is None or not finished:
        return
    chapter = finished[-1]
    already = {
        json.loads(event.payload_json).get("part")
        for event in session.exec(
            select(GameEvent)
            .where(GameEvent.campaign_id == campaign_id)
            .where(GameEvent.event_type == "adventure_chapter_complete")
        ).all()
    }
    if chapter in already:
        return
    add_event(session, campaign_id, "adventure_chapter_complete", {"part": chapter})
    award_milestone(session, campaign, f"Chapter complete: {chapter}.")


def reach_part(session: Session, link: CampaignAdventure, position: int) -> None:
    """Move the 'you are here' marker, with whatever the parts left behind have earned."""
    from dndllm26.game.adventure_store import story_part_reached

    parts = _parts_of(session, link.document_id)
    if position > link.current_position:
        _chapter_milestones(session, link.campaign_id, parts, link.current_position, position)
    link.current_position, link.turns_off_plot, link.updated_at = position, 0, now_utc()
    session.add(link)
    add_event(session, link.campaign_id, "adventure_part_reached", {"part": parts[position][0]})
    if story := story_of(link.document_id):
        story_part_reached(session, link.campaign_id, story, position)


def _track_adventure(session: Session, campaign_id: int, world_update: WorldUpdate) -> None:
    """Move the 'you are here' marker and count turns spent away from the main plot."""
    from dndllm26.game.adventure_store import next_position

    link = session.get(CampaignAdventure, campaign_id)
    if link is None:
        return
    titles = [title.casefold() for title, _depth in _parts_of(session, link.document_id)]
    wanted = world_update.adventure_part.casefold().strip()
    position = titles.index(wanted) if wanted in titles else None
    if position is not None and (story := story_of(link.document_id)):
        position = next_position(story, link.current_position, position)
    if position is not None and position != link.current_position:
        reach_part(session, link, position)
        return
    if world_update.on_plot:
        link.turns_off_plot = 0
    elif link.turns_off_plot >= 0:  # below zero: the hero hasn't met this adventure yet
        link.turns_off_plot += 1
    link.updated_at = now_utc()
    session.add(link)


def persist_narrative(
    session: Session,
    *,
    request_id: int,
    dm_text: str,
    world_update: WorldUpdate,
) -> WorldUpdate:
    request = session.get(ActionRequest, request_id)
    if not request:
        raise NotFoundError("Action request not found.")
    if request.status == "complete":
        state = get_or_create_world_state(session, request.campaign_id)
        return WorldUpdate(
            location=state.current_location,
            objective=state.active_objective,
            summary=state.scene_summary,
            choices=tuple(choices_from_state(state)),
            facts=tuple(json.loads(state.facts_json)),
            npcs=tuple(json.loads(state.npcs_json)),
        )
    if request.status != "processing":
        raise ConflictError("Operation is no longer in a state that can be completed.")

    dm_turn = Turn(
        campaign_id=request.campaign_id,
        action_request_id=request.id,
        speaker="DM",
        content=dm_text,
    )
    session.add(dm_turn)
    session.flush()
    state = get_or_create_world_state(session, request.campaign_id)
    from dndllm26.game.places import not_a_person

    world_update = replace(
        world_update, location=not_a_person(session, request.campaign_id, world_update.location)
    )
    from dndllm26.game.delves.run import crown, place_name

    if below := place_name(session, request.campaign_id):
        world_update = replace(world_update, location=below)
        crown(
            session, request.campaign_id
        )  # should a fight for the heart have ended some other way
    from dndllm26.game.ships.voyage import in_port, place_at_sea

    world_update = replace(world_update, location=in_port(
        session, request.campaign_id, state.current_location, world_update.location, f"{world_update.said} {dm_text}"
    ))  # fmt: skip

    if deck := place_at_sea(
        session, request.campaign_id
    ):  # the game sails her: nobody walks ashore
        world_update = replace(world_update, location=deck)
    from dndllm26.game.journeys.travel import place_out_there

    if out := place_out_there(session, request.campaign_id):
        world_update = replace(world_update, location=out)
    state.current_location = world_update.location
    state.active_objective = world_update.objective
    state.scene_summary = world_update.summary
    state.choices_json = json.dumps(list(world_update.choices), ensure_ascii=False)
    from dndllm26.game.gm_memory import keep_pinned

    from dndllm26.game.gm_memory import ruled_since_last_scene

    ruled = ruled_since_last_scene(session, request.campaign_id)
    told = [fact for fact in world_update.facts if fact not in ruled]
    state.facts_json = json.dumps(
        keep_pinned(session, request.campaign_id, [*told, *ruled]), ensure_ascii=False
    )
    state.npcs_json = json.dumps(list(world_update.npcs), ensure_ascii=False)
    state.updated_at = now_utc()
    session.add(state)
    outcome = session.exec(
        select(DiceRoll.outcome).where(DiceRoll.pending_roll_id == request.pending_roll_id)
    ).first() if request.pending_roll_id else None  # fmt: skip
    if "fail" in str(outcome or ""):
        lost = tuple(not_taken(world_update.items_lost, dm_text))
        world_update = replace(world_update, items_lost=lost)
    from dndllm26.game.finds import settle

    world_update = replace(
        world_update,
        items_gained=tuple(settle(
            session, request.campaign_id, world_update.said, world_update.items_gained,
            failed="fail" in str(outcome or ""), told=dm_text,
        )),
    )  # fmt: skip
    from dndllm26.game.wanted import turns_up

    world_update = replace(
        world_update,
        items_gained=tuple(turns_up(
            session, request.campaign_id, world_update.said, world_update.location, dm_text, world_update.items_gained,
            won="success" in str(outcome or ""), failed="fail" in str(outcome or ""),
        )),
    )  # fmt: skip
    from dndllm26.game.venoms import settle_harvest

    rolled = session.exec(
        select(DiceRoll).where(DiceRoll.pending_roll_id == request.pending_roll_id)
    ).first() if request.pending_roll_id else None  # fmt: skip
    milked, drops = settle_harvest(
        session, request.campaign_id, world_update.items_gained, str(outcome or ""),
        (rolled.total - (rolled.dc or 0)) if rolled else 0,
    )  # fmt: skip
    world_update = replace(world_update, items_gained=tuple(milked))
    if drops:
        session.add(Turn(campaign_id=request.campaign_id, speaker="System", content=drops))
    _apply_inventory(session, request.campaign_id, world_update, dm_text)
    from dndllm26.game.offers import note_offers

    people = [line.partition(",")[0].partition(":")[0].strip() for line in world_update.npcs]
    note_offers(session, request.campaign_id, dm_text, request.action_text, people)
    from dndllm26.game.bastions.house import came_home

    came_home(session, request.campaign_id)
    _track_adventure(session, request.campaign_id, world_update)
    from dndllm26.game.mysteries import note_clues

    check = session.get(PendingRoll, request.pending_roll_id or 0)
    note_clues(
        session, request.campaign_id, dm_text, action=world_update.said,
        won=(check.skill or "") if check and "success" in str(outcome or "") else "",
    )  # fmt: skip
    _track_quests(session, request.campaign_id, world_update, dm_text)
    _drop_stale_ideas(session, request.campaign_id, state)
    from dndllm26.game.adventure_store import at_the_doorstep

    at_the_doorstep(session, request.campaign_id)
    from dndllm26.game.on_paper import worth_reading

    worth_reading(session, request.campaign_id)
    from dndllm26.game.see_it_through import offer

    offer(session, request.campaign_id)
    from dndllm26.game.post import arrive

    arrive(session, request.campaign_id)
    if world_update.quest_not_yet:
        add_event(
            session, request.campaign_id, "job_not_done", {"title": world_update.quest_not_yet}
        )
    from dndllm26.game.jobs import collect

    collect(session, request.campaign_id, dm_text, world_update.said or request.action_text or "")
    record_attitudes(session, request.campaign_id, world_update.npc_attitudes)
    asked_for = session.get(PendingRoll, request.pending_roll_id or 0)
    good_turn(session, request.campaign_id, asked_for.action_text if asked_for else
              request.action_text, dm_text, failed="fail" in str(outcome or ""))  # fmt: skip
    if "success" in str(outcome or ""):
        from dndllm26.game.holdings import good_day

        good_day(session, request.campaign_id, world_update.location)
    from dndllm26.game.factions import record_factions

    record_factions(session, request.campaign_id, world_update.faction_standing)
    from dndllm26.game.combat import active_encounter

    if active_encounter(session, request.campaign_id) is None:  # fights spend their own slots
        from dndllm26.game.story_magic import cast_with

        asked = [request.id]
        if request.pending_roll_id and (
            rolled := session.get(PendingRoll, request.pending_roll_id)
        ):
            asked.append(rolled.action_request_id)
        paid = cast_with(session, request.campaign_id, [one for one in asked if one])["spells"]
        spend_spells(
            session, request.campaign_id, world_update.spells_cast, paid,
            said=world_update.said, told=dm_text,
        )  # fmt: skip
    asked_for = (
        session.get(PendingRoll, request.pending_roll_id) if request.pending_roll_id else None
    )
    saving = asked_for is not None and is_saving_throw(asked_for.ability, asked_for.skill)
    apply_harm(
        session, request.campaign_id, world_update,
        saved=None if not saving else str(outcome or "").endswith("success"),
    )  # fmt: skip
    apply_recruits(session, request.campaign_id, world_update)
    was = current_time(session, request.campaign_id)
    when = time_in_words(world_update.said) or world_update.time_of_day
    if set_since(session, request.campaign_id, request.created_at):
        when = world_update.time_of_day  # they have slept since: the scene knows the hour better
    if when:
        advance_clock(session, request.campaign_id, when)
    if current_time(session, request.campaign_id) == was:
        from dndllm26.game.road import walked_since

        walked = walked_since(session, request.campaign_id, request.created_at)
        day_wears_on(session, request.campaign_id, walked=walked)
    from dndllm26.game.fortunes import climb

    climb(session, request.campaign_id)
    if reason := earned_inspiration(world_update.inspiration_awarded, outcome):
        award_inspiration(session, request.campaign_id, reason)

    request.dm_turn_id = dm_turn.id
    request.status = "complete"
    request.error_code = None
    request.error_message = None
    request.retryable = False
    request.updated_at = now_utc()
    request.completed_at = now_utc()
    session.add(request)

    if request.operation == "roll_resolution" and request.pending_roll_id:
        pending = session.get(PendingRoll, request.pending_roll_id)
        if pending and pending.action_request_id:
            original = session.get(ActionRequest, pending.action_request_id)
            if original:
                original.status = "complete"
                original.dm_turn_id = dm_turn.id
                original.completed_at = now_utc()
                original.updated_at = now_utc()
                session.add(original)

    add_event(
        session,
        request.campaign_id,
        "dm_response",
        {"content_length": len(dm_text)},
        action_request_id=request.id,
    )
    add_event(
        session,
        request.campaign_id,
        "choices_updated",
        {
            "choices": list(world_update.choices),
            "location": world_update.location,
            "objective": world_update.objective,
            "summary": world_update.summary,
        },
        action_request_id=request.id,
    )
    touch_campaign(session, request.campaign_id)
    return world_update


def _lifted(dice: RollResult, extra: int) -> RollResult:
    """A roll with a bonus die on top (Bless, Bardic Inspiration)."""
    return RollResult(dice.formula, dice.rolls, dice.modifier + extra, dice.total + extra)


def _spend_portent(session: Session, campaign_id: int, value: int) -> bool:
    """Take one of the hero's Portent dice, on their sheet and in the fight."""
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    if hero is None:
        return False
    fighter = session.exec(
        select(Combatant)
        .join(Encounter, Encounter.id == Combatant.encounter_id)
        .where(Combatant.character_id == hero.id, Encounter.status == "active")
    ).first()
    spent = False
    for holder in (hero, fighter):
        if holder is None:
            continue
        sheet = json.loads(holder.resources_json or "{}")
        if use_portent(sheet, value):
            holder.resources_json = json.dumps(sheet)
            session.add(holder)
            spent = True
    if not spent:
        raise ValidationError("That vision has already come to pass.")
    return True


def prepare_roll_resolution(
    session: Session,
    *,
    campaign_id: int,
    pending_roll_id: int,
    idempotency_key: str,
    prompt_history_limit: int = 24,
    stale_seconds: int = 900,
    random_source: RandomSource | None = None,
    use_inspiration: bool = False,
    manual_rolls: Sequence[int] | None = None,
    portent: int | None = None,
) -> RollPreparation:
    playable_campaign(session, campaign_id)
    pending = session.get(PendingRoll, pending_roll_id)
    if not pending or pending.campaign_id != campaign_id:
        raise NotFoundError("Pending roll not found.")
    if manual_rolls is not None:
        roll_context = json.loads(pending.context_json or "{}")
        two = (
            use_inspiration
            or bool(roll_context.get("helped_by"))
            or bool(roll_context.get("hindered_by"))
        )
        random_source = _given_dice(pending.formula, manual_rolls, two)

    existing = _request_by_key(session, campaign_id, idempotency_key, "roll_resolution")
    if existing:
        if existing.pending_roll_id != pending_roll_id:
            raise ConflictError("This idempotency key was already used for a different roll.")
        if existing.id is None:
            raise RuntimeError("Roll request is missing its id")
        roll = session.get(DiceRoll, existing.dice_roll_id) if existing.dice_roll_id else None
        if not roll:
            roll = session.exec(
                select(DiceRoll).where(DiceRoll.pending_roll_id == pending_roll_id)
            ).first()
        if existing.status == "complete" and roll:
            context = build_campaign_context(
                session,
                campaign_id,
                turn_limit=prompt_history_limit,
            )
            return RollPreparation(
                request_id=existing.id,
                campaign_id=campaign_id,
                idempotency_key=idempotency_key,
                pending_roll=pending_roll_snapshot(pending),
                dice_roll=dice_roll_snapshot(roll),
                context=context,
                replay_status="complete",
            )
        if existing.status == "processing":
            if _request_age_seconds(existing) < stale_seconds:
                raise OperationInProgressError("This dice roll is already being resolved.")
            # Resume stale processing with the stored dice result; never reroll.
        elif existing.status not in {"failed", "interrupted"} or not existing.retryable:
            raise ConflictError("This dice resolution cannot be retried with the same key.")
        if not roll:
            raise ConflictError("The stored dice result is unavailable; no reroll was performed.")
        existing.status = "processing"
        existing.error_code = None
        existing.error_message = None
        existing.retryable = False
        existing.updated_at = now_utc()
        session.add(existing)
        session.commit()
        context = build_campaign_context(
            session,
            campaign_id,
            turn_limit=prompt_history_limit,
        )
        return RollPreparation(
            request_id=existing.id,
            campaign_id=campaign_id,
            idempotency_key=idempotency_key,
            pending_roll=pending_roll_snapshot(pending),
            dice_roll=dice_roll_snapshot(roll),
            context=context,
        )

    prior_resolution = session.exec(
        select(ActionRequest)
        .where(ActionRequest.campaign_id == campaign_id)
        .where(ActionRequest.operation == "roll_resolution")
        .where(ActionRequest.pending_roll_id == pending_roll_id)
        .order_by(ActionRequest.created_at.desc())
    ).first()
    if prior_resolution:
        if prior_resolution.status == "processing":
            raise OperationInProgressError("This dice roll is already being resolved.")
        prior_roll = (
            session.get(DiceRoll, prior_resolution.dice_roll_id)
            if prior_resolution.dice_roll_id
            else session.exec(
                select(DiceRoll).where(DiceRoll.pending_roll_id == pending_roll_id)
            ).first()
        )
        if prior_resolution.status == "complete" and prior_roll and prior_resolution.id is not None:
            context = build_campaign_context(
                session,
                campaign_id,
                turn_limit=prompt_history_limit,
            )
            return RollPreparation(
                request_id=prior_resolution.id,
                campaign_id=campaign_id,
                idempotency_key=idempotency_key,
                pending_roll=pending_roll_snapshot(pending),
                dice_roll=dice_roll_snapshot(prior_roll),
                context=context,
                replay_status="complete",
            )

    request = ActionRequest(
        campaign_id=campaign_id,
        idempotency_key=idempotency_key,
        operation="roll_resolution",
        status="processing",
        action_text=pending.action_text,
        request_payload_json=json.dumps(
            {"pending_roll_id": pending_roll_id, "use_inspiration": use_inspiration},
            sort_keys=True,
            separators=(",", ":"),
        ),
        pending_roll_id=pending.id,
    )
    try:
        session.add(request)
        session.flush()
        if request.id is None:
            raise RuntimeError("Roll request id was not generated")

        roll = session.exec(
            select(DiceRoll).where(DiceRoll.pending_roll_id == pending_roll_id)
        ).first()
        if roll is None:
            if pending.status != "pending":
                raise ConflictError("This roll has already been claimed or resolved.")
            result = session.exec(
                update(PendingRoll)
                .where(PendingRoll.id == pending_roll_id)
                .where(PendingRoll.status == "pending")
                .values(status="resolving")
            )
            if result.rowcount != 1:
                raise ConflictError("This roll has already been claimed by another request.")
            dice = roll_formula(pending.formula, random_source=random_source)
            roll_context = json.loads(pending.context_json or "{}")
            d20 = dice.formula.startswith("1d20")
            foreseen = d20 and portent and _spend_portent(session, campaign_id, portent)
            if foreseen:  # the die was cast this morning: nothing tilts it now
                dice = RollResult(
                    dice.formula,
                    [int(portent or 0)],
                    dice.modifier,
                    int(portent or 0) + dice.modifier,
                )
                roll_context.pop("helped_by", None)
                roll_context.pop("hindered_by", None)
                use_inspiration = False
            helped = d20 and bool(roll_context.get("helped_by"))
            inspiration_spent = (
                not helped and d20 and use_inspiration and spend_inspiration(session, campaign_id)
            )
            # A trick or a word in a fight is an ability check like any other.
            in_fight = pending.purpose == "combat_action" and not roll_context.get("stunt")
            advantage = helped or bool(inspiration_spent)
            disadvantage = d20 and bool(roll_context.get("hindered_by"))
            notes = ["foreseen: Portent"] if foreseen else []
            if inspiration_spent:
                notes.append(f"{inspiration_spent} spent: rolled with advantage")
            if helped:
                helper = roll_context["helped_by"]
                notes.append(
                    f"{helper}: advantage"
                    if helper in SAVE_TRAITS
                    or pending.purpose == "combat_action"
                    or helper.endswith((" is friendly", " is loyal"))
                    else f"{helper} helped: advantage"
                )
            if disadvantage:
                notes.append(f"{roll_context['hindered_by']}: disadvantage")
            if advantage and disadvantage:
                notes.append("they cancel out")
            roll_note = f" ({'; '.join(notes)})" if notes else ""
            if advantage != disadvantage:
                second = roll_formula(pending.formula, random_source=random_source)
                both = [dice.rolls[0], second.rolls[0]]
                kept = max(both) if advantage else min(both)
                modifier_text = f"{dice.modifier:+d}" if dice.modifier else ""
                dice = RollResult(
                    formula=f"2d20{'kh1' if advantage else 'kl1'}{modifier_text}",
                    rolls=both,
                    modifier=dice.modifier,
                    total=kept + dice.modifier,
                )
                natural = kept
            else:
                natural = dice.rolls[0] if dice.rolls else 0
            hero = session.exec(
                select(Character).where(
                    Character.campaign_id == campaign_id, Character.role == "protagonist"
                )
            ).first()
            rerolled, lucky_note = lucky(
                hero.ancestry if hero else "", dice.formula, list(dice.rolls), random_source
            )
            if lucky_note:
                was = natural
                natural = kept_d20(dice.formula, rerolled)
                dice = RollResult(
                    formula=dice.formula,
                    rolls=rerolled,
                    modifier=dice.modifier,
                    total=dice.total - was + natural,
                )
                roll_note += f" ({lucky_note})"
            if (
                not in_fight
                and dice.rolls
                and natural < 10
                and reliable_talent(
                    session.exec(
                        select(Character).where(
                            Character.campaign_id == campaign_id,
                            Character.role == "protagonist",
                        )
                    ).first(),
                    pending.skill,
                )
            ):
                roll_note += f" (Reliable Talent: the {natural} counts as 10)"
                dice = RollResult(
                    formula=dice.formula,
                    rolls=dice.rolls,
                    modifier=dice.modifier,
                    total=dice.total - natural + 10,
                )
                natural = 10
            if (
                not in_fight
                and hero is not None
                and natural
                < (least := least_on(session, campaign_id, hero, pending.skill or pending.ability))
            ):
                roll_note += f" (Glibness: the {natural} counts as {least})"
                dice = _lifted(dice, least - natural)
                natural = least
            for what, extra_die in (roll_context.get("bonus_dice") or {}).items():
                extra = roll_formula(str(extra_die)).total
                dice = _lifted(dice, extra)
                roll_note += f" ({what}: +{extra})"
            # A natural 20 or 1 decides attack rolls only, never a check or a save (2024 rules).
            attack = in_fight and ((pending.skill or "").casefold() not in FIGHT_CHECKS)
            spark_die = roll_context.get("inspiration_die")
            if (
                spark_die
                and not (attack and natural == 1)
                and outcome_for(dice.total, pending.dc) == "failure"
            ):
                spark = roll_formula(str(spark_die)).total
                dice = _lifted(dice, spark)
                roll_note += f" (Bardic Inspiration: +{spark})"
                pending.context_json = json.dumps({**roll_context, "inspiration_used": True})
            if not in_fight and hero is not None:
                lift = psi_knack(hero, pending.skill, dice.total, pending.dc)
                if lift:
                    session.add(hero)
                    dice = _lifted(dice, lift)
                    roll_note += f" (Psi-Bolstered Knack: +{lift})"
                lift, label = lifts(hero, dice.total, pending.dc)
                if not lift:
                    lift, label = class_lifts(hero, dice.total, pending.dc, natural)
                if not lift and pending.dc is not None:
                    from dndllm26.game.feat_acts import fate_in_the_story

                    lift = fate_in_the_story(hero, pending.dc - dice.total)
                    label = "Boon of Fate"
                if not lift:
                    from dndllm26.game.bastions.house import theater_lift

                    lift, label = theater_lift(hero, dice.total, pending.dc)
                if lift:
                    session.add(hero)
                    dice = _lifted(dice, lift)
                    roll_note += f" ({label}: +{lift})"
            if hero is not None and (
                floor := mighty(hero, pending.ability, pending.skill, dice.total)
            ):
                dice = _lifted(dice, floor)
                roll_note += f" (Indomitable Might: {dice.total})"
            outcome = outcome_for(dice.total, pending.dc)
            if attack and dice.formula.startswith(("1d20", "2d20kh1", "2d20kl1")) and dice.rolls:
                if natural == 20:
                    outcome = "success"
                elif natural == 1:
                    outcome = "failure"
            automatic = (
                in_fight
                and pending.dc is not None
                and pending.dc <= 1
                and dice.formula.startswith("1d20")
            )
            if automatic:
                outcome = "success"  # nothing to beat: a natural 1 can't spoil a Dodge or a Rage
            if (pending.skill or "").casefold() == "stealth" and pending.purpose != "combat_action":
                outcome, group_note = _group_check(
                    session, campaign_id, pending, outcome, random_source
                )
                roll_note += group_note
            roll = DiceRoll(
                campaign_id=campaign_id,
                pending_roll_id=pending_roll_id,
                formula=dice.formula,
                rolls_json=json.dumps(dice.rolls),
                modifier=dice.modifier,
                total=dice.total,
                dc=pending.dc,
                outcome=outcome,
                reason=pending.reason,
            )
            session.add(roll)
            session.flush()
            if outcome == "failure":
                from dndllm26.game.checks import record_failed_check

                record_failed_check(
                    session, campaign_id, pending.action_text, pending.skill or pending.ability
                )
            pending.status = "resolved"
            pending.resolved_at = now_utc()
            session.add(pending)
            modifier = f" {dice.modifier:+d}" if dice.modifier else ""
            roll_turn = Turn(
                campaign_id=campaign_id,
                action_request_id=request.id,
                speaker="Roll",
                content=(
                    f"{pending.ability}{f' ({pending.skill})' if pending.skill else ''}: "
                    f"{dice.formula} -> {dice.rolls}{modifier} = {dice.total}"
                    + (
                        ""  # damage or healing dice: nothing to beat
                        if pending.dc is not None and pending.dc <= 1 and "d20" not in dice.formula
                        else f" vs DC {pending.dc}: {outcome}"
                    )
                    + f"{roll_note}"
                ),
            )
            if not automatic:  # a die that can't fail isn't worth a line in the story
                session.add(roll_turn)
            add_event(
                session,
                campaign_id,
                "dice_rolled",
                {
                    "pending_roll_id": pending.id,
                    "formula": dice.formula,
                    "rolls": dice.rolls,
                    "modifier": dice.modifier,
                    "total": dice.total,
                    "dc": pending.dc,
                    "outcome": outcome,
                },
                action_request_id=request.id,
            )
        request.dice_roll_id = roll.id
        request.updated_at = now_utc()
        session.add(request)
        touch_campaign(session, campaign_id)
        if not in_fight:
            from dndllm26.game.delves.run import after_check

            after_check(
                session, campaign_id, pending.action_text, pending.skill or "",
                won="success" in roll.outcome,
            )  # fmt: skip
        session.commit()
        session.refresh(pending)
        session.refresh(roll)
    except IntegrityError as exc:
        session.rollback()
        raise OperationInProgressError(
            "Another campaign operation is already in progress."
        ) from exc
    except Exception:
        session.rollback()
        raise

    context = build_campaign_context(
        session,
        campaign_id,
        turn_limit=prompt_history_limit,
    )
    return RollPreparation(
        request_id=request.id,
        campaign_id=campaign_id,
        idempotency_key=idempotency_key,
        pending_roll=pending_roll_snapshot(pending),
        dice_roll=dice_roll_snapshot(roll),
        context=context,
    )
