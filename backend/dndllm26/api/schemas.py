from __future__ import annotations

from datetime import datetime
import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from dndllm26.game.catalog import ABILITIES, ANCESTRIES, CLASSES
from dndllm26.llm.providers import model_id

_IDEMPOTENCY_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
PositiveId = Annotated[int, Field(gt=0)]


def validate_idempotency_key(value: str) -> str:
    cleaned = value.strip()
    if not _IDEMPOTENCY_RE.fullmatch(cleaned):
        raise ValueError(
            "Idempotency-Key must contain 8-128 letters, digits, dots, underscores, colons, or hyphens."
        )
    return cleaned


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CampaignCreate(BaseModel):
    title: str = Field(default="The Shattered Gate", min_length=1, max_length=120)
    setting: str = Field(
        default="A frontier city built over sealed ruins.", min_length=1, max_length=2_000
    )
    tone: str = Field(default="dangerous heroic fantasy", min_length=1, max_length=160)
    protagonist_id: int = Field(gt=0)
    companion_ids: list[PositiveId] = Field(default_factory=list, max_length=5)
    lore_document_ids: list[PositiveId] = Field(default_factory=list, max_length=100)
    adventure_document_id: PositiveId | None = None
    adventure_story: PositiveId | None = None  # a ready-made adventure, by its number
    start_level: int = Field(default=1, ge=1, le=20)

    @field_validator("title", "setting", "tone")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("companion_ids", "lore_document_ids")
    @classmethod
    def unique_positive_ids(cls, values: list[int]) -> list[int]:
        return list(dict.fromkeys(values))


class InnerVoicesIn(BaseModel):
    voices: list[Annotated[str, Field(max_length=20)]] = Field(max_length=9)


class InnerAnswerIn(BaseModel):
    give_in: bool


class CampaignUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    archived: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_empty_or_null_fields(cls, value: Any) -> Any:
        if not isinstance(value, dict) or not value:
            raise ValueError("Provide a campaign title or archive state.")
        null_fields = sorted(key for key, item in value.items() if item is None)
        if null_fields:
            raise ValueError("Campaign fields cannot be null: " + ", ".join(null_fields))
        return value

    @field_validator("title")
    @classmethod
    def strip_optional_title(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class OwnBackground(BaseModel):
    """A background of the player's own making: three abilities, an origin feat, two skills, a tool."""

    name: str = Field(min_length=1, max_length=40)
    abilities: list[str] = Field(min_length=3, max_length=3)
    skills: list[str] = Field(min_length=2, max_length=2)
    feat: str = Field(max_length=40)
    tool: str = Field(default="", max_length=40)
    summary: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def by_the_book(self) -> "OwnBackground":
        from dndllm26.game.catalog import SKILL_ABILITIES
        from dndllm26.game.crafting import TRADE
        from dndllm26.game.feats import FEATS

        self.name = " ".join(self.name.split())
        if not self.name:
            raise ValueError("Give the background a name.")
        if len(set(self.abilities)) != 3 or not set(self.abilities) <= set(ABILITIES):
            raise ValueError("Choose three different abilities.")
        if len(set(self.skills)) != 2 or not set(self.skills) <= set(SKILL_ABILITIES):
            raise ValueError("Choose two different skills.")
        if self.feat not in FEATS or FEATS[self.feat].kind != "origin":
            raise ValueError("Choose one of the origin feats.")
        if self.tool not in {"", "thieves", *TRADE}:
            raise ValueError("Choose one of the listed tools.")
        return self


class HeroCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    background: str | None = Field(default=None, max_length=40)

    @field_validator("background")
    @classmethod
    def _known_background(cls, value: str | None) -> str | None:
        from dndllm26.game.backgrounds import BACKGROUNDS, OWN

        if value in (None, ""):
            return None
        if value not in BACKGROUNDS and value != OWN:
            raise ValueError("Choose one of the listed backgrounds.")
        return value

    own_background: OwnBackground | None = None  # with background "own"
    ancestry: str = Field(default="Human", min_length=1, max_length=80)
    lineage: str | None = Field(default=None, max_length=40)  # an elf's, a tiefling's, a goliath's
    spoken_of: Literal["he", "she", "they"] | None = None
    # Where the background's points go on a new hero: 2 and 1, or 1 to each of its three.
    raise_two: str | None = Field(default=None, max_length=20)
    raise_one: str | None = Field(default=None, max_length=20)
    raise_even: bool = False
    character_class: str = Field(default="Fighter", min_length=1, max_length=80)
    backstory: str = Field(
        default="An adventurer looking for a reason to risk everything.",
        min_length=1,
        max_length=4_000,
    )
    inventory: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(
        default_factory=list, max_length=100
    )
    strength: int | None = Field(default=None, ge=3, le=20)
    dexterity: int | None = Field(default=None, ge=3, le=20)
    constitution: int | None = Field(default=None, ge=3, le=20)
    intelligence: int | None = Field(default=None, ge=3, le=20)
    wisdom: int | None = Field(default=None, ge=3, le=20)
    charisma: int | None = Field(default=None, ge=3, le=20)

    @field_validator("name", "ancestry", "character_class", "backstory")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("ancestry")
    @classmethod
    def supported_ancestry(cls, value: str) -> str:
        if value not in ANCESTRIES:
            raise ValueError("Choose a supported ancestry.")
        return value

    @field_validator("character_class")
    @classmethod
    def supported_class(cls, value: str) -> str:
        if value not in CLASSES:
            raise ValueError("Choose a supported class.")
        return value

    @field_validator("inventory")
    @classmethod
    def clean_inventory(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))

    @model_validator(mode="after")
    def complete_ability_scores(self) -> "HeroCreate":
        supplied = [getattr(self, ability) is not None for ability in ABILITIES]
        if any(supplied) and not all(supplied):
            raise ValueError("Provide all six ability scores or omit all of them.")
        return self


class EpilogueRequest(BaseModel):
    wish: str = Field(default="", max_length=300)  # what the player would like for their hero


class PlayerAction(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Action cannot be empty.")
        return cleaned


class CombatAction(BaseModel):
    action_id: str = Field(min_length=1, max_length=80)
    target_id: int | None = Field(default=None, gt=0)
    destination_lane: Literal["front", "back"] | None = None
    slot_level: int | None = Field(default=None, ge=1, le=9)
    also: str | None = Field(default=None, max_length=40)
    words: str = Field(default="", max_length=300)  # "improvise": what the player tries


AbilityName = Literal["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"]


class ReviveRequest(BaseModel):
    fallen_id: int
    caster_id: int


class StyleRequest(BaseModel):
    style: str = Field(min_length=1, max_length=40)


class FeatRequest(BaseModel):
    feat: str = Field(min_length=1, max_length=40)
    ability: str = Field(default="", max_length=20)


class SpellChoiceRequest(BaseModel):
    prepared: list[str] | None = Field(default=None, max_length=30)
    cantrips: list[str] | None = Field(default=None, max_length=10)
    book: list[str] | None = Field(default=None, max_length=60)
    arcana: list[str] | None = Field(default=None, max_length=4)


class ReactionRequest(BaseModel):
    spell: str = Field(min_length=1, max_length=40)
    on: bool = True


class CopyScrollRequest(BaseModel):
    spell: str = Field(min_length=1, max_length=40)


class LanguageRequest(BaseModel):
    language: str = Field(min_length=1, max_length=40)


class SkillPickRequest(BaseModel):
    skill: str = Field(min_length=1, max_length=40)
    expertise: bool = False


class PathChoiceRequest(BaseModel):
    """What a path leaves to choose: a Battle Master's maneuvers, a Hunter's prey."""

    choice: str = Field(min_length=1, max_length=40)
    picks: list[str] = Field(max_length=20)


class CastRequest(BaseModel):
    """A spell cast between fights, from the Magic list."""

    spell: str = Field(min_length=1, max_length=40)
    target_id: int | None = None
    ritual: bool = False
    slot_level: int | None = Field(default=None, ge=1, le=9)
    choice: str = Field(default="", max_length=20)


class LetGoRequest(BaseModel):
    spell: str = Field(min_length=1, max_length=40)


class ClassActRequest(BaseModel):
    """A trade of a class's resources between fights: a slot into sorcery points."""

    act: str = Field(min_length=1, max_length=40)


class SubclassRequest(BaseModel):
    subclass: str = Field(min_length=1, max_length=40)


class AbilityIncreaseRequest(BaseModel):
    abilities: list[AbilityName] = Field(min_length=2, max_length=2)


class NotesRequest(BaseModel):
    text: str = Field(default="", max_length=10_000)


class TakeAliveRequest(BaseModel):
    on: bool


class SpokenOfRequest(BaseModel):
    word: Literal["he", "she", "they", ""] = ""


class AvoidRequest(BaseModel):
    text: str = Field(default="", max_length=500)


class PlotPullRequest(BaseModel):
    pull: Literal["loose", "normal", "firm"]


class StoryChoice(BaseModel):
    story: PositiveId


class RollResolveRequest(BaseModel):
    use_inspiration: bool = False
    manual_rolls: list[int] | None = Field(default=None, max_length=10)
    portent: int | None = Field(default=None, ge=1, le=20)


class RetellRequest(BaseModel):
    note: str = Field(default="", max_length=300)


class DropRequest(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    amount: int = Field(default=1, ge=1, le=100000)


class MarketRequest(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    quantity: int = Field(default=1, ge=1, le=50)


class OfferRequest(BaseModel):
    item: str = Field(min_length=1, max_length=400)


class TakeRequest(BaseModel):
    """Which of the treasure to take; all of it when nothing is named."""

    items: list[str] | None = Field(default=None, max_length=40)


class StakeRequest(BaseModel):
    venture: str = Field(max_length=40)
    gold: int = Field(ge=1, le=1_000_000)


class HoldingRequest(BaseModel):
    """Buy a business, sell it, give it a new name, or see to trouble there: with money, or in person."""

    holding: str = Field(max_length=40)
    what: Literal["buy", "sell", "mend", "visit", "rename"]
    name: str = Field(default="", max_length=60)


class PayBackRequest(BaseModel):
    """Whom to pay before they come for it: the number of the line on the books."""

    debt: int


class PostRequest(BaseModel):
    to: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=1400)


class LetterRequest(BaseModel):
    name: str = Field(max_length=60)
    answer: str = Field(max_length=20)


class GiveRequest(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    to: int
    amount: int = Field(default=1, ge=1, le=100000)


class OrdersRequest(BaseModel):
    orders: Literal["all_out", "hold_magic"]


class WieldRequest(BaseModel):
    item: str = Field(min_length=1, max_length=120)


class UseRequest(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    choice: str = Field(default="", max_length=60)


class AttuneRequest(BaseModel):
    item: str = Field(min_length=1, max_length=120)
    on: bool = True


class HealRequest(BaseModel):
    healer_id: int
    method: str = Field(min_length=1, max_length=40)  # field_healing.METHODS says which
    target_id: int


class ForgetPerson(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class FactsEdit(BaseModel):
    add: str = Field(default="", max_length=160)
    remove: str = Field(default="", max_length=200)
    pin: str = Field(default="", max_length=200)
    unpin: str = Field(default="", max_length=200)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=400)


class DowntimeRequest(BaseModel):
    activity: Literal["work", "brew", "carouse", "research", "wait"]
    days: int = Field(default=1, ge=1, le=28)
    topic: str = Field(default="", max_length=120)


class CraftRequest(BaseModel):
    """One thing at a time: make an item, go on with the last one, take lessons, or name a trade."""

    do: Literal["make", "go_on", "learn", "pick"]
    item: str = Field(default="", max_length=80)
    count: int = Field(default=1, ge=1, le=20)
    trade: str = Field(default="", max_length=20)
    weeks: int = Field(default=1, ge=1, le=4)


class JobRequest(BaseModel):
    job: str = Field(max_length=40)


class FoundBastionRequest(BaseModel):
    name: str = Field(min_length=3, max_length=60)
    kind: str = Field(max_length=20)
    rooms: list[str] = Field(default_factory=list, max_length=6)


class BastionOrderRequest(BaseModel):
    room: str = Field(max_length=40)
    choice: str = Field(max_length=80)
    topic: str = Field(default="", max_length=120)


class BastionRoomRequest(BaseModel):
    room: str = Field(max_length=40)
    instead_of: str = Field(default="", max_length=40)


class BastionBuildRequest(BaseModel):
    what: str = Field(max_length=40)
    size: str = Field(default="roomy", max_length=10)


class BastionAnswerRequest(BaseModel):
    choice: str = Field(max_length=20)


class RestRequest(BaseModel):
    kind: Literal["short", "long"]
    hit_dice: int = Field(default=1, ge=0, le=5)


class CampaignOut(ORMModel):
    id: int
    title: str
    setting: str
    tone: str
    milestone_points: int
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class CampaignSummaryOut(CampaignOut):
    current_location: str
    last_activity_at: datetime


class CharacterOut(ORMModel):
    id: int
    campaign_id: int
    name: str
    ancestry: str
    character_class: str
    backstory: str
    inventory_json: str
    role: Literal["protagonist", "companion"]
    level: int
    strength: int
    dexterity: int
    constitution: int
    intelligence: int
    wisdom: int
    charisma: int
    max_hp: int
    current_hp: int
    armor_class: int
    speed: int
    skills_json: str
    saves_json: str
    spells_json: str
    resources_json: str
    conditions_json: str


class HeroOut(ORMModel):
    id: int
    name: str
    ancestry: str
    character_class: str
    backstory: str
    inventory_json: str
    level: int
    strength: int
    dexterity: int
    constitution: int
    intelligence: int
    wisdom: int
    charisma: int
    max_hp: int
    armor_class: int
    speed: int
    skills_json: str
    saves_json: str
    spells_json: str
    resources_json: str
    created_at: datetime
    updated_at: datetime


class StoryHitOut(BaseModel):
    turn_id: int
    turn_number: int
    speaker: str
    snippet: str


class TurnOut(ORMModel):
    id: int
    campaign_id: int
    speaker: str
    content: str
    created_at: datetime


class WorldStateOut(ORMModel):
    id: int
    campaign_id: int
    current_location: str
    active_objective: str
    scene_summary: str
    choices_json: str
    facts_json: str
    npcs_json: str
    updated_at: datetime


class PendingRollOut(BaseModel):
    id: int
    campaign_id: int
    action_text: str
    formula: str
    ability: str
    skill: str | None
    dc: int
    reason: str
    narration: str
    status: Literal["pending", "resolving", "resolved", "cancelled", "failed"]
    helped_by: str = ""
    hindered_by: str = ""
    boosts: list[str] = []


class DiceRollOut(BaseModel):
    id: int
    pending_roll_id: int | None
    formula: str
    rolls: list[int]
    modifier: int
    total: int
    dc: int | None
    outcome: str
    reason: str


class RecoverableOperationOut(BaseModel):
    kind: Literal["action", "roll_resolution", "combat_action"]
    idempotency_key: str
    action_text: str
    error: str
    pending_roll: PendingRollOut | None
    dice_roll: DiceRollOut | None


class CampaignOpeningOut(BaseModel):
    status: Literal["needed", "processing", "failed", "complete"]
    idempotency_key: str | None
    error: str | None
    retryable: bool


class TurnPageOut(BaseModel):
    has_more: bool
    next_cursor: str | None
    limit: int


class FallenHeroOut(ORMModel):
    name: str
    ancestry: str
    character_class: str
    level: int
    role: str
    cause: str
    place: str
    died_at: datetime


class SuccessorIn(BaseModel):
    hero_id: int = Field(ge=1)


class CampaignDetailOut(BaseModel):
    campaign: CampaignOut
    characters: list[CharacterOut]
    turns: list[TurnOut]
    world_state: WorldStateOut
    choices: list[str]
    pending_roll: PendingRollOut | None
    recoverable_operation: RecoverableOperationOut | None
    opening: CampaignOpeningOut
    encounter: dict[str, object] | None
    quests: list[dict[str, object]]
    turn_page: TurnPageOut
    last_roll: DiceRollOut | None
    fallen: list[FallenHeroOut] = []
    needs_successor: bool = False
    npcs: list[dict[str, str]] = []
    map: dict[str, object] = {}
    chronicle: list[str] = []
    tally: dict[str, int] = {}
    deeds: list[dict[str, object]] = []
    dice_log: dict[str, object] = {}
    foes_at_large: list[str] = []
    factions: list[dict[str, Any]] = []
    safe_place: bool = False
    can_downtime: bool = False
    in_the_wild: bool = False
    shop: dict[str, str] | None = None
    bastion: dict[str, object] | None = None
    jobs: dict[str, object] = {}
    ending: dict[str, bool] = {}
    delve: dict[str, object] | None = None
    evening: dict[str, Any] = {}
    charts: list[dict[str, Any]] = []
    nemesis: dict[str, Any] | None = None
    spirit: dict[str, Any] | None = None
    bonds: list[dict[str, Any]] = []
    chase: dict[str, Any] | None = None
    ship: dict[str, Any] | None = None
    journey: dict[str, Any] | None = None
    hunt: dict[str, Any] | None = None
    realm: dict[str, Any] | None = None
    worlds: dict[str, Any] | None = None
    crime: dict[str, Any] | None = None
    offers: list[dict[str, object]] = []
    feats: dict[str, Any] = {}
    find: dict[str, Any] | None = None
    stands: str = ""  # why the last move can't be taken back; empty when it can
    mysteries: list[dict[str, object]] = []
    fortune: dict[str, object] = {}
    rations: int = 0
    foraged_today: bool = False
    table_talk: list[dict[str, Any]] = []
    pinned_facts: list[str] = []
    portraits: dict[str, int] = {}
    wanted_more: str = ""
    hero_goal: str = ""
    one_life: dict[str, Any] = {}
    inner: dict[str, Any] = {}  # the voices in the hero's head, and what one of them has just said
    spoken_of: str = ""
    quests_aside: list[int] = []
    town: dict[str, Any] | None = None
    rumours: list[str] = []
    features: dict[str, list[str]] = {}
    armor: dict[str, str] = {}
    untrained_weapons: dict[str, list[str]] = {}
    magic_ac: dict[str, int] = {}
    magic: dict[str, dict[str, object]] = {}
    feat_choices: dict[str, dict[str, object]] = {}
    paths: dict[str, dict[str, object]] = {}
    classes: dict[str, dict[str, object]] = {}
    folk: dict[str, dict[str, object]] = {}
    story_magic: dict[str, list[dict[str, object]]] = {}
    magic_at_work: list[dict[str, str]] = []
    spellcasting: dict[str, dict[str, object]] = {}
    skill_sheets: dict[str, dict[str, object]] = {}
    languages: dict[str, dict[str, object]] = {}
    foes_faced: list[dict[str, object]] = []
    news: dict[str, Any] | None = None  # the town's own sheet
    post: dict[str, Any] = {}  # what has come, what's on its way, and whom one can write to
    papers: list[dict[str, Any]] = []  # letters, signs and pages that the hero has read
    adventure: dict[str, Any] | None = None
    clock: dict[str, object] = {}
    avoid: str = ""
    notes: str = ""


class LoreDocumentOut(ORMModel):
    id: int
    filename: str
    status: Literal["queued", "indexing", "ready", "error", "deleting"]
    chunks: int
    size_bytes: int
    page_count: int
    attempts: int
    embed_model: str
    created_at: datetime
    updated_at: datetime
    error: str | None
    progress_done: int | None = None
    progress_total: int | None = None
    reading_scans: bool = False
    adventure_status: str | None = None
    adventure_done: int = 0
    adventure_total: int = 0


class HealthComponent(BaseModel):
    status: Literal["ok", "degraded", "error"]
    detail: str | None = None


class WorkerHealthOut(HealthComponent):
    running: bool
    active_document_id: int | None
    queued_count: int


class ModelRuntimeComponent(BaseModel):
    status: Literal["unverified", "healthy", "failed"]
    detail: str | None = None
    updated_at: datetime | None = None


class ModelRuntimeOut(BaseModel):
    narrator: ModelRuntimeComponent
    utility: ModelRuntimeComponent
    embeddings: ModelRuntimeComponent


class ProviderInfo(BaseModel):
    name: str
    label: str
    remote: bool
    embedding_label: str | None
    embedding_remote: bool


class HealthOut(BaseModel):
    status: Literal["ok", "degraded", "error"]
    database: HealthComponent
    filesystem: HealthComponent
    worker: WorkerHealthOut
    connection: HealthComponent
    provider: ProviderInfo
    model_runtime: ModelRuntimeOut
    chat_model: str
    utility_model: str
    embed_model: str
    request_max_chars: int
    gpu_share: dict[str, int] = {}


class ModelOptionOut(BaseModel):
    name: str
    capabilities: list[str]


class ModelSettingsUpdate(BaseModel):
    chat_model: str
    utility_model: str
    embed_model: str
    narration_style: Literal["focused", "balanced", "cinematic"]
    confirm_lore_reindex: bool = False

    @field_validator("chat_model", "utility_model", "embed_model")
    @classmethod
    def valid_model(cls, value: str) -> str:
        return model_id(value) if value.strip() else ""


class ModelSettingsOut(BaseModel):
    chat_model: str
    utility_model: str
    embed_model: str
    narration_style: Literal["focused", "balanced", "cinematic"]
    provider: ProviderInfo
    models: list[ModelOptionOut]
    embedding_models: list[ModelOptionOut]
    discovery_error: str | None = None
    model_runtime: ModelRuntimeOut
    lore_document_count: int
    reindex_queued: int = 0
