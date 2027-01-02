from __future__ import annotations

import base64
import binascii
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
import json
from dataclasses import replace
import re
from typing import Any, Sequence

from sqlalchemy import and_, or_
from sqlmodel import Session, col, select

from dndllm26.llm.script import before_the_slip, slip, without_slips
from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import (
    NpcMemory,
    AdventureBook,
    CampaignAdventure,
    ActionRequest,
    Campaign,
    CampaignOpening,
    CampaignLore,
    Character,
    DiceRoll,
    GameEvent,
    Hero,
    LoreDocument,
    PendingRoll,
    Quest,
    Turn,
    WorldState,
    now_utc,
)
from dndllm26.game import bonds, chase, nemesis, spirits
from dndllm26.game.crime import trade
from dndllm26.game.hunts import run as hunts
from dndllm26.game.journeys import travel as journeys
from dndllm26.game.realm import rule as realm
from dndllm26.game.worlds import visit as worlds
from dndllm26.game.ships import voyage
from dndllm26.game.folk import folk_card
from dndllm26.game.fresh_names import names_in
from dndllm26.game.class_features import class_card
from dndllm26.game.path_choices import path_card
from dndllm26.game.story_magic import cast_with, described, magic_lines, magic_menu
from dndllm26.game.spellcasting import feature_list, feature_summary, spell_summary
from dndllm26.game.road import trouble_pending, whom_they_meet
from dndllm26.game.wayside import wayside_line
from dndllm26.game.tally import campaign_tally
from dndllm26.game.deeds import campaign_deeds, renown
from dndllm26.game.aside import aside
from dndllm26.game.camp import camp_companion, camp_scene
from dndllm26.game.spoken import spoken_of
from dndllm26.game.factions import faction_journal, faction_lines
from dndllm26.game.foes_at_large import fallen_foes, foes_at_large, lying_here
from dndllm26.game.dice_log import dice_log
from dndllm26.game.skills import skill_sheet
from dndllm26.game.bestiary import foes_faced
from dndllm26.game.clock import clock_label, current_time, fresh_day
from dndllm26.game.languages import card as languages_card, known
from dndllm26.game.open_air import sky_now
from dndllm26.game import inner, one_life
from dndllm26.game import news, post
from dndllm26.game.on_paper import of_an_open_story
from dndllm26.game.papers import for_the_gm, papers
from dndllm26.game.searched import gone_through
from dndllm26.game.table_rules import avoided_topics, hero_goal, player_notes, wanted_more
from dndllm26.game import townmap
from dndllm26.game.places import gm_travel, travel_map
from dndllm26.game.npc_memory import npc_feelings, npc_journal
from dndllm26.game.checks import recent_failed_checks
from dndllm26.game.adventure_store import adventure_detail, adventure_snapshot, begin_story
from dndllm26.game.start_level import start_at
from dndllm26.game.stories import BY_NUMBER
from dndllm26.game.inventory import with_starting_coins
from dndllm26.game.text import clean_choice_list
from dndllm26.game.catalog import ABILITIES, build_hero_sheet
from dndllm26.game.combat import encounter_detail
from dndllm26.game.feats import feat_card, waiting_choices
from dndllm26.game.spell_lists import spell_card
from dndllm26.game.hoard import fitting_treasure
from dndllm26.game.magic_card import magic_card, magic_line
from dndllm26.game.scores import score
from dndllm26.game.skills import expertise_skills
from dndllm26.game.types import (
    Mystery,
    CampaignContext,
    CharacterSnapshot,
    PendingRollSnapshot,
    TurnSnapshot,
    WorldSnapshot,
    Word,
)
from dndllm26.rag.store import LoreReference

DEFAULT_CHOICES = (
    "Look for work or rumors.",
    "Find a safe place to rest.",
    "Study the local trouble.",
)


def add_event(
    session: Session,
    campaign_id: int,
    event_type: str,
    payload: dict[str, Any],
    *,
    action_request_id: int | None = None,
) -> GameEvent:
    event = GameEvent(
        campaign_id=campaign_id,
        action_request_id=action_request_id,
        event_type=event_type,
        payload_json=json.dumps(payload, ensure_ascii=False, default=str),
    )
    session.add(event)
    return event


def touch_campaign(session: Session, campaign_id: int) -> None:
    campaign = session.get(Campaign, campaign_id)
    if campaign:
        campaign.updated_at = now_utc()
        session.add(campaign)


def choices_from_state(state: WorldState) -> list[str]:
    try:
        parsed = json.loads(state.choices_json)
    except (json.JSONDecodeError, TypeError):
        return []
    return clean_choice_list(parsed)


def pending_roll_snapshot(pending: PendingRoll) -> PendingRollSnapshot:
    if pending.id is None:
        raise ValueError("Pending roll has not been persisted")
    return PendingRollSnapshot(
        id=pending.id,
        campaign_id=pending.campaign_id,
        action_request_id=pending.action_request_id,
        action_text=pending.action_text,
        formula=pending.formula,
        ability=pending.ability,
        skill=pending.skill,
        dc=pending.dc,
        reason=pending.reason,
        narration=pending.narration,
        status=pending.status,
        helped_by=str(json.loads(pending.context_json or "{}").get("helped_by", "")),
        hindered_by=str(json.loads(pending.context_json or "{}").get("hindered_by", "")),
        boosts=tuple(
            f"{what}: +{die}"
            for what, die in (
                json.loads(pending.context_json or "{}").get("bonus_dice") or {}
            ).items()
        ),
    )


def get_pending_roll(session: Session, campaign_id: int) -> PendingRoll | None:
    return session.exec(
        select(PendingRoll)
        .where(PendingRoll.campaign_id == campaign_id)
        .where(PendingRoll.status.in_(["pending", "resolving"]))
        .order_by(PendingRoll.created_at.desc(), PendingRoll.id.desc())
    ).first()


def get_recoverable_operation(session: Session, campaign_id: int) -> dict[str, object] | None:
    request = session.exec(
        select(ActionRequest)
        .where(ActionRequest.campaign_id == campaign_id)
        .where(ActionRequest.status.in_(["failed", "interrupted"]))
        .where(ActionRequest.retryable.is_(True))
        .order_by(ActionRequest.updated_at.desc(), ActionRequest.id.desc())
    ).first()
    if not request:
        return None
    pending = session.get(PendingRoll, request.pending_roll_id) if request.pending_roll_id else None
    roll = session.get(DiceRoll, request.dice_roll_id) if request.dice_roll_id else None
    rolls: list[int] = []
    if roll:
        try:
            parsed = json.loads(roll.rolls_json)
            rolls = [int(value) for value in parsed if isinstance(value, int)]
        except (json.JSONDecodeError, TypeError):
            rolls = []
    return {
        "kind": request.operation,
        "idempotency_key": request.idempotency_key,
        "action_text": request.action_text,
        "error": request.error_message
        or "The operation was interrupted and can be retried safely.",
        "pending_roll": pending_roll_snapshot(pending) if pending else None,
        "dice_roll": (
            {
                "id": roll.id,
                "pending_roll_id": roll.pending_roll_id,
                "formula": roll.formula,
                "rolls": rolls,
                "modifier": roll.modifier,
                "total": roll.total,
                "dc": roll.dc,
                "outcome": roll.outcome,
                "reason": roll.reason,
            }
            if roll
            else None
        ),
    }


def get_or_create_world_state(session: Session, campaign_id: int) -> WorldState:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state:
        return state
    state = WorldState(campaign_id=campaign_id, choices_json=json.dumps(DEFAULT_CHOICES))
    session.add(state)
    session.flush()
    return state


def get_lore_references(session: Session, campaign_id: int) -> tuple[LoreReference, ...]:
    rows = session.exec(
        select(LoreDocument)
        .join(CampaignLore, CampaignLore.lore_document_id == LoreDocument.id)
        .where(CampaignLore.campaign_id == campaign_id)
        # A refresh writes a new inactive index while the previous key remains usable.
        # Retrieval therefore follows the active key, not the transient worker status.
        .where(LoreDocument.index_key != "")
        .order_by(LoreDocument.filename)
    ).all()
    return tuple(
        LoreReference(
            document_id=document.id or 0,
            filename=document.filename,
            index_key=document.index_key,
            index_table=document.index_table,
            embed_model=document.embed_model,
            embed_dimension=document.embed_dimension,
        )
        for document in rows
        if document.id is not None and document.index_key
    )


def recent_suggestions(session: Session, campaign_id: int, *, sets: int = 3) -> tuple[str, ...]:
    """Suggested actions from the last few turns, newest last, so new ones can avoid them."""
    events = session.exec(
        select(GameEvent)
        .where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.event_type.in_(("choices_updated", "campaign_intro_generated")),  # type: ignore[attr-defined]
        )
        .order_by(GameEvent.id.desc())
        .limit(sets)
    ).all()
    seen: list[str] = []
    for event in reversed(events):
        try:
            choices = json.loads(event.payload_json).get("choices") or []
        except (json.JSONDecodeError, AttributeError):
            continue
        seen.extend(choice for choice in clean_choice_list(choices) if choice not in seen)
    return tuple(seen)


GM_CHRONICLE_ENTRIES = 8


def _chronicle(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.chronicle import chronicle_entries

    return chronicle_entries(session, campaign_id)


def _named(session: Session, campaign_id: int) -> str:
    told = select(Turn.content).where(
        Turn.campaign_id == campaign_id, col(Turn.speaker).in_(("DM", "Player"))
    )
    met = select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id)
    return names_in([*session.exec(told), *session.exec(met)])


def build_campaign_context(
    session: Session, campaign_id: int, *, turn_limit: int, exclude_turn_id: int | None = None
) -> CampaignContext:
    from dndllm26.game.one_look import one_look

    with one_look():
        return _context(
            session, campaign_id, turn_limit=turn_limit, exclude_turn_id=exclude_turn_id
        )


def _context(
    session: Session, campaign_id: int, *, turn_limit: int, exclude_turn_id: int | None
) -> CampaignContext:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise NotFoundError("Campaign not found.")
    from dndllm26.game.armor import sync_armor_class

    sync_armor_class(session, campaign_id, commit=False)  # saved with the turn that follows
    state = get_or_create_world_state(session, campaign_id)
    characters = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    statement = select(Turn).where(Turn.campaign_id == campaign_id)
    if exclude_turn_id is not None:
        statement = statement.where(Turn.id != exclude_turn_id)
    newest = session.exec(
        statement.order_by(Turn.created_at.desc(), Turn.id.desc()).limit(turn_limit)
    ).all()
    turns = list(reversed(newest))
    travel = gm_travel(session, campaign_id)
    # Whoever plays in Russian or Japanese is answered in it; for the others a slip isn't told on from.
    theirs = [turn.content for turn in turns if turn.speaker == "Player"]
    own_script = slip(" ".join([campaign.title, campaign.setting, *theirs])) >= 0
    plain = tuple if own_script else without_slips
    context = CampaignContext(
        campaign_id=campaign_id,
        title=campaign.title,
        setting=campaign.setting,
        tone=campaign.tone,
        characters=tuple(
            CharacterSnapshot(
                name=character.name,
                ancestry=character.ancestry,
                character_class=character.character_class,
                backstory=character.backstory,
                role=character.role,
                level=character.level,
                abilities=tuple((ability, score(character, ability)) for ability in ABILITIES),
                current_hp=character.current_hp,
                max_hp=character.max_hp,
                armor_class=character.armor_class,
                armor_worn=_worn(character),
                spoken_of=spoken_of(character.resources_json),
                magic=magic_line(character),
                expertise=tuple(expertise_skills(character)),
                languages=tuple(known(character)),
                languages_open=int(str(languages_card(character)["left"])),
                skills=tuple(json.loads(character.skills_json)),
                inventory=tuple(json.loads(character.inventory_json)),
                conditions=tuple(json.loads(character.conditions_json)),
                spells="; ".join(
                    part for part in (spell_summary(character), feature_summary(character)) if part
                ),
            )
            for character in characters
        ),
        turns=tuple(
            TurnSnapshot(speaker=turn.speaker, content=told, id=turn.id or 0)
            for turn in turns
            if (told := turn.content if own_script else before_the_slip(turn.content))
        ),
        world=WorldSnapshot(
            current_location=state.current_location,
            active_objective=state.active_objective,
            scene_summary=state.scene_summary
            if own_script
            else before_the_slip(state.scene_summary),
            choices=tuple(choices_from_state(state)),
            facts=plain(_tidy_facts(json.loads(state.facts_json))),
            npcs=plain(json.loads(state.npcs_json)),
            recent_choices=recent_suggestions(session, campaign_id),
            recent_actions=tuple(turn.content for turn in turns if turn.speaker == "Player")[-5:],
            renown=renown(session, campaign_id),
            active_quests=tuple(
                quest.title
                for quest in session.exec(
                    select(Quest)
                    .where(Quest.campaign_id == campaign_id, Quest.status == "active")
                    .order_by(Quest.id)
                ).all()
            ),
            quest_aims=tuple(
                f"{title}: {aim}"
                for title, aim in session.exec(
                    select(Quest.title, Quest.objective)
                    .where(Quest.campaign_id == campaign_id, Quest.status == "active")
                    .order_by(Quest.id)
                ).all()
            ),
            over_now=_over_now(session, campaign_id),
            npc_feelings=plain(npc_feelings(session, campaign_id)),
            who_is_who=_who_is_who(session, campaign_id, json.loads(state.npcs_json)),
            factions=faction_lines(session, campaign_id),
            places_visited=travel[0],
            town_plan=townmap.for_the_gm(session, campaign_id),
            town_people=townmap.keepers(session, campaign_id),
            roads=travel[1],
            clock=clock_label(session, campaign_id),
            new_day=fresh_day(session, campaign_id),
            time_passed=_time_passed(session, campaign_id),
            foe_returns=_foe_returns(session, campaign_id),
            camp_companion=(talker := camp_companion(session, campaign_id)),
            **camp_scene(session, campaign_id, talker),
            foes_at_large=tuple(foes_at_large(session, campaign_id)),
            fallen_foes=tuple(fallen_foes(session, campaign_id)),
            lying_here=lying_here(session, campaign_id),
            weather=sky_now(session, campaign_id),
            avoid=avoided_topics(session, campaign_id),
            wanted_more=wanted_more(session, campaign_id),
            hero_goal=hero_goal(session, campaign_id),
            rumours=(*_rumours(session, campaign_id), *_old_places(session, campaign_id)),
            retell_note=_retell_note(session, campaign_id),
            treasure_ideas=tuple(
                fitting_treasure(
                    characters, 4, campaign_id * 1000 + current_time(session, campaign_id)[0]
                )
            ),
            trouble=trouble_pending(session, campaign_id),
            wandering=whom_they_meet(session, campaign_id),
            wayside=wayside_line(session, campaign_id),
            pit=_pit_line(session, campaign_id),
            feast=_feast_line(session, campaign_id),
            chart=_chart_line(session, campaign_id),
            nemesis=nemesis.line_for(session, campaign_id),
            spirit=spirits.line_for(session, campaign_id),
            bonds=bonds.line_for(session, campaign_id),
            ship=voyage.line_for(session, campaign_id),
            journey=journeys.line_for(session, campaign_id),
            hunt=hunts.line_for(session, campaign_id),
            realm=realm.line_for(session, campaign_id),
            elsewhere=worlds.line_for(session, campaign_id),
            crime=trade.line_for(session, campaign_id),
            pastimes=_pastimes(session, campaign_id),
            magic_at_work=magic_lines(session, campaign_id),
            just_cast=_just_cast(session, campaign_id),
            bastion=_bastion_for_the_gm(session, campaign_id),
            jobs=_jobs_for_the_gm(session, campaign_id),
            in_hand=_in_hand(session, campaign_id),
            foes_wait=_foes_wait(session, campaign_id),
            at_it=_at_it(session, campaign_id),
            agreed=_agreed(session, campaign_id, json.loads(state.npcs_json), characters),
            papers=for_the_gm(session, campaign_id),
            on_paper=of_an_open_story(session, campaign_id),
            news=news.in_short(session, campaign_id),
            gone_through=gone_through(session, campaign_id),
            letters=post.written_between(session, campaign_id),
            least_dc=_least_dc(session, campaign_id),
            work_on_offer=_work_on_offer(session, campaign_id),
            on_the_table=_on_the_table(session, campaign_id),
            quiet_quests=_quiet_quests(session, campaign_id),
            claimed_done=_claimed_done(session, campaign_id),
            been_there=_been_there(session, campaign_id),
            mysteries=_mysteries(session, campaign_id),
            stalled=_stalled(session, campaign_id),
            on_a_story=_on_a_story(session, campaign_id),
            behind=_behind(session, campaign_id),
            said_before=_said_before(session, campaign_id, json.loads(state.npcs_json), characters),
            words_given=_words_given(session, campaign_id, json.loads(state.npcs_json), characters),
            trade_talk=_trade_talk(session, campaign_id),
            talk_worth=_talk_worth(session, campaign_id),
            credit=_credit(session, campaign_id),
            troubled=_troubled(session, campaign_id),
            rich_talk=_rich_talk(session, campaign_id),
            the_rich=_the_rich(session, campaign_id),
            for_sale=_for_sale(session, campaign_id),
            magic_shelf=_magic_shelf(session, campaign_id),
            ventures=_money_out(session, campaign_id),
            **_finds(session, campaign_id),
        ),
        lore_documents=get_lore_references(session, campaign_id),
        failed_checks=tuple(recent_failed_checks(session, campaign_id)),
        adventure=adventure_snapshot(session, campaign_id),
        chronicle=tuple(_chronicle(session, campaign_id)[-GM_CHRONICLE_ENTRIES:]),
        named=_named(session, campaign_id),
    )
    return _below(session, campaign_id, context)


def _chart_line(session: Session, campaign_id: int) -> str:
    from dndllm26.game.charts import line_for

    return line_for(session, campaign_id)


def _charts(session: Session, campaign_id: int) -> list[dict[str, object]]:
    from dndllm26.game.charts import view

    return view(session, campaign_id)


def _evening(session: Session, campaign_id: int) -> dict[str, object]:
    from dndllm26.game.evening.town import evening_view

    return evening_view(session, campaign_id)


def _pastimes(session: Session, campaign_id: int) -> str:
    from dndllm26.game.evening.town import when

    return when(session, campaign_id)


def _feast_line(session: Session, campaign_id: int) -> str:
    from dndllm26.game.evening.feasts import line_for

    return line_for(session, campaign_id)


def _pit_line(session: Session, campaign_id: int) -> str:
    from dndllm26.game.evening.pit import line_for

    return line_for(session, campaign_id)


def _old_places(session: Session, campaign_id: int) -> list[str]:
    """One of the dungeons that people speak of, another one each day."""
    from dndllm26.game.delves.run import offers

    spoken_of = offers(session, campaign_id)
    if not spoken_of:
        return []
    one = spoken_of[current_time(session, campaign_id)[0] % len(spoken_of)]
    return [f"about {one['title']}, an old place not far from here: {one['rumour']}"]


def _below(session: Session, campaign_id: int, context: CampaignContext) -> CampaignContext:
    """In an old place there's no weather, no road and no messenger with the main plot: only the room."""
    from dndllm26.game.delves import run as delves

    told = delves.lines(session, campaign_id)
    if not told:
        return context
    if not delves.inside(session, campaign_id):
        return replace(context, world=replace(context.world, delve=told))
    return replace(
        context, adventure=None,
        world=replace(context.world, delve=told, delve_room=delves.room_told(session, campaign_id), **delves.for_the_referee(session, campaign_id), weather="", trouble=False, wandering="", wayside="", rumours=(),
                      stalled=0, new_day=False, foe_returns="", beginning=""),
    )  # fmt: skip


def seed_default_heroes(session: Session) -> None:
    if session.exec(select(Hero.id)).first() is not None:
        return
    sheet = build_hero_sheet("Human", "Rogue")
    session.add(
        Hero(
            name="Mira Voss",
            ancestry="Human",
            character_class="Rogue",
            backstory=(
                "A careful scout who knows the city roofs and owes a debt to a vanished archivist."
            ),
            inventory_json=json.dumps(["shortbow", "leather armor", "lockpicks", "hooded lantern"]),
            **{ability: sheet[ability] for ability in ABILITIES},
            max_hp=sheet["max_hp"],
            armor_class=sheet["armor_class"],
            speed=sheet["speed"],
            skills_json=json.dumps(sheet["skills"]),
            saves_json=json.dumps(sheet["saves"]),
            spells_json=json.dumps(sheet["spells"]),
            resources_json=json.dumps(sheet["resources"]),
        )
    )
    session.commit()


STARTING_COINS_EVENT = "starting_coins_granted"


def grant_missing_starting_coins(session: Session) -> None:
    """Once per campaign, give heroes made before money existed their class starting coins."""
    granted = set(
        session.exec(
            select(GameEvent.campaign_id).where(GameEvent.event_type == STARTING_COINS_EVENT)
        ).all()
    )
    for campaign_id in session.exec(select(Campaign.id)).all():
        if campaign_id is None or campaign_id in granted:
            continue
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all():
            items = json.loads(character.inventory_json)
            updated = with_starting_coins(items, character.character_class)
            if updated != items:
                character.inventory_json = json.dumps(updated, ensure_ascii=False)
                session.add(character)
        add_event(session, campaign_id, STARTING_COINS_EVENT, {})
    session.commit()


def character_from_hero(hero: Hero, campaign_id: int, role: str) -> Character:
    """A fresh, fully healed campaign character built from a roster hero."""
    from dndllm26.game.armor import armor_class_for

    character = _character_from_hero(hero, campaign_id, role)
    character.armor_class = armor_class_for(character)  # from the armour they bring
    return character


def _with_the_past(items: list[str], resources_json: str) -> list[str]:
    """2024: a Criminal and a Wayfarer bring their own thieves' tools."""
    from dndllm26.game.backgrounds import background_of, own_tool
    from dndllm26.game.skills import TOOL_ITEMS, TOOL_PASTS

    if background_of(resources_json) not in TOOL_PASTS and own_tool(resources_json) != "thieves":
        return items
    has = any(tool in str(item).casefold() for item in items for tool in TOOL_ITEMS)
    return items if has else [*items, "thieves' tools"]


def _character_from_hero(hero: Hero, campaign_id: int, role: str) -> Character:
    return Character(
        campaign_id=campaign_id,
        name=hero.name,
        ancestry=hero.ancestry,
        character_class=hero.character_class,
        backstory=hero.backstory,
        inventory_json=json.dumps(
            with_starting_coins(
                _with_the_past(json.loads(hero.inventory_json), hero.resources_json),
                hero.character_class,
            ),
            ensure_ascii=False,
        ),
        role=role,
        level=hero.level,
        **{ability: getattr(hero, ability) for ability in ABILITIES},
        max_hp=hero.max_hp,
        current_hp=hero.max_hp,
        armor_class=hero.armor_class,
        speed=hero.speed,
        skills_json=hero.skills_json,
        saves_json=hero.saves_json,
        spells_json=hero.spells_json,
        resources_json=hero.resources_json,
    )


def create_campaign(
    session: Session,
    *,
    title: str,
    setting: str,
    tone: str,
    protagonist_id: int,
    companion_ids: Sequence[int],
    lore_document_ids: Sequence[int],
    adventure_document_id: int | None = None,
    adventure_story: int | None = None,
    start_level: int = 1,
) -> Campaign:
    campaign = Campaign(title=title, setting=setting, tone=tone)
    session.add(campaign)
    session.flush()
    if campaign.id is None:
        raise RuntimeError("Campaign id was not generated")

    session.add(
        Turn(
            campaign_id=campaign.id,
            speaker="System",
            content=f"Campaign created. Setting: {setting} Tone: {tone}",
        )
    )
    session.add(
        WorldState(
            campaign_id=campaign.id,
            current_location="Campaign opening",
            active_objective="Establish the first scene.",
            scene_summary=f"{setting} Tone: {tone}",
            choices_json=json.dumps(DEFAULT_CHOICES),
        )
    )
    session.add(CampaignOpening(campaign_id=campaign.id))
    if adventure_story is not None:
        if (story := BY_NUMBER.get(adventure_story)) is None:
            raise NotFoundError("There's no such adventure on the shelf.")
        begin_story(session, campaign.id, story, met=True)
    else:
        session.add(
            Quest(
                campaign_id=campaign.id,
                title="Answer the opening call",
                objective="Discover the immediate threat and choose how to confront it.",
                status="active",
                milestone_reward=1,
            )
        )

    protagonist = session.get(Hero, protagonist_id)
    if not protagonist:
        raise NotFoundError("A valid protagonist is required.")
    hero_roles = [
        (protagonist_id, "protagonist"),
        *[(value, "companion") for value in companion_ids],
    ]
    seen_heroes: set[int] = set()
    for hero_id, role in hero_roles:
        if hero_id in seen_heroes:
            continue
        hero = session.get(Hero, hero_id)
        if not hero:
            continue
        seen_heroes.add(hero_id)
        session.add(character_from_hero(hero, campaign.id, role))

    if adventure_document_id is not None and adventure_story is None:
        if session.get(AdventureBook, adventure_document_id) is None:
            raise ConflictError("That book is not set up as an adventure yet.")
        session.add(CampaignAdventure(campaign_id=campaign.id, document_id=adventure_document_id))
        lore_document_ids = [adventure_document_id, *lore_document_ids]
    seen_lore: set[int] = set()
    for document_id in lore_document_ids:
        if document_id in seen_lore:
            continue
        document = session.get(LoreDocument, document_id)
        if not document:
            continue
        seen_lore.add(document_id)
        session.add(CampaignLore(campaign_id=campaign.id, lore_document_id=document_id))

    add_event(
        session,
        campaign.id,
        "campaign_created",
        {"title": title, "setting": setting, "tone": tone},
    )
    add_event(session, campaign.id, STARTING_COINS_EVENT, {})
    from dndllm26.game.veterans import veteran_of

    seasoned = protagonist.level if veteran_of(protagonist.resources_json) else 1
    start_at(session, campaign, max(start_level, seasoned))
    session.commit()
    session.refresh(campaign)
    return campaign


def list_campaigns(session: Session, *, include_archived: bool = False) -> list[Campaign]:
    """Every campaign, newest activity first (no cap: older ones must not vanish)."""
    statement = select(Campaign)
    if not include_archived:
        statement = statement.where(Campaign.archived_at.is_(None))
    return list(session.exec(statement.order_by(Campaign.updated_at.desc())).all())


def list_turns(
    session: Session,
    campaign_id: int,
    *,
    limit: int,
    cursor: str | None = None,
) -> tuple[list[Turn], bool, str | None]:
    statement = select(Turn).where(Turn.campaign_id == campaign_id)
    if cursor is not None:
        before, before_id = decode_turn_cursor(cursor)
        statement = statement.where(
            or_(
                Turn.created_at < before,
                and_(Turn.created_at == before, Turn.id < before_id),
            )
        )
    rows = session.exec(
        statement.order_by(Turn.created_at.desc(), Turn.id.desc()).limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    selected = list(reversed(rows[:limit]))
    next_cursor = encode_turn_cursor(selected[0]) if has_more and selected else None
    return selected, has_more, next_cursor


def encode_turn_cursor(turn: Turn) -> str:
    if turn.id is None:
        raise ValueError("Cannot create a cursor for an unpersisted turn.")
    payload = json.dumps(
        {"created_at": turn.created_at.isoformat(), "id": turn.id, "v": 1},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def decode_turn_cursor(value: str) -> tuple[datetime, int]:
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
        if not isinstance(payload, dict) or payload.get("v") != 1:
            raise ValueError
        created_at = datetime.fromisoformat(payload["created_at"])
        turn_id = payload["id"]
        if not isinstance(turn_id, int) or isinstance(turn_id, bool) or turn_id <= 0:
            raise ValueError
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, binascii.Error) as exc:
        raise ValidationError("The history cursor is malformed or unsupported.") from exc
    return created_at, turn_id


def _foe_returns(session: Session, campaign_id: int) -> str:
    """When the day has turned (or downtime passed), a foe at large may come back."""
    import re

    from dndllm26.game.clock import current_time
    from dndllm26.game.foes_at_large import foe_returns

    passed = _time_passed(session, campaign_id)
    if not passed and not fresh_day(session, campaign_id):
        return ""
    if voyage.aboard(session, campaign_id):
        return ""
    from dndllm26.game.lairs import comes_today

    if wings := comes_today(session, campaign_id, current_time(session, campaign_id)[0]):
        return wings
    if theirs := nemesis.comes_today(session, campaign_id, current_time(session, campaign_id)[0]):
        return theirs
    days = int(match.group(1)) if (match := re.match(r"(\d+) day", passed)) else 1
    day, _time = current_time(session, campaign_id)
    return foe_returns(campaign_id, day, days, tuple(foes_at_large(session, campaign_id)))


def _time_passed(session: Session, campaign_id: int) -> str:
    from dndllm26.game.downtime import time_passed

    return time_passed(session, campaign_id)


def _pins(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.gm_memory import pinned_facts

    return pinned_facts(session, campaign_id)


def _table_talk(session: Session, campaign_id: int) -> list[dict[str, str]]:
    from dndllm26.game.ask_gm import table_talk

    return table_talk(session, campaign_id)


def _who_is_who(
    session: Session, campaign_id: int, here: Sequence[str]
) -> tuple[tuple[str, str], ...]:
    from dndllm26.game.holdings import owned
    from dndllm26.game.jobs import open_jobs
    from dndllm26.game.npc_memory import _remembered
    from dndllm26.game.pronouns import he_or_she

    names = [
        *(str(one).partition(",")[0].partition("(")[0] for one in here),
        *(one["who"] for one in open_jobs(session, campaign_id)),
        *(one.who for one, _bad in owned(session, campaign_id)[:8]),
        *(one.name for one in _remembered(session, campaign_id)[:12]),
    ]
    from dndllm26.game.story_people import words_of

    of_the_book = words_of(session, campaign_id)
    known = {name for name, _word in of_the_book}
    return (*of_the_book, *(one for one in he_or_she(session, campaign_id, names) if one[0] not in known))  # fmt: skip


def _settled(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.progression import settled

    return settled(session, campaign_id)


def _safe_place(session: Session, campaign_id: int) -> bool:
    from dndllm26.game.progression import _safe_to_rest

    return _safe_to_rest(session, campaign_id)


def campaign_detail(
    session: Session, campaign_id: int, *, turn_limit: int, cursor: str | None = None
) -> dict[str, object]:
    from dndllm26.game.one_look import one_look

    with one_look():
        return _detail(session, campaign_id, turn_limit=turn_limit, cursor=cursor)


def _detail(
    session: Session, campaign_id: int, *, turn_limit: int, cursor: str | None
) -> dict[str, object]:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise NotFoundError("Campaign not found.")
    _sync_armor(session, campaign_id)
    state = get_or_create_world_state(session, campaign_id)
    if state in session.new:
        session.commit()
        session.refresh(state)
    characters = session.exec(
        select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
    ).all()
    turns, has_more, next_cursor = list_turns(
        session,
        campaign_id,
        limit=turn_limit,
        cursor=cursor,
    )
    pending = get_pending_roll(session, campaign_id)
    recoverable = get_recoverable_operation(session, campaign_id)
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).first()
    last_roll = session.exec(
        select(DiceRoll)
        .where(DiceRoll.campaign_id == campaign_id)
        .order_by(DiceRoll.created_at.desc(), DiceRoll.id.desc())
    ).first()
    quests = session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id).order_by(Quest.status, Quest.id)
    ).all()
    from dndllm26.game.history import fallen_heroes, needs_successor

    return {
        "fallen": fallen_heroes(session, campaign_id),
        "needs_successor": needs_successor(session, campaign_id),
        "npcs": npc_journal(session, campaign_id),
        "map": travel_map(session, campaign_id),
        "chronicle": _chronicle(session, campaign_id),
        "tally": campaign_tally(session, campaign_id),
        "deeds": campaign_deeds(session, campaign_id),
        "dice_log": dice_log(session, campaign_id),
        "foes_at_large": foes_at_large(session, campaign_id),
        "factions": faction_journal(session, campaign_id),
        "safe_place": _safe_place(session, campaign_id),
        "can_downtime": _settled(session, campaign_id),
        **_food(session, campaign_id),
        "shop": _shop(session, campaign_id),
        "bastion": _bastion(session, campaign_id),
        "jobs": _jobs(session, campaign_id),
        "offers": _offers(session, campaign_id),
        "find": _find(session, campaign_id),
        "fortune": _fortune(session, campaign_id),
        "stands": _why_it_stands(session, campaign_id),
        "ending": _ending(session, campaign_id),
        "delve": _delve(session, campaign_id),
        "evening": _evening(session, campaign_id),
        "charts": _charts(session, campaign_id),
        "nemesis": nemesis.view(session, campaign_id),
        "spirit": spirits.view(session, campaign_id),
        "bonds": bonds.view(session, campaign_id),
        "chase": chase.view(session, campaign_id),
        "ship": voyage.view(session, campaign_id),
        "journey": journeys.view(session, campaign_id),
        "hunt": hunts.view(session, campaign_id),
        "realm": realm.view(session, campaign_id),
        "worlds": worlds.view(session, campaign_id),
        "crime": trade.view(session, campaign_id),
        "mysteries": _clues(session, campaign_id),
        "table_talk": _table_talk(session, campaign_id),
        "pinned_facts": _pins(session, campaign_id),
        "armor": _armor_labels(session, campaign_id),
        "untrained_weapons": _untrained(session, campaign_id),
        "magic_ac": _magic_ac(session, campaign_id),
        "magic": {str(character.id): magic_card(character) for character in characters},
        "spellcasting": {
            str(character.id): card for character in characters if (card := spell_card(character))
        },
        "paths": {
            str(character.id): card for character in characters if (card := path_card(character))
        },
        "story_magic": {
            str(character.id): menu
            for character in characters
            if character.current_hp > 0 and (menu := magic_menu(character))
        },
        "magic_at_work": described(session, campaign_id),
        "folk": {
            str(character.id): card for character in characters if (card := folk_card(character))
        },
        "classes": {
            str(character.id): card for character in characters if (card := class_card(character))
        },
        "feats": {
            str(character.id): card for character in characters if (card := feat_card(character))
        },
        "feat_choices": {
            str(character.id): choices
            for character in characters
            if character.role == "protagonist" and (choices := waiting_choices(character))
        },
        "features": {
            str(character.id): feature_list(character, on_sheet=True)
            for character in session.exec(
                select(Character).where(Character.campaign_id == campaign_id)
            ).all()
        },
        "languages": {str(character.id): languages_card(character) for character in characters},
        "skill_sheets": {
            str(character.id): skill_sheet(character)
            for character in session.exec(
                select(Character).where(Character.campaign_id == campaign_id)
            ).all()
        },
        "foes_faced": foes_faced(session, campaign_id),
        "papers": papers(session, campaign_id),
        "post": post.view(session, campaign_id),
        "news": news.view(session, campaign_id),
        "adventure": adventure_detail(session, campaign_id),
        "avoid": avoided_topics(session, campaign_id),
        "wanted_more": wanted_more(session, campaign_id),
        "hero_goal": hero_goal(session, campaign_id),
        "inner": inner.view(session, campaign_id),
        "one_life": one_life.view(session, campaign_id),
        "quests_aside": aside(session, campaign_id),
        "town": townmap.view(session, campaign_id),
        "spoken_of": next(
            (spoken_of(one.resources_json) for one in characters if one.role == "protagonist"), ""
        ),
        "rumours": _rumours(session, campaign_id),
        "notes": player_notes(session, campaign_id),
        "clock": {
            **dict(zip(("day", "time"), current_time(session, campaign_id), strict=True)),
            "weather": sky_now(session, campaign_id),
        },
        "campaign": campaign,
        "characters": characters,
        "turns": turns,
        "world_state": state,
        "choices": choices_from_state(state),
        "pending_roll": pending_roll_snapshot(pending) if pending else None,
        "recoverable_operation": recoverable,
        "opening": {
            "status": opening.status if opening else "needed",
            "idempotency_key": opening.idempotency_key if opening else None,
            "error": opening.error_message if opening else None,
            "retryable": not opening or opening.status in {"needed", "failed"},
        },
        "last_roll": (
            {
                "id": last_roll.id,
                "pending_roll_id": last_roll.pending_roll_id,
                "formula": last_roll.formula,
                "rolls": list(json.loads(last_roll.rolls_json)),
                "modifier": last_roll.modifier,
                "total": last_roll.total,
                "dc": last_roll.dc,
                "outcome": last_roll.outcome,
                "reason": last_roll.reason,
            }
            if last_roll
            else None
        ),
        "encounter": encounter_detail(session, campaign_id),
        "quests": [
            {
                "id": quest.id,
                "title": quest.title,
                "objective": quest.objective,
                "status": quest.status,
                "milestone_reward": quest.milestone_reward,
            }
            for quest in quests
        ],
        "turn_page": {
            "has_more": has_more,
            "next_cursor": next_cursor,
            "limit": turn_limit,
        },
    }


def _rumours(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.rumours import current_rumours

    return current_rumours(session, campaign_id)


def _ending(session: Session, campaign_id: int) -> dict[str, bool]:
    from dndllm26.game.epilogue import ended, ready_to_end

    return {"ready": ready_to_end(session, campaign_id), "ended": ended(session, campaign_id)}


def _why_it_stands(session: Session, campaign_id: int) -> str:
    from dndllm26.game.retell import why_it_stands

    return why_it_stands(session, campaign_id)


def _retell_note(session: Session, campaign_id: int) -> str:
    from dndllm26.game.retell import retell_note

    return retell_note(session, campaign_id)


def _tidy_facts(facts: list[str]) -> list[str]:
    from dndllm26.game.gm_memory import collapse_similar

    return collapse_similar([str(fact) for fact in facts])


def _just_cast(session: Session, campaign_id: int) -> tuple[str, ...]:
    """What was cast as part of the move the GM is answering now."""
    from dndllm26.db.models import ActionRequest

    waiting = session.exec(
        select(ActionRequest.id).where(
            ActionRequest.campaign_id == campaign_id,
            ActionRequest.status.in_(["processing", "roll_required"]),
        )
    ).all()
    return tuple(cast_with(session, campaign_id, [int(one) for one in waiting if one])["told"])


def _magic_shelf(session: Session, campaign_id: int) -> str:
    from dndllm26.game.market import magic_on_the_shelf

    return magic_on_the_shelf(session, campaign_id)


def _delve(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.delves.run import view

    return view(session, campaign_id)


def _find(session: Session, campaign_id: int) -> dict[str, Any] | None:
    from dndllm26.game.finds import find_view

    return find_view(session, campaign_id)


def _finds(session: Session, campaign_id: int) -> dict[str, str]:
    from dndllm26.game.finds import ahead, named, open_find, trap_told
    from dndllm26.game.venoms import harvesting

    level = max((member.level for member in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)).all()), default=1)  # fmt: skip
    return {
        "find_inside": named(ahead(session, campaign_id), level),
        "find_here": named(open_find(session, campaign_id), level),
        "trap_told": trap_told(session, campaign_id),
        "milking": harvesting(session, campaign_id),
    }


def with_finds(session: Session, campaign_id: int, world: WorldSnapshot) -> WorldSnapshot:
    """The world with the treasure of this very move in it."""
    return replace(world, **_finds(session, campaign_id))


def _money_out(session: Session, campaign_id: int) -> tuple[tuple[str, str, int, int], ...]:
    from dndllm26.game.ventures import ventures_view

    return tuple(
        (one["who"], one["title"], int(one["stake"]), int(one["due"]))
        for one in ventures_view(session, campaign_id)["running"]
    )


def _for_sale(session: Session, campaign_id: int) -> str:
    from dndllm26.game.holdings import for_sale_here

    return for_sale_here(session, campaign_id)


_TO_TOWN = re.compile(
    r"\b(?:to|into|in|for|at) (?:the )?(?:town|city|village|market|bazaar|square|(?:job|notice) ?board)\b",
    re.I,
)


@contextmanager
def as_if_in_town(
    session: Session, campaign_id: int, action: str, places: Sequence[str], *, near: bool = False
) -> Iterator[bool]:
    """ "I go back to the Grand Bazaar and ...": what the move does next, it does there. For as long
    as this lasts the hero is in the town place it names, if they've been there; then where they were
    before, until the scene says that they have arrived. `near`: down at the river, two scenes from the
    market, a deal is still a deal in town. Yields whether that's in town."""
    from dndllm26.game.places import lately, place_key
    from dndllm26.game.progression import settled
    from dndllm26.game.traders import moves_on

    if settled(session, campaign_id):
        yield True
        return
    said = f" {action.casefold()} "
    been = [one for one in places if place_key(one) and place_key(one) in said]
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    going = [max(been, key=len)] if been and moves_on(action) else []
    if near:
        going += lately(session, campaign_id)
    if not been and moves_on(action) and _TO_TOWN.search(action):
        going += [
            *lately(session, campaign_id),
            *places,
        ]  # "I walk back to town and look at the board"
    if state is None or not going:
        yield False
        return
    away = state.current_location
    for place in going:
        state.current_location = place
        session.add(state)
        session.flush()
        if settled(session, campaign_id):
            break
    try:
        yield settled(session, campaign_id)
    finally:
        state.current_location = away
        session.add(state)
        session.flush()


def on_the_way_to(
    session: Session, campaign_id: int, action: str, world: WorldSnapshot
) -> WorldSnapshot:
    """ "I go back to the Grand Bazaar. What's for sale?": the scene is told there, so what the GM
    knows of the place has to be there too."""

    from dndllm26.game.progression import settled

    if settled(session, campaign_id):
        return world
    with as_if_in_town(session, campaign_id, action, world.places_visited) as there:
        if not there:
            return world
        return replace(
            world,
            for_sale=_for_sale(session, campaign_id),
            magic_shelf=_magic_shelf(session, campaign_id),
            ventures=_money_out(session, campaign_id),
            work_on_offer=_work_on_offer(session, campaign_id),
            on_the_table=_on_the_table(session, campaign_id),
            quiet_quests=_quiet_quests(session, campaign_id),
            trade_talk=_trade_talk(session, campaign_id),
        )


def _over_now(session: Session, campaign_id: int, most: int = 5) -> tuple[str, ...]:
    """What the hero has seen to, so that no magistrate asks them to look into the red salt again."""
    done = session.exec(
        select(Quest)
        .where(Quest.campaign_id == campaign_id, Quest.status == "complete")
        .order_by(col(Quest.updated_at).desc(), col(Quest.id).desc())
        .limit(most)
    ).all()
    lines = []
    for quest in done:
        what = " ".join((quest.objective or "").split())[:110].strip(" .")
        lines.append(f"{quest.title} ({what})" if what and what != quest.title else quest.title)
    return tuple(lines)


def _the_rich(session: Session, campaign_id: int) -> str:
    from dndllm26.game.fortunes import who_is_rich

    return who_is_rich(session, campaign_id)


def _rich_talk(session: Session, campaign_id: int) -> str:
    from dndllm26.game.fortunes import talk_of_the_town
    from dndllm26.game.holdings import for_the_gm as businesses
    from dndllm26.game.owing import for_the_gm as debts
    from dndllm26.game.proposals import for_the_gm as letters

    told = (one(session, campaign_id) for one in (businesses, talk_of_the_town, letters, debts))
    return " ".join(line for line in told if line)


def _fortune(session: Session, campaign_id: int) -> dict[str, object]:
    from dndllm26.game.fortunes import ladder_view
    from dndllm26.game.holdings import holdings_view
    from dndllm26.game.holdings import _hero
    from dndllm26.game.market import purse_copper
    from dndllm26.game.owing import debts_view
    from dndllm26.game.proposals import letter_view, owed
    from dndllm26.game.ventures import ventures_view

    hero = _hero(session, campaign_id)
    return {
        **ladder_view(session, campaign_id),
        "ventures": ventures_view(session, campaign_id),
        "holdings": holdings_view(session, campaign_id),
        "letter": letter_view(session, campaign_id),
        "debt": owed(session, campaign_id),
        "debts": debts_view(session, campaign_id, purse_copper(hero) // 100 if hero else 0),
    }


def _trade_talk(session: Session, campaign_id: int) -> str:
    from dndllm26.game.trade_goods import talk_of_the_market

    return talk_of_the_market(session, campaign_id)


def _credit(session: Session, campaign_id: int) -> int:
    from dndllm26.game.holdings import _hero
    from dndllm26.game.owing import room_for_more

    hero = _hero(session, campaign_id)
    return room_for_more(session, campaign_id, hero.level) if hero else 0


def _talk_worth(session: Session, campaign_id: int) -> int:
    from dndllm26.game.talk_money import left_today

    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).first()
    return left_today(session, campaign_id, hero.level) if hero else 0


def _troubled(session: Session, campaign_id: int) -> tuple[str, ...]:
    from dndllm26.game.holdings import owned

    return tuple(place.title for place, bad in owned(session, campaign_id) if bad)


def _behind(session: Session, campaign_id: int) -> str:
    from dndllm26.game.behind import behind

    return behind(session, campaign_id)


def _on_a_story(session: Session, campaign_id: int) -> bool:
    """A ready-made adventure is going on, and the hero hasn't wandered off from it."""
    from dndllm26.game.behind import under_way

    adventure = adventure_snapshot(session, campaign_id)
    if adventure is None:
        return under_way(session, campaign_id)
    return bool(adventure.ends) and not adventure.aftermath and adventure.turns_off_plot < 4  # fmt: skip


def _stalled(session: Session, campaign_id: int) -> int:
    from dndllm26.game.stalls import moves_without_progress

    return moves_without_progress(session, campaign_id)


def _said_before(
    session: Session, campaign_id: int, here: list[str], party: Sequence[Character]
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    from dndllm26.game.said_before import from_earlier

    return from_earlier(session, campaign_id, _everybody_known(session, campaign_id, here, party))


def _everybody_known(
    session: Session, campaign_id: int, here: list[str], party: Sequence[Character]
) -> list[str]:
    from dndllm26.game.npc_memory import _remembered

    own = {one.name.casefold() for one in party}
    known = [*here, *(one.name for one in _remembered(session, campaign_id)[:30])]
    return [one for one in dict.fromkeys(map(str, known)) if one.casefold() not in own]


def _words_given(
    session: Session, campaign_id: int, here: list[str], party: Sequence[Character]
) -> tuple[Word, ...]:
    """Whoever has work on the board isn't among them: what that pays, the game counts itself."""
    from dndllm26.game.jobs import is_called, on_offer, open_jobs
    from dndllm26.game.their_word import from_the_story, hero_level

    board = " ".join(
        [
            *(str(one["who"]) for one in open_jobs(session, campaign_id)),
            *(who for who, *_rest in on_offer(session, campaign_id)),
        ]
    )
    names = _everybody_known(session, campaign_id, here, party)
    return tuple(
        one
        for one in from_the_story(session, campaign_id, names, hero_level(party))
        if not is_called(one.who, board)
    )


def _offers(session: Session, campaign_id: int) -> list[dict[str, object]]:
    from dndllm26.game.offers import offers_view

    return offers_view(session, campaign_id)


def _jobs(session: Session, campaign_id: int) -> dict[str, object]:
    from dndllm26.game.hirelings import hands_view
    from dndllm26.game.jobs import jobs_view

    return {**jobs_view(session, campaign_id), **hands_view(session, campaign_id)}


def _mysteries(session: Session, campaign_id: int) -> tuple[Mystery, ...]:
    from dndllm26.game.mysteries import open_mysteries

    return open_mysteries(session, campaign_id)


def _clues(session: Session, campaign_id: int) -> list[dict[str, object]]:
    from dndllm26.game.mysteries import journal

    return journal(session, campaign_id)


def _claimed_done(session: Session, campaign_id: int) -> tuple[str, ...]:
    from dndllm26.game.jobs import claimed_twice

    return claimed_twice(session, campaign_id)


def _been_there(session: Session, campaign_id: int) -> tuple[str, ...]:
    from dndllm26.game.jobs import been_there

    return been_there(session, campaign_id)


def _least_dc(session: Session, campaign_id: int) -> int:
    from dndllm26.game.jobs import least_dc

    return least_dc(session, campaign_id)


def _agreed(
    session: Session, campaign_id: int, here: list[str], party: Sequence[Character]
) -> tuple[tuple[str, str], ...]:
    from dndllm26.game.agreed import from_the_story

    return from_the_story(session, campaign_id, _everybody_known(session, campaign_id, here, party))


def _at_it(session: Session, campaign_id: int) -> tuple[str, int]:
    from dndllm26.game.what_waits import drags

    return drags(session, campaign_id)


def _foes_wait(session: Session, campaign_id: int) -> tuple[str, int]:
    from dndllm26.game.what_waits import foes_here

    return foes_here(session, campaign_id)


def _in_hand(session: Session, campaign_id: int) -> tuple[str, ...]:
    from dndllm26.game.wanted import what_to_do

    return what_to_do(session, campaign_id)


def _jobs_for_the_gm(session: Session, campaign_id: int) -> tuple[str, ...]:
    from dndllm26.game.jobs import for_the_gm

    return for_the_gm(session, campaign_id)


def _on_the_table(session: Session, campaign_id: int) -> tuple[tuple[str, str, int], ...]:
    from dndllm26.game.offers import open_offers

    return tuple(
        (one["who"], one["item"], int(one["price"])) for one in open_offers(session, campaign_id)
    )


QUIET_AFTER = 40  # turns: the player's moves and the GM's scenes together


def _quiet_quests(session: Session, campaign_id: int) -> tuple[str, ...]:
    """Quests that nobody has said a word about in the last forty turns."""
    lately = session.exec(
        select(Turn.content, Turn.created_at)
        .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["Player", "DM"]))
        .order_by(col(Turn.id).desc())
        .limit(QUIET_AFTER)
    ).all()
    if len(lately) < QUIET_AFTER:
        return ()
    since, told = lately[-1][1], " ".join(content for content, _when in lately).casefold()
    quiet = []
    for quest in session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
    ).all():
        words = [word for word in re.findall(r"[a-z]{5,}", quest.title.casefold())
                 if word not in {"investigate", "trouble", "about"}]  # fmt: skip
        if quest.created_at < since and words and not any(word in told for word in words):
            quiet.append(quest.title)
    return tuple(quiet)


def _work_on_offer(session: Session, campaign_id: int) -> tuple[tuple[str, str, str], ...]:
    from dndllm26.game.jobs import on_offer

    return on_offer(session, campaign_id)


def _bastion(session: Session, campaign_id: int) -> dict[str, object] | None:
    from dndllm26.game.bastions.house import summary

    return summary(session, campaign_id)


def _bastion_for_the_gm(session: Session, campaign_id: int) -> str:
    from dndllm26.game.bastions.house import for_the_gm

    return for_the_gm(session, campaign_id)


def _shop(session: Session, campaign_id: int) -> dict[str, str] | None:
    from dndllm26.game.market import shop_card

    return shop_card(session, campaign_id)


def _food(session: Session, campaign_id: int) -> dict[str, object]:
    from dndllm26.game.forage import foraged_today
    from dndllm26.game.progression import in_the_wild, party_rations

    return {
        "in_the_wild": in_the_wild(session, campaign_id),
        "rations": party_rations(session, campaign_id),
        "foraged_today": foraged_today(session, campaign_id),
    }


def _sync_armor(session: Session, campaign_id: int) -> None:
    from dndllm26.game.armor import sync_armor_class

    sync_armor_class(session, campaign_id)


def _armor_labels(session: Session, campaign_id: int) -> dict[str, str]:
    from dndllm26.game.armor import worn_label

    return {
        str(character.id): worn_label(character)
        for character in session.exec(select(Character).where(Character.campaign_id == campaign_id))
    }


def _worn(character: Character) -> str:
    from dndllm26.game.armor import worn_label

    return worn_label(character)


def _untrained(session: Session, campaign_id: int) -> dict[str, list[str]]:
    from dndllm26.game.weapons import untrained_weapons

    found = {}
    for character in session.exec(select(Character).where(Character.campaign_id == campaign_id)):
        names = untrained_weapons(character)
        if names:
            found[str(character.id)] = names
    return found


def _magic_ac(session: Session, campaign_id: int) -> dict[str, int]:
    from dndllm26.game.magic_items import worn_bonuses

    return {
        str(character.id): worn_bonuses(character)["armor"]
        for character in session.exec(select(Character).where(Character.campaign_id == campaign_id))
    }
