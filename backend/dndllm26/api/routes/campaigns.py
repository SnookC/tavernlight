from __future__ import annotations

from dataclasses import asdict
from typing import Any
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse
from sqlmodel import Session, select

from dndllm26.api.deps import get_resources, get_session
from dndllm26.api.schemas import (
    InnerAnswerIn,
    InnerVoicesIn,
    CopyScrollRequest,
    ReactionRequest,
    LanguageRequest,
    SkillPickRequest,
    SpellChoiceRequest,
    AttuneRequest,
    MarketRequest,
    CampaignCreate,
    CampaignDetailOut,
    CampaignOut,
    CampaignSummaryOut,
    CraftRequest,
    CampaignUpdate,
    AbilityIncreaseRequest,
    AvoidRequest,
    SpokenOfRequest,
    TakeAliveRequest,
    NotesRequest,
    PlotPullRequest,
    StoryChoice,
    HealRequest,
    CastRequest,
    ClassActRequest,
    LetGoRequest,
    PathChoiceRequest,
    SubclassRequest,
    FeatRequest,
    StyleRequest,
    UseRequest,
    WieldRequest,
    OrdersRequest,
    GiveRequest,
    RetellRequest,
    DropRequest,
    ReviveRequest,
    RestRequest,
    BastionAnswerRequest,
    BastionBuildRequest,
    BastionOrderRequest,
    BastionRoomRequest,
    DowntimeRequest,
    FoundBastionRequest,
    EpilogueRequest,
    HeroOut,
    JobRequest,
    OfferRequest,
    HoldingRequest,
    LetterRequest,
    PayBackRequest,
    PostRequest,
    StakeRequest,
    TakeRequest,
    AskRequest,
    FactsEdit,
    ForgetPerson,
    StoryHitOut,
    SuccessorIn,
)
from dndllm26.core.resources import AppResources
from dndllm26.game.hero_sheet import sheet_markdown
from dndllm26.game.story_export import story_markdown
from dndllm26.game.story_search import search_story
from dndllm26.db.models import (
    Campaign,
    CampaignLore,
    CampaignOpening,
    Character,
    Combatant,
    Encounter,
    LoreDocument,
    Quest,
    Turn,
    WorldState,
    now_utc,
)
from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.game.campaigns import (
    campaign_detail,
    create_campaign,
    list_campaigns,
)
from dndllm26.game.field_healing import field_heal, heal_options
from dndllm26.game.feats import pick_skill, take_feat
from dndllm26.game.spell_lists import copy_scroll, set_reaction, set_spells
from dndllm26.game.fighting_styles import choose_style
from dndllm26.game.weapons import wield
from dndllm26.game.revivify import revivify, revivify_options
from dndllm26.game.path_choices import choose as choose_for_path
from dndllm26.game.between import perform as perform_class_act
from dndllm26.game.class_features import class_card
from dndllm26.game.path_choices import path_card
from dndllm26.game.subclasses import choose_subclass
from dndllm26.game.progression import complete_quest, rest_party, spend_ability_increase
from dndllm26.game.recap import recap_for
from dndllm26.game.table_rules import set_avoided_topics, set_player_notes
from dndllm26.game.adventure_store import (
    move_story_on,
    set_adventure_pull,
    take_up_story,
)

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("", response_model=list[CampaignSummaryOut])
def campaigns(
    include_archived: bool = False,
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    rows = list_campaigns(session, include_archived=include_archived)
    ids = [campaign.id for campaign in rows if campaign.id is not None]
    states = (
        session.exec(select(WorldState).where(WorldState.campaign_id.in_(ids))).all() if ids else []
    )
    locations = {state.campaign_id: state.current_location for state in states}
    return [
        {
            **CampaignOut.model_validate(campaign).model_dump(),
            "current_location": locations.get(campaign.id, "Campaign opening"),
            "last_activity_at": campaign.updated_at,
        }
        for campaign in rows
    ]


@router.patch("/{campaign_id}", response_model=CampaignOut)
def update_campaign(
    campaign_id: int,
    payload: CampaignUpdate,
    session: Session = Depends(get_session),
) -> Campaign:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise NotFoundError("Campaign not found.")
    if payload.title is not None:
        campaign.title = payload.title
    if payload.archived is not None:
        campaign.archived_at = now_utc() if payload.archived else None
    campaign.updated_at = now_utc()
    session.add(campaign)
    session.commit()
    session.refresh(campaign)
    return campaign


@router.get("/{campaign_id}/export")
def export_campaign(
    campaign_id: int,
    session: Session = Depends(get_session),
) -> Response:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise NotFoundError("Campaign not found.")
    encounters = session.exec(
        select(Encounter).where(Encounter.campaign_id == campaign_id).order_by(Encounter.id)
    ).all()
    encounter_ids = [row.id for row in encounters if row.id is not None]
    combatants = (
        session.exec(
            select(Combatant)
            .where(Combatant.encounter_id.in_(encounter_ids))
            .order_by(Combatant.encounter_id, Combatant.id)
        ).all()
        if encounter_ids
        else []
    )
    lore = session.exec(
        select(LoreDocument)
        .join(CampaignLore, CampaignLore.lore_document_id == LoreDocument.id)
        .where(CampaignLore.campaign_id == campaign_id)
        .order_by(LoreDocument.filename)
    ).all()
    opening = session.exec(
        select(CampaignOpening).where(CampaignOpening.campaign_id == campaign_id)
    ).first()
    payload = {
        "schema_version": 1,
        "exported_at": now_utc(),
        "campaign": campaign,
        "opening": (
            {
                "status": opening.status,
                "error_code": opening.error_code,
                "error_message": opening.error_message,
                "updated_at": opening.updated_at,
            }
            if opening
            else None
        ),
        "characters": session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all(),
        "world_state": session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first(),
        "quests": session.exec(
            select(Quest).where(Quest.campaign_id == campaign_id).order_by(Quest.id)
        ).all(),
        "turns": session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id)
        ).all(),
        "encounters": encounters,
        "combatants": combatants,
        "lore": [
            {
                "filename": document.filename,
                "size_bytes": document.size_bytes,
                "page_count": document.page_count,
                "status": document.status,
            }
            for document in lore
        ],
    }
    safe_title = _safe_title(campaign)
    return JSONResponse(
        content=jsonable_encoder(payload),
        headers={"Content-Disposition": f'attachment; filename="{safe_title}.json"'},
    )


def _safe_title(campaign: Campaign) -> str:
    return (
        "".join(
            character
            if (character.isascii() and character.isalnum()) or character in {"-", "_"}
            else "-"
            for character in campaign.title.lower()
        ).strip("-")
        or f"campaign-{campaign.id}"
    )


@router.get("/{campaign_id}/search", response_model=list[StoryHitOut])
def search_campaign_story(
    campaign_id: int,
    q: str = Query(default="", max_length=200),
    session: Session = Depends(get_session),
) -> list[dict[str, object]]:
    if not session.get(Campaign, campaign_id):
        raise NotFoundError("Campaign not found.")
    return search_story(session, campaign_id, q)


@router.get("/{campaign_id}/characters/{character_id}/sheet")
def download_sheet(
    campaign_id: int,
    character_id: int,
    session: Session = Depends(get_session),
) -> Response:
    character = session.get(Character, character_id)
    if not character or character.campaign_id != campaign_id:
        raise NotFoundError("Character not found.")
    name = "".join(c if (c.isascii() and c.isalnum()) else "-" for c in character.name.lower())
    return Response(
        content=sheet_markdown(session, character),
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{name.strip("-") or "hero"}-sheet.md"'
        },
    )


@router.get("/{campaign_id}/story")
def download_story(
    campaign_id: int,
    session: Session = Depends(get_session),
) -> Response:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise NotFoundError("Campaign not found.")
    return Response(
        content=story_markdown(session, campaign_id),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{_safe_title(campaign)}-story.md"'},
    )


@router.get("/{campaign_id}/book")
def download_book(
    campaign_id: int,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> Response:
    """The whole tale as a book: one page of HTML that needs nothing else."""
    from dndllm26.game.storybook import story_book

    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise NotFoundError("Campaign not found.")
    return Response(
        content=story_book(session, campaign_id, resources.settings.resolved_upload_dir),
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{_safe_title(campaign)}-book.html"'
        },
    )


@router.post("", response_model=CampaignOut, status_code=201)
async def create(
    payload: CampaignCreate,
    session: Session = Depends(get_session),
) -> CampaignOut:
    campaign = create_campaign(
        session,
        title=payload.title,
        setting=payload.setting,
        tone=payload.tone,
        protagonist_id=payload.protagonist_id,
        companion_ids=payload.companion_ids,
        lore_document_ids=payload.lore_document_ids,
        adventure_document_id=payload.adventure_document_id,
        adventure_story=payload.adventure_story,
        start_level=payload.start_level,
    )
    return CampaignOut.model_validate(campaign)


@router.get("/{campaign_id}", response_model=CampaignDetailOut)
def detail(
    campaign_id: int,
    cursor: str | None = Query(default=None, min_length=1, max_length=512),
    limit: int | None = Query(default=None, ge=20, le=500),
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    result = campaign_detail(
        session,
        campaign_id,
        turn_limit=limit or 100,
        cursor=cursor,
    )
    from dndllm26.game.portraits import campaign_portraits

    result["portraits"] = campaign_portraits(
        session, resources.settings.resolved_upload_dir, campaign_id
    )
    pending = result["pending_roll"]
    if pending is not None:
        result["pending_roll"] = asdict(pending)
    recoverable = result["recoverable_operation"]
    if isinstance(recoverable, dict) and recoverable.get("pending_roll") is not None:
        recoverable["pending_roll"] = asdict(recoverable["pending_roll"])
    return result


@router.post("/{campaign_id}/successor", response_model=CampaignDetailOut, status_code=201)
def successor(
    campaign_id: int,
    payload: SuccessorIn,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """After the hero falls, a roster hero arrives and the story goes on."""
    from dndllm26.game.history import add_successor

    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise NotFoundError("Campaign not found.")
    if campaign.archived_at is not None:
        raise ConflictError("Restore this archived campaign before playing.")
    add_successor(session, campaign_id, payload.hero_id)
    session.commit()
    result = campaign_detail(session, campaign_id, turn_limit=100, cursor=None)
    pending = result["pending_roll"]
    if pending is not None:
        result["pending_roll"] = asdict(pending)
    return result


@router.post("/{campaign_id}/downtime")
def downtime(
    campaign_id: int,
    payload: DowntimeRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    from dndllm26.game.downtime import spend_downtime

    return spend_downtime(session, campaign_id, payload.activity, payload.days, topic=payload.topic)


@router.get("/{campaign_id}/cuts")
def scene_cuts(
    campaign_id: int, session: Session = Depends(get_session)
) -> list[dict[str, object]]:
    """For whoever tends the game: what the model wrote and what was left of it."""
    from dndllm26.game.cuts import cuts

    return cuts(session, campaign_id)


@router.get("/{campaign_id}/craft")
def workbench(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    from dndllm26.game.crafting import bench

    return bench(session, campaign_id)


@router.post("/{campaign_id}/craft")
def craft(
    campaign_id: int, payload: CraftRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    """Work at the bench, or lessons in a new trade: the days pass as in Downtime."""
    from dndllm26.game import crafting

    if payload.do == "pick":
        return crafting.pick_trade(session, campaign_id, payload.trade)
    if payload.do == "learn":
        return crafting.learn(session, campaign_id, payload.trade, payload.weeks)
    if payload.do == "go_on":
        return crafting.go_on(session, campaign_id)
    return crafting.make(session, campaign_id, payload.item, payload.count)


@router.post("/{campaign_id}/jobs/take")
def take_job(
    campaign_id: int, payload: JobRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.jobs import take_job as take

    return take(session, campaign_id, payload.job)


@router.post("/{campaign_id}/jobs/hire")
def hire_somebody(
    campaign_id: int, payload: JobRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    from dndllm26.game.hirelings import take_on

    return take_on(session, campaign_id, payload.job)


@router.post("/{campaign_id}/jobs/{character_id}/dismiss")
def let_somebody_go(
    campaign_id: int, character_id: int, session: Session = Depends(get_session)
) -> dict[str, str]:
    from dndllm26.game.hirelings import let_go

    return let_go(session, campaign_id, character_id)


@router.post("/{campaign_id}/characters/{character_id}/keep", response_model=HeroOut)
def keep_hero(
    campaign_id: int, character_id: int, session: Session = Depends(get_session)
) -> object:
    """Put a hero in the library as they are now, to begin another campaign with."""
    from dndllm26.game.veterans import keep

    return keep(session, campaign_id, character_id)


@router.post("/{campaign_id}/epilogue")
async def end_the_tale(
    campaign_id: int,
    payload: EpilogueRequest,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """The last page of the tale: what became of everybody."""
    from dndllm26.game.epilogue import write_epilogue

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"page": await write_epilogue(session, resources.models, campaign_id, payload.wish)}


@router.post("/{campaign_id}/jobs/haggle")
def haggle_for_job(
    campaign_id: int, payload: JobRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.jobs import ask_for_more

    return ask_for_more(session, campaign_id, payload.job)


@router.post("/{campaign_id}/ventures")
def put_in_money(
    campaign_id: int, payload: StakeRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Put gold into somebody's plan and wait some weeks."""
    from dndllm26.game.ventures import stake

    return {"note": stake(session, campaign_id, payload.venture, payload.gold)}


@router.post("/{campaign_id}/holdings")
def businesses(
    campaign_id: int, payload: HoldingRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Own a business: buy it, sell it, or see to trouble there."""
    from dndllm26.game import holdings

    if payload.what == "buy":
        return {"note": holdings.buy(session, campaign_id, payload.holding)}
    if payload.what == "sell":
        return {"note": holdings.sell(session, campaign_id, payload.holding)}
    if payload.what == "rename":
        return {"note": holdings.rename(session, campaign_id, payload.holding, payload.name)}
    in_person = payload.what == "visit"
    if not payload.holding and not in_person:
        return {"note": holdings.mend_all(session, campaign_id)}
    return {"note": holdings.mend(session, campaign_id, payload.holding, in_person=in_person)}


@router.post("/{campaign_id}/letters")
def write_back(
    campaign_id: int, payload: LetterRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Answer a letter from somebody the hero has become richer than."""
    from dndllm26.game.proposals import answer_letter

    return {"note": answer_letter(session, campaign_id, payload.name, payload.answer)}


@router.post("/{campaign_id}/debts/pay")
def pay_a_debt(
    campaign_id: int, payload: PayBackRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Pay back somebody the hero owes, before the day."""
    from dndllm26.game.owing import pay_back

    return {"note": pay_back(session, campaign_id, payload.debt)}


@router.post("/{campaign_id}/offers/accept")
def accept_offer(
    campaign_id: int, payload: OfferRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Take what somebody in the story offers for something in the pack."""
    from dndllm26.game.offers import accept

    return {"note": accept(session, campaign_id, payload.item)}


@router.post("/{campaign_id}/finds/take")
def take_find(
    campaign_id: int, payload: TakeRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Put treasure that was found here in the hero's pack: all of it, or the things named."""
    from dndllm26.game.finds import take

    return {"note": take(session, campaign_id, payload.items)}


@router.post("/{campaign_id}/offers/haggle")
def haggle_over_offer(
    campaign_id: int, payload: OfferRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """A Persuasion check, once an offer, for a fifth more."""
    from dndllm26.game.offers import ask_for_more

    return {"note": ask_for_more(session, campaign_id, payload.item)}


@router.get("/{campaign_id}/bastion")
def bastion(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    from dndllm26.game.bastions.house import view

    return view(session, campaign_id)


@router.post("/{campaign_id}/bastion")
def found_bastion(
    campaign_id: int, payload: FoundBastionRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.bastions.house import found, view

    note = found(session, campaign_id, payload.name, payload.kind, payload.rooms)
    session.commit()
    return {"note": note, **view(session, campaign_id)}


@router.post("/{campaign_id}/bastion/order")
def bastion_order(
    campaign_id: int, payload: BastionOrderRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.bastions.house import give_order, view

    note = give_order(session, campaign_id, payload.room, payload.choice, payload.topic)
    session.commit()
    return {"note": note, **view(session, campaign_id)}


@router.post("/{campaign_id}/bastion/room")
def bastion_room(
    campaign_id: int, payload: BastionRoomRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.bastions.house import add_room, view

    note = add_room(session, campaign_id, payload.room, payload.instead_of)
    session.commit()
    return {"note": note, **view(session, campaign_id)}


@router.post("/{campaign_id}/bastion/build")
def bastion_build(
    campaign_id: int, payload: BastionBuildRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.bastions.house import build, view

    note = build(session, campaign_id, payload.what, payload.size)
    session.commit()
    return {"note": note, **view(session, campaign_id)}


@router.post("/{campaign_id}/bastion/answer")
def bastion_answer(
    campaign_id: int, payload: BastionAnswerRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    from dndllm26.game.bastions.house import answer, view

    note = answer(session, campaign_id, payload.choice)
    session.commit()
    return {"note": note, **view(session, campaign_id)}


@router.post("/{campaign_id}/bastion/week")
def bastion_week(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    from dndllm26.game.bastions.house import view, week_at_home

    events = week_at_home(session, campaign_id)
    return {"note": " ".join(events), **view(session, campaign_id)}


@router.post("/{campaign_id}/rest")
def rest(
    campaign_id: int,
    payload: RestRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    return {
        "kind": payload.kind,
        "events": rest_party(session, campaign_id, payload.kind, payload.hit_dice),
    }


@router.get("/{campaign_id}/healing")
def healing_options(campaign_id: int, session: Session = Depends(get_session)) -> list[dict]:
    """Ways the party can heal right now, outside a fight."""
    return heal_options(session, campaign_id)


@router.post("/{campaign_id}/healing")
def heal(
    campaign_id: int,
    payload: HealRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    return {
        "message": field_heal(
            session, campaign_id, payload.healer_id, payload.method, payload.target_id
        )
    }


@router.post("/{campaign_id}/quests/{quest_id}/abandon")
def give_up_quest(
    campaign_id: int,
    quest_id: int,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    from dndllm26.game.progression import abandon_quest

    return abandon_quest(session, campaign_id, quest_id)


@router.post("/{campaign_id}/quests/{quest_id}/take-up")
def take_up_quest(
    campaign_id: int,
    quest_id: int,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """A quest that had gone quiet and was put away is open again."""
    from dndllm26.game.aside import take_up

    return take_up(session, campaign_id, quest_id)


@router.post("/{campaign_id}/quests/{quest_id}/complete")
def finish_quest(
    campaign_id: int,
    quest_id: int,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    return complete_quest(session, campaign_id, quest_id)


@router.post("/{campaign_id}/characters/{character_id}/ability-increase")
def ability_increase(
    campaign_id: int,
    character_id: int,
    payload: AbilityIncreaseRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Spend a level 4 ability increase: +2 to one ability or +1 to two."""
    character = spend_ability_increase(session, campaign_id, character_id, list(payload.abilities))
    return {"character_id": character.id, "level": character.level}


@router.post("/{campaign_id}/characters/{character_id}/subclass")
def subclass(
    campaign_id: int,
    character_id: int,
    payload: SubclassRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Choose the hero's path at level 3."""
    character = choose_subclass(session, campaign_id, character_id, payload.subclass)
    return {"character_id": character.id, "subclass": payload.subclass}


@router.post("/{campaign_id}/characters/{character_id}/path-choice")
def path_choice(
    campaign_id: int,
    character_id: int,
    payload: PathChoiceRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Choose what the hero's path leaves open: maneuvers, prey, a beast."""
    character = choose_for_path(
        session, campaign_id, character_id, payload.choice, list(payload.picks)
    )
    return {
        "character_id": character.id, "path": path_card(character), "class": class_card(character),
    }  # fmt: skip


@router.post("/{campaign_id}/characters/{character_id}/cast")
def cast_in_story(
    campaign_id: int,
    character_id: int,
    payload: CastRequest,
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """Cast a spell the game carries out itself, between fights."""
    from dndllm26.game.story_magic import cast_now

    note = cast_now(
        session, campaign_id, character_id, payload.spell, target_id=payload.target_id,
        ritual=payload.ritual, slot_level=payload.slot_level, choice=payload.choice,
    )  # fmt: skip
    return {"note": note}


@router.post("/{campaign_id}/characters/{character_id}/let-go")
def end_spell(
    campaign_id: int,
    character_id: int,
    payload: LetGoRequest,
    session: Session = Depends(get_session),
) -> dict[str, bool]:
    """End one of a caster's lasting spells early."""
    from dndllm26.game.story_magic import let_go

    let_go(session, campaign_id, character_id, payload.spell)
    return {"ended": True}


@router.post("/{campaign_id}/characters/{character_id}/class-act")
def class_act(
    campaign_id: int,
    character_id: int,
    payload: ClassActRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Trade one of a class's resources for another between fights."""
    character = perform_class_act(session, campaign_id, character_id, payload.act)
    return {"character_id": character.id, "class": class_card(character)}


@router.post("/{campaign_id}/characters/{character_id}/feat")
def feat(
    campaign_id: int,
    character_id: int,
    payload: FeatRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Take a feat instead of the waiting ability increase."""
    character = take_feat(session, campaign_id, character_id, payload.feat, payload.ability)
    return {"character_id": character.id, "feat": payload.feat}


@router.post("/{campaign_id}/characters/{character_id}/spells")
def choose_spells(
    campaign_id: int,
    character_id: int,
    payload: SpellChoiceRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Choose the spells a caster has ready: cantrips, prepared spells, a wizard's new pages."""
    character = set_spells(
        session,
        campaign_id,
        character_id,
        prepared=payload.prepared,
        cantrips=payload.cantrips,
        book=payload.book,
        arcana=payload.arcana,
    )
    return {"character_id": character.id}


@router.post("/{campaign_id}/characters/{character_id}/reaction")
def hold_reaction(
    campaign_id: int,
    character_id: int,
    payload: ReactionRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Let Shield, Counterspell or Hellish Rebuke go off by itself, or hold it back."""
    character = set_reaction(session, campaign_id, character_id, payload.spell, payload.on)
    return {"character_id": character.id}


@router.post("/{campaign_id}/characters/{character_id}/copy-scroll")
def copy_scroll_route(
    campaign_id: int,
    character_id: int,
    payload: CopyScrollRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """A wizard copies a scroll into the spellbook."""
    return {"message": copy_scroll(session, campaign_id, character_id, payload.spell)}


@router.post("/{campaign_id}/characters/{character_id}/skill")
def skill_pick(
    campaign_id: int,
    character_id: int,
    payload: SkillPickRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Train in a skill, or double the proficiency in one already known, with a waiting pick."""
    character = pick_skill(
        session, campaign_id, character_id, payload.skill, expertise=payload.expertise
    )
    return {"character_id": character.id, "skill": payload.skill}


@router.post("/{campaign_id}/characters/{character_id}/language")
def language_pick(
    campaign_id: int,
    character_id: int,
    payload: LanguageRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """One of the languages a hero grew up with, or picked up on the road."""
    from dndllm26.game.languages import card, choose

    return card(choose(session, campaign_id, character_id, payload.language))


@router.post("/{campaign_id}/characters/{character_id}/fighting-style")
def fighting_style(
    campaign_id: int,
    character_id: int,
    payload: StyleRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    character = choose_style(session, campaign_id, character_id, payload.style)
    return {"character_id": character.id, "style": payload.style}


@router.post("/{campaign_id}/characters/{character_id}/portrait")
async def upload_portrait(
    campaign_id: int,
    character_id: int,
    file: UploadFile = File(...),
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, bool]:
    """Choose a picture for a party member (PNG, JPEG or WebP, up to 5 MB)."""
    from dndllm26.game.portraits import MAX_PORTRAIT_BYTES, save_portrait

    data = await file.read(MAX_PORTRAIT_BYTES + 1)
    save_portrait(session, resources.settings.resolved_upload_dir, campaign_id, character_id, data)
    return {"saved": True}


@router.get("/{campaign_id}/characters/{character_id}/portrait")
def show_portrait(
    campaign_id: int, character_id: int, resources: AppResources = Depends(get_resources)
) -> FileResponse:
    from dndllm26.game.portraits import portrait_file

    found = portrait_file(resources.settings.resolved_upload_dir, campaign_id, character_id)
    if found is None:
        raise HTTPException(status_code=404, detail="No portrait.")
    return FileResponse(found[0], media_type=found[1], headers={"Cache-Control": "no-cache"})


@router.delete("/{campaign_id}/characters/{character_id}/portrait")
def delete_portrait(
    campaign_id: int, character_id: int, resources: AppResources = Depends(get_resources)
) -> dict[str, bool]:
    from dndllm26.game.portraits import remove_portrait

    remove_portrait(resources.settings.resolved_upload_dir, campaign_id, character_id)
    return {"removed": True}


@router.delete("/{campaign_id}")
def delete_campaign_route(
    campaign_id: int,
    session: Session = Depends(get_session),
    resources: AppResources = Depends(get_resources),
) -> dict[str, object]:
    """Delete a campaign for good. A backup of the whole save is made first."""
    from dndllm26.db.models import ActionRequest
    from dndllm26.db.session import backup_now
    from dndllm26.game.lifecycle import delete_campaign
    from dndllm26.game.portraits import remove_portrait

    if session.get(Campaign, campaign_id) is None:
        raise NotFoundError("Campaign not found.")
    if session.exec(
        select(ActionRequest).where(
            ActionRequest.campaign_id == campaign_id, ActionRequest.status == "processing"
        )
    ).first():
        raise ConflictError("Wait for the GM to finish before deleting this campaign.")
    backup = ""
    path = resources.settings.database_path
    if path is not None and path.exists():
        try:
            backup = backup_now(path).name
        except OSError:
            backup = ""
    character_ids = [
        character.id
        for character in session.exec(
            select(Character).where(Character.campaign_id == campaign_id)
        ).all()
    ]
    delete_campaign(session, campaign_id)
    for character_id in character_ids:
        if character_id is not None:
            remove_portrait(resources.settings.resolved_upload_dir, campaign_id, character_id)
    return {"deleted": True, "backup": backup}


@router.post("/{campaign_id}/forage")
def forage_for_food(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    """In the wild: the party's best survivor spends a few hours looking for food."""
    from dndllm26.game.forage import forage

    if session.get(Campaign, campaign_id) is None:
        raise NotFoundError("Campaign not found.")
    return {"note": forage(session, campaign_id)}


@router.post("/{campaign_id}/session/end")
def call_it_a_night(
    campaign_id: int,
    session: Session = Depends(get_session),
    resources: AppResources = Depends(get_resources),
) -> dict[str, object]:
    """End tonight's session: what happened, a fresh backup, and a recap ready for next time."""
    from dndllm26.db.session import backup_now
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.sessions import end_session

    if session.get(Campaign, campaign_id) is None:
        raise NotFoundError("Campaign not found.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Finish the fight before calling it a night.")
    tally = end_session(session, campaign_id)
    backup = ""
    path = resources.settings.database_path
    if path is not None and path.exists():
        try:
            backup = backup_now(path).name
        except OSError:
            backup = ""
    return {**tally, "backup": backup}


@router.post("/{campaign_id}/characters/{character_id}/drop")
def drop(
    campaign_id: int,
    character_id: int,
    payload: DropRequest,
    session: Session = Depends(get_session),
) -> dict[str, bool]:
    """Leave an item (or coin) behind for good, between fights."""
    from dndllm26.game.inventory_moves import drop_item

    drop_item(session, campaign_id, character_id, payload.item, payload.amount)
    return {"dropped": True}


@router.post("/{campaign_id}/characters/{character_id}/give")
def give(
    campaign_id: int,
    character_id: int,
    payload: GiveRequest,
    session: Session = Depends(get_session),
) -> dict[str, bool]:
    """Hand an item (or coin) to another party member, between fights."""
    from dndllm26.game.inventory_moves import give_item

    give_item(session, campaign_id, character_id, payload.to, payload.item, payload.amount)
    return {"given": True}


@router.get("/{campaign_id}/market")
def market(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    """What the market sells, whether it's open now, and each hero's purse."""
    from dndllm26.game.market import market_view

    if session.get(Campaign, campaign_id) is None:
        raise NotFoundError("Campaign not found.")
    return market_view(session, campaign_id)


@router.post("/{campaign_id}/characters/{character_id}/buy")
def market_buy(
    campaign_id: int,
    character_id: int,
    payload: MarketRequest,
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """Buy from the market at book prices."""
    from dndllm26.game.market import buy

    return {"note": buy(session, campaign_id, character_id, payload.item, payload.quantity)}


@router.post("/{campaign_id}/characters/{character_id}/sell")
def market_sell(
    campaign_id: int,
    character_id: int,
    payload: MarketRequest,
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """Sell to the market for half the book price."""
    from dndllm26.game.market import sell

    return {"note": sell(session, campaign_id, character_id, payload.item, payload.quantity)}


@router.post("/{campaign_id}/characters/{character_id}/orders")
def companion_orders(
    campaign_id: int,
    character_id: int,
    payload: OrdersRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Tell a companion to go all out or to hold their magic for later."""
    from dndllm26.game.companion_orders import set_orders

    character = set_orders(session, campaign_id, character_id, payload.orders)
    return {"character_id": character.id, "orders": payload.orders}


@router.post("/{campaign_id}/characters/{character_id}/wield")
def wield_weapon(
    campaign_id: int,
    character_id: int,
    payload: WieldRequest,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Fight with this weapon from now on (it moves to the front of the pack)."""
    character = wield(session, campaign_id, character_id, payload.item)
    return {"character_id": character.id, "item": payload.item}


@router.post("/{campaign_id}/characters/{character_id}/attune")
def attune_item(
    campaign_id: int,
    character_id: int,
    payload: AttuneRequest,
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """Bond with a magic item over an hour's rest, or let one go."""
    from dndllm26.game.attunement import attune, end_attunement

    change = attune if payload.on else end_attunement
    return {"note": change(session, campaign_id, character_id, payload.item)}


@router.post("/{campaign_id}/characters/{character_id}/use")
def use_magic_item(
    campaign_id: int,
    character_id: int,
    payload: UseRequest,
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """Drink a potion, study a magic book, draw a card, plant a bean... between fights."""
    from dndllm26.game.elixirs import use_item

    return {
        "note": use_item(session, campaign_id, character_id, payload.item, choice=payload.choice)
    }


@router.get("/{campaign_id}/revivify")
def revive_options(campaign_id: int, session: Session = Depends(get_session)) -> list[dict]:
    """Fallen heroes who can still be brought back, and who can do it."""
    from dndllm26.game.temple import temple_options

    friends = revivify_options(session, campaign_id)
    helped = {one["fallen_id"] for one in friends}
    temple = temple_options(session, campaign_id)
    return [*friends, *(one for one in temple if one["fallen_id"] not in helped)]


@router.post("/{campaign_id}/revivify")
def revive(
    campaign_id: int, payload: ReviveRequest, session: Session = Depends(get_session)
) -> dict[str, object]:
    if not payload.caster_id:
        from dndllm26.game.temple import raise_the_dead

        return {"message": raise_the_dead(session, campaign_id, payload.fallen_id)}
    return {"message": revivify(session, campaign_id, payload.fallen_id, payload.caster_id)}


@router.patch("/{campaign_id}/notes")
def campaign_notes(
    campaign_id: int, payload: NotesRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """The player's private notes for this campaign. The GM never sees them."""
    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"notes": set_player_notes(session, campaign_id, payload.text)}


@router.patch("/{campaign_id}/by-hand")
def by_hand_route(
    campaign_id: int, payload: TakeAliveRequest, session: Session = Depends(get_session)
) -> dict[str, bool]:
    """Whether the player takes the companions' turns in a fight too."""
    from dndllm26.game import by_hand

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    by_hand.choose(session, campaign_id, payload.on)
    return {"by_hand": payload.on}


@router.patch("/{campaign_id}/take-alive")
def take_alive_route(
    campaign_id: int, payload: TakeAliveRequest, session: Session = Depends(get_session)
) -> dict[str, bool]:
    """Whether the party's melee blows knock foes out instead of killing them."""
    from dndllm26.game.mercy import choose

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"take_alive": choose(session, campaign_id, payload.on)}


@router.patch("/{campaign_id}/wanted-more")
def wanted_more_route(
    campaign_id: int, payload: AvoidRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """What the player would like more of in their game."""
    from dndllm26.game.table_rules import set_wanted_more

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"wanted_more": set_wanted_more(session, campaign_id, payload.text)}


@router.post("/{campaign_id}/characters/{character_id}/lead")
def lead_route(
    campaign_id: int, character_id: int, session: Session = Depends(get_session)
) -> dict[str, str]:
    """The player plays somebody else of their party from now on."""
    from dndllm26.game.lead import take_over

    return {"name": take_over(session, campaign_id, character_id).name}


@router.post("/{campaign_id}/one-life")
def one_life_route(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    """The vow. There's no way to take it back, and so there's no way to do so here."""
    from dndllm26.game import one_life

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    one_life.vow(session, campaign_id)
    return one_life.view(session, campaign_id)


@router.patch("/{campaign_id}/inner")
def inner_voices_route(
    campaign_id: int, payload: InnerVoicesIn, session: Session = Depends(get_session)
) -> dict[str, object]:
    """Whom the hero listens to, in there."""
    from dndllm26.game import inner

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    inner.choose(session, campaign_id, payload.voices)
    return inner.view(session, campaign_id)


@router.post("/{campaign_id}/inner/answer")
def inner_answer_route(
    campaign_id: int, payload: InnerAnswerIn, session: Session = Depends(get_session)
) -> dict[str, object]:
    """Giving in, or not. What comes back is the move to make."""
    from dndllm26.game import inner

    return inner.answer(session, campaign_id, give_in=payload.give_in)


@router.patch("/{campaign_id}/hero-goal")
def hero_goal_route(
    campaign_id: int, payload: AvoidRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """The hero's own goal, which the GM weaves in now and then."""
    from dndllm26.game.table_rules import set_hero_goal

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"hero_goal": set_hero_goal(session, campaign_id, payload.text)}


@router.patch("/{campaign_id}/spoken-of")
def spoken_of_route(
    campaign_id: int, payload: SpokenOfRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """He, she or they: how people speak of the hero."""
    from dndllm26.game.spoken import set_spoken_of

    return {"spoken_of": set_spoken_of(session, campaign_id, payload.word)}


@router.patch("/{campaign_id}/avoid")
def avoid_topics(
    campaign_id: int, payload: AvoidRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """Lines and veils: topics the player wants kept out of their game."""
    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"avoid": set_avoided_topics(session, campaign_id, payload.text)}


@router.post("/{campaign_id}/adventure")
def take_up(
    campaign_id: int, payload: StoryChoice, session: Session = Depends(get_session)
) -> dict[str, object]:
    """Bring a ready-made adventure into this campaign."""
    return {"title": take_up_story(session, campaign_id, payload.story).title}


@router.post("/{campaign_id}/adventure/on")
def story_on(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    """The story has moved on and the GM hasn't noticed: turn the page."""
    return move_story_on(session, campaign_id)


@router.patch("/{campaign_id}/adventure/pull")
def plot_pull(
    campaign_id: int, payload: PlotPullRequest, session: Session = Depends(get_session)
) -> dict[str, str]:
    """How firmly the GM steers back toward the adventure's plot."""
    return {"pull": set_adventure_pull(session, campaign_id, payload.pull)}


@router.patch("/{campaign_id}/facts")
def edit_gm_facts(
    campaign_id: int, payload: FactsEdit, session: Session = Depends(get_session)
) -> dict[str, list[str]]:
    """Strike out a fact the GM got wrong, or remind it of one."""
    from dndllm26.game.gm_memory import edit_facts

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {
        "facts": edit_facts(
            session,
            campaign_id,
            add=payload.add,
            remove=payload.remove,
            pin=payload.pin,
            unpin=payload.unpin,
        )
    }


@router.post("/{campaign_id}/people/forget")
def forget_npc(
    campaign_id: int, payload: ForgetPerson, session: Session = Depends(get_session)
) -> dict[str, bool]:
    """Take someone the GM recorded by mistake off the People list."""
    from dndllm26.game.gm_memory import forget_person

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    forget_person(session, campaign_id, payload.name)
    return {"forgotten": True}


@router.post("/{campaign_id}/opening/reset")
def new_opening(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, bool]:
    """Before the first move: throw away the opening scene so a new one can be told."""
    from dndllm26.game.openings import reset_opening

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    reset_opening(session, campaign_id)
    return {"reset": True}


@router.post("/{campaign_id}/retell")
def retell_scene(
    campaign_id: int,
    payload: RetellRequest | None = None,
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """Undo the telling of the last scene (when only the telling changed); returns the move to
    send again. An optional note says what to do differently this time."""
    from dndllm26.game.retell import add_retell_note, retell_last

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    result = retell_last(session, campaign_id)
    if payload is not None and payload.note:
        add_retell_note(session, campaign_id, payload.note)
    return result


@router.delete("/{campaign_id}/ask")
def clear_questions(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, bool]:
    from dndllm26.game.ask_gm import clear_table_talk

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    clear_table_talk(session, campaign_id)
    return {"cleared": True}


@router.post("/{campaign_id}/ask")
async def ask_the_gm(
    campaign_id: int,
    payload: AskRequest,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, str]:
    """An out-of-character question for the GM; the story doesn't move."""
    from dndllm26.game.ask_gm import ask_gm

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"answer": await ask_gm(session, resources.models, campaign_id, payload.question)}


@router.post("/{campaign_id}/news")
def buy_the_news(campaign_id: int, session: Session = Depends(get_session)) -> dict[str, Any]:
    """The town's own sheet, for two coppers."""
    from dndllm26.game import news

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    sheet = news.buy(session, campaign_id)
    session.commit()
    return sheet


@router.post("/{campaign_id}/post")
def write_a_letter(
    campaign_id: int,
    payload: PostRequest,
    background: BackgroundTasks,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """A letter goes off with the coach. What comes back is worked out while the player goes on."""
    from dndllm26.game import post

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    letter = post.send(session, campaign_id, payload.to, payload.text)
    session.commit()
    background.add_task(post.answer, resources.engine, resources.models, campaign_id, letter)
    return post.view(session, campaign_id)


@router.post("/{campaign_id}/post/{letter_id}/read")
def read_a_letter(
    campaign_id: int, letter_id: int, session: Session = Depends(get_session)
) -> dict[str, Any]:
    from dndllm26.game import post

    post.mark_read(session, campaign_id, letter_id)
    session.commit()
    return post.view(session, campaign_id)


@router.post("/{campaign_id}/rumours")
async def listen_for_rumours(
    campaign_id: int,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, list[str]]:
    """Three leads the hero could chase, heard where they stand. The story doesn't move."""
    from dndllm26.game.rumours import hear_rumours

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"rumours": await hear_rumours(session, resources.models, campaign_id)}


@router.post("/{campaign_id}/suggestions")
async def fresh_suggestions(
    campaign_id: int,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, list[str]]:
    """A new set of suggested actions for the scene as it stands. The story doesn't move."""
    from dndllm26.game.suggestions import new_suggestions

    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"choices": await new_suggestions(session, resources.models, campaign_id)}


@router.post("/{campaign_id}/recap")
async def session_recap(
    campaign_id: int,
    resources: AppResources = Depends(get_resources),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """A 'Previously on...' recap after a break of two hours or more; null otherwise."""
    if session.get(Campaign, campaign_id) is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"recap": await recap_for(session, resources.models, campaign_id)}
