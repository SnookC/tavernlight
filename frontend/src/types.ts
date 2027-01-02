import type { MagicCard } from "./features/play/MagicItems";

export type Campaign = {
  id: number;
  title: string;
  setting: string;
  tone: string;
  milestone_points: number;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  current_location?: string;
  last_activity_at?: string;
};

export type Character = {
  id: number;
  campaign_id: number;
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory_json: string;
  role: "protagonist" | "companion";
  level: number;
  strength: number;
  dexterity: number;
  constitution: number;
  intelligence: number;
  wisdom: number;
  charisma: number;
  max_hp: number;
  current_hp: number;
  armor_class: number;
  speed: number;
  skills_json: string;
  saves_json: string;
  spells_json: string;
  resources_json: string;
  conditions_json: string;
};

export type Hero = {
  id: number;
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory_json: string;
  level: number;
  strength: number;
  dexterity: number;
  constitution: number;
  intelligence: number;
  wisdom: number;
  charisma: number;
  max_hp: number;
  armor_class: number;
  speed: number;
  skills_json: string;
  saves_json: string;
  spells_json: string;
  resources_json: string;
  created_at: string;
  updated_at: string;
};

export type Turn = {
  id: number;
  campaign_id: number;
  speaker: "System" | "Player" | "DM" | "Roll";
  content: string;
  created_at: string;
};

export type WorldState = {
  id: number;
  campaign_id: number;
  current_location: string;
  active_objective: string;
  scene_summary: string;
  choices_json: string;
  facts_json: string;
  npcs_json: string;
  updated_at: string;
};

export type PendingRoll = {
  id: number;
  campaign_id: number;
  action_text: string;
  formula: string;
  ability: string;
  skill: string | null;
  dc: number;
  reason: string;
  narration: string;
  status: "pending" | "resolving" | "resolved" | "cancelled" | "failed";
  helped_by?: string;
  hindered_by?: string;
  /** Dice the party's magic adds: "Guidance: +1d4". */
  boosts?: string[];
};

export type TurnPage = {
  has_more: boolean;
  next_cursor: string | null;
  limit: number;
};

export type CampaignDetail = {
  campaign: Campaign;
  characters: Character[];
  turns: Turn[];
  world_state: WorldState;
  choices: string[];
  pending_roll: PendingRoll | null;
  recoverable_operation: RecoverableOperation | null;
  opening: CampaignOpening;
  encounter: Encounter | null;
  quests: Quest[];
  turn_page: TurnPage;
  last_roll: RollResult | null;
  fallen?: FallenHero[];
  needs_successor?: boolean;
  npcs?: NpcFeeling[];
  map?: TravelMapData;
  chronicle?: string[];
  tally?: Tally;
  deeds?: Deed[];
  dice_log?: DiceLog;
  foes_at_large?: string[];
  factions?: Faction[];
  safe_place?: boolean;
  /** Somewhere days can be spent: a safe place, or in town among traders. */
  can_downtime?: boolean;
  in_the_wild?: boolean;
  /** The shop, market, inn or trader the party is with: the Market button shows only then. */
  shop?: { name: string; label: string } | null;
  /** The hero's own bastion, or that they could found one; missing before level 5. */
  bastion?: BastionCard | null;
  jobs?: JobsView;
  /** Whether the tale has gone on long enough to end, and whether its last page is written. */
  ending?: { ready?: boolean; ended?: boolean };
  /** What people here have offered for things in the pack. */
  offers?: Offer[];
  find?: Find | null;
  fortune?: Fortune;
  /** Why the last move can't be taken back; empty when it can. */
  stands?: string;
  /** Quests with something to find out: the clues so far, and the truth once it's over. */
  mysteries?: QuestMystery[];
  rations?: number;
  foraged_today?: boolean;
  table_talk?: TableTalk[];
  pinned_facts?: string[];
  portraits?: Record<string, number>;
  features?: Record<string, string[]>;
  skill_sheets?: Record<string, { bonuses: Record<string, number>; expertise: string[] }>;
  /** The dungeon that is being explored, or the ones that people speak of. */
  delve?: { places: OldPlace[]; map: DelveMapView | null } | null;
  /** What there is to do in town: a feast, the dice table, the fighting pit. */
  evening?: Evening;
  /** Treasure maps in the pack. */
  charts?: Chart[];
  /** Somebody who got away, and holds a grudge. */
  nemesis?: Nemesis | null;
  spirit?: Spirit | null;
  bonds?: Bond[];
  chase?: Chase | null;
  ship?: Ship | ShipYard | null;
  crime?: Crime | null;
  journey?: Journey | null;
  hunt?: Hunting | null;
  realm?: RealmHolding | null;
  worlds?: Elsewhere | null;
  /** What each hero speaks and reads, and the languages still to be chosen. */
  languages?: Record<string, { known: string[]; left: number; from: string[] }>;
  foes_faced?: FoeFaced[];
  post?: Post;
  news?: News | null;
  /** Letters, signs and pages that the hero has read, newest first. */
  papers?: import("./lib/papers").WrittenThing[];
  adventure?: {
    book: string;
    pull: PlotPull;
    /** Only for a ready-made adventure: its number and how far along you are. */
    story?: number;
    part?: number;
    parts?: number;
    finished?: boolean;
    /** The idea that leads into the next chapter, as long as the hero hasn't come to it. */
    onward?: string;
  } | null;
  clock?: { day: number; time: string; weather?: string };
  avoid?: string;
  wanted_more?: string;
  hero_goal?: string;
  inner?: InnerVoices;
  one_life?: { vowed: boolean; may: boolean; days: number };
  /** He, she or they, once the player has said. */
  spoken_of?: SpokenOf | "";
  /** Quests that went quiet: closed, but not failed. */
  quests_aside?: number[];
  town?: TownSheet | null;
  rumours?: string[];
  armor?: Record<string, string>;
  untrained_weapons?: Record<string, string[]>;
  magic_ac?: Record<string, number>;
  magic?: Record<string, MagicCard>;
  feat_choices?: Record<string, FeatChoices>;
  paths?: Record<string, HeroPath>;
  /** Spells each hero can cast outside a fight, and what the party has going. */
  story_magic?: Record<string, StorySpell[]>;
  magic_at_work?: MagicAtWork[];
  /** What each hero's class gives, in the same shape as the path. */
  classes?: Record<string, HeroPath>;
  /** What each hero was born with. */
  folk?: Record<string, HeroPath>;
  feats?: Record<string, HeroPath>;
  spellcasting?: Record<string, SpellCard>;
  notes?: string;
};

export type PlotPull = "loose" | "normal" | "firm";

/** One thing on the town's sheet. */
export type TownPlace = {
  key: string; name: string; kind: string; quarter: string; what: string; keeper: string;
  busy: boolean; shut: boolean; here: boolean; new: boolean; mine: boolean; trouble: string; notes: string[];
  /** The Journal panel that has more about it, and what the button says. */
  panel: string; opens: string; say: string;
};
export type TownSheet = {
  name: string; size: "village" | "town" | "city"; water: "" | "river" | "sea"; seed: number; hour: string; in_town: boolean; places: TownPlace[];
};

export type TravelMapData = {
  places: { name: string; visits: number; current: boolean }[];
  routes: [number, number][];
};

export type TableTalk = {
  question: string;
  answer: string;
  /** The rules that the question was about, as they stand. */
  rules?: { title: string; text: string }[];
};

export type Faction = {
  name: string;
  attitude: string;
  notes: string[];
};

export type NpcFeeling = {
  name: string;
  attitude: "hostile" | "wary" | "neutral" | "friendly" | "loyal";
  note: string;
};

export type FallenHero = {
  name: string;
  ancestry: string;
  character_class: string;
  level: number;
  role: string;
  cause: string;
  place: string;
  died_at: string;
};

export type CampaignOpening = {
  status: "needed" | "processing" | "failed" | "complete";
  idempotency_key: string | null;
  error: string | null;
  retryable: boolean;
};

export type LoreDocument = {
  id: number;
  filename: string;
  status: "queued" | "indexing" | "ready" | "error" | "deleting";
  chunks: number;
  size_bytes: number;
  page_count: number;
  attempts: number;
  embed_model: string;
  created_at: string;
  updated_at: string;
  error: string | null;
  progress_done?: number | null;
  progress_total?: number | null;
  reading_scans?: boolean;
  adventure_status?: "waiting" | "building" | "ready" | null;
  adventure_done?: number;
  adventure_total?: number;
};

export type HealthComponent = {
  status: "ok" | "degraded" | "error";
  detail: string | null;
};

export type WorkerStatus = HealthComponent & {
  running: boolean;
  active_document_id: number | null;
  queued_count: number;
};

export type Health = {
  status: "ok" | "degraded" | "error";
  database: HealthComponent;
  filesystem: HealthComponent;
  worker: WorkerStatus;
  connection: HealthComponent;
  provider: ProviderInfo;
  model_runtime: {
    narrator: ModelRuntimeComponent;
    utility: ModelRuntimeComponent;
    embeddings: ModelRuntimeComponent;
  };
  chat_model: string;
  utility_model: string;
  embed_model: string;
  request_max_chars: number;
  gpu_share?: Record<string, number>;
};

export type InnerVoices = {
  mine: string[]; most: number; all: { key: string; name: string; told: string }[];
  now: { voice: string; name: string; line: string; move: string; earns: boolean } | null;
};
/** Two storytellers on the same scenes: what can be counted. */
export type RehearsalAudition = {
  model: string; beside: string; when: string; scenes: number; bad: number; bad_beside: number;
  words: number; words_beside: number; seconds: number; seconds_beside: number; verdict: string;
  wrong: [string, number, number][];
};
export type RehearsalView = {
  running: boolean; doing: string; began: string; ended: string; minutes: number; left: number;
  evenings: number; turns: number; scenes: number; wrong: [string, number][]; jobs?: number; jobs_taken?: number;
  learned: string[]; tried: string[]; unlearned: string[];
  findings: { what: string; where: string; times: number }[]; log: string[];
  last: { began: string; ended: string; evenings: number; turns: number; learned: string[]; findings: number } | null;
  lessons: { number: number; kind: string; name: string; text: string; before: number; after: number; of: number; numbers?: string; on: boolean; own: boolean; proved?: boolean }[];
  yours: { scenes: number; wrong: [string, number][] };
  pairs?: ScenePair[];
  stories?: RehearsalStory[];
  judged?: { way: string; changed: number; plain: number; same: number }[];
  /** Another storyteller who is being listened to right now. */
  audition?: string;
  auditions?: RehearsalAudition[];
  revealed?: { number: number; changed: "a" | "b"; way: string; taken: string[] };
};
export type RehearsalStory = { number: number; title: string; hero: string; by: string; moves: number };
export type PlayedEvening = RehearsalStory & { lines: { who: "gm" | "player" | "roll" | "note"; text: string }[]; end?: string };
export type ScenePair = { number: number; action: string; a: string; b: string };
export type StorytellerChoice = {
  key: string; name: string; model: string; told: string; best: boolean; here: boolean;
  bring: number; warning: string; fits: boolean;
};
export type StorytellerView = {
  state: "ready" | "elsewhere" | "asleep" | "missing" | "none" | "coming" | "failed";
  own: boolean; theirs?: boolean; can_bring: boolean; card: { name: string; gigabytes: number } | null; free: number;
  model: string; failed: string; note: string;
  coming: { choice: string; step: string; told: string; done: number; total: number; left: number | null } | null;
  choices: StorytellerChoice[];
};

export type ModelRuntimeComponent = {
  status: "unverified" | "healthy" | "failed";
  detail: string | null;
  updated_at: string | null;
};

export type ModelOption = { name: string; capabilities: string[] };
export type ProviderInfo = {
  name: string;
  label: string;
  remote: boolean;
  embedding_label: string | null;
  embedding_remote: boolean;
};

export type ModelSettings = {
  chat_model: string;
  utility_model: string;
  embed_model: string;
  narration_style: "focused" | "balanced" | "cinematic";
  provider: ProviderInfo;
  models: ModelOption[];
  embedding_models: ModelOption[];
  discovery_error: string | null;
  model_runtime: Health["model_runtime"];
  lore_document_count: number;
  reindex_queued: number;
};

/** A background of the player's own making. */
export type OwnPast = { name: string; abilities: string[]; skills: string[]; feat: string; tool: string };

export type SpokenOf = "he" | "she" | "they";

export type HeroPayload = {
  spoken_of?: SpokenOf;
  /** With background "own". */
  own_background?: OwnPast;
  /** An elf's, tiefling's, gnome's, dragonborn's or goliath's lineage. */
  lineage?: string;
  /** Where the background's points go on a new hero. */
  raise_two?: string;
  raise_one?: string;
  raise_even?: boolean;
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory: string[];
  background?: string;
  strength?: number;
  dexterity?: number;
  constitution?: number;
  intelligence?: number;
  wisdom?: number;
  charisma?: number;
};

export type CampaignPayload = {
  title: string;
  setting: string;
  tone: string;
  protagonist_id: number;
  companion_ids: number[];
  lore_document_ids: number[];
  adventure_document_id?: number | null;
  /** A ready-made adventure, by its number. */
  adventure_story?: number | null;
  /** The level the party begins at. */
  start_level?: number;
};

/** A ready-made adventure as the shelf shows it. */
export type ReadyStory = {
  number: number;
  title: string;
  tone: string;
  setting: string;
  kind: string;
  level: number;
  blurb: string;
  parts: number;
  finished: boolean;
  /** What somebody feels like tonight: "Funny", "Spooky". */
  moods?: string[];
};

export type ChoiceUpdate = {
  choices: string[];
  location: string;
  objective: string;
  summary: string;
};

export type RollResult = {
  id: number;
  pending_roll_id: number | null;
  formula: string;
  rolls: number[];
  modifier: number;
  total: number;
  dc: number | null;
  outcome: string;
  reason: string;
};

export type RecoverableOperation = {
  kind: "action" | "roll_resolution" | "combat_action";
  idempotency_key: string;
  action_text: string;
  error: string;
  pending_roll: PendingRoll | null;
  dice_roll: RollResult | null;
};

export type StreamPhase =
  | "checking_action"
  | "dm_streaming"
  | "utility_analyzing";

export type StreamDone = {
  status: "complete" | "roll_required" | "failed";
  authoritative_refresh: boolean;
};

export type StreamError = {
  code: string;
  message: string;
  retryable: boolean;
  detail?: string | null;
  dice_result_saved?: boolean;
};

export type StreamEventData = {
  stream_started: {
    operation: "action" | "roll_resolution" | "combat_action" | "campaign_opening";
    operation_id: number;
    idempotency_key: string;
    replayed: boolean;
  };
  phase: { status: StreamPhase };
  narration: { content: string };
  narration_delta: { content: string };
  narration_replace: { content: string };
  roll_required: PendingRoll;
  roll_result: RollResult;
  choices_updated: ChoiceUpdate;
  encounter_started: Encounter;
  encounter_updated: Encounter;
  combat_log: { events: string[] };
  party_recovered: { message: string };
  replay: { status: "complete" };
  error: StreamError;
  done: StreamDone;
};

export type Combatant = {
  id: number;
  character_id: number | null;
  name: string;
  side: "party" | "enemy";
  lane: "front" | "back";
  initiative: number;
  max_hp: number;
  current_hp: number;
  armor_class: number;
  conditions: string[];
  death_successes: number;
  death_failures: number;
  defeated: boolean;
  concentrating?: string | null;
  /** What became of a foe who is out of the fight, when it isn't dead: "knocked out", "fled", "surrendered". */
  fate?: string;
  /** A foe's kind of monster ("dire_wolf"), for its picture on the battle map. */
  kind?: string | null;
};

export type CombatActionOption = {
  id: string;
  label: string;
  requires_target: boolean;
  target_type: "enemy" | "ally" | "self" | "party" | "none";
  description: string;
  resource: string | null;
  slot_levels?: number[];
  /** Improved Cunning Strike: second effects that can go with this one. */
  also?: { id: string; label: string }[];
  /** Spells have their own part of the fight panel. Level 0 is a cantrip. */
  group?: "spells" | "path" | "tactics";
  spell_level?: number;
  bonus?: boolean;
  edge?: string;
  /** What tilts this attack, by foe, when they differ. */
  edges?: Record<string, string>;
  /** Set when the action works only on some foes (Hold Person on people): their ids. */
  only_targets?: number[];
};

export type Encounter = {
  id: number;
  name: string;
  status: "active" | "victory" | "defeat" | "fled";
  /** What is at stake, when the fight is a bout in the pit. */
  bout?: { name: string; rung: number; bet: number; purse: number; pays: number; won: boolean | null } | null;
  round_number: number;
  current_combatant_id: number | null;
  protagonist_combatant_id: number | null;
  legal_actions: CombatActionOption[];
  recent_events: string[];
  combatants: Combatant[];
  summary?: FightSummary | null;
  danger?: "Easy" | "Fair" | "Hard" | "Deadly";
  /** Whether the player takes the companions' turns too, and who's being played just now. */
  by_hand?: { on: boolean; can: boolean; hero: string; playing: string };
  /** The party's melee blows knock out instead of killing. */
  take_alive?: boolean;
  log?: string[];
  /** The hero has made another move since this fight ended. */
  moved_on?: boolean;
};

export type FightSummary = {
  rounds: number;
  damage: { name: string; dealt: number }[];
  crits: number;
  found: string[];
};

/** An old place as far as the hero has explored it (backend: game/delves). */
export type DelveRoom = { id: number; x: number; y: number; name: string; seen: boolean; here: boolean; heart: boolean; dangerous: boolean; way_in: boolean };
export type DelveExit = { side: "north" | "east" | "south" | "west"; look: string; to: string; shut: string; say: string };
export type Nemesis = {
  name: string; first: string; kind: string; why: string; ended: "" | "slain" | "captured" | "truce";
  learned: string[]; men: number; met: number; story: { day: number; text: string }[];
  hideout: string; at_the_door: boolean; can_ask: boolean; say: string; settled: { name: string; how: string }[];
  price?: number; listens?: boolean;
};
export type NemesisMove = "ask" | "call_out" | "pay" | "sorry";
/** A weapon with a mind of its own. */
export type Spirit = {
  name: string; weapon: string; plus: number; wants: string; likes: string[]; hates: string[]; voice: string; manner: string; mood: string; sulks: boolean;
  points: number; next: number; story: { day: number; text: string }[]; talk: { you: string; it: string }[];
};
/** In somebody else's house, in front of the watch, or in front of a judge. */
export type FarPlace = { key: string; name: string; land: string; miles: number; about: string; talk: string; x: number; y: number; been: boolean; won: boolean };
export type Pace = { key: "slow" | "normal" | "fast"; name: string; miles: number; note: string; can: boolean };
export type Journey = {
  trip: { to: string; name: string; land: string; back: boolean; miles: number; left: number; days: number; guide: boolean; log: string[]; home: string; way: number; paces: Pace[];
    event: { title: string; told: string; choices: { label: string; how: string }[] } | null } | null;
  at: { key: string; name: string; land: string; look: string; miles: number; open: boolean; won: boolean; rites: { label: string; how: string; can: boolean }[] } | null;
  places: FarPlace[]; why: string; rations: number; mouths: number; gold: number;
};
/** The other worlds: which door is open, where the hero has been, and what's going on there now. */
export type WorldVisit = {
  key: string; name: string; sky: string; law: string; stage: "scene" | "heart" | "shop" | "lost"; at: number; of: number; strands: number; marks: number; heavy: boolean; signed: number; sign: boolean;
  log: string[]; fight: boolean; title: string; told: string; ways: { label: string; how: string; can: boolean; sign: boolean }[];
};
export type Elsewhere = {
  visit: WorldVisit | null; doors: { key: string; name: string; door: string; sky: string; law: string; been: boolean }[]; been: { key: string; name: string; sky: string; times: number; won: string[] }[]; all: number; why: string; left?: number;
};
export type WorldMove = { do: "enter" | "choose" | "ask" | "buy" | "leave"; what?: string; way?: number; sign?: boolean };
/** A land of the hero's own, or the ones that can be had. */
export type LandOffer = { key: string; name: string; country: string; told: string; price: number; folk: number; villages: number; love: number; order: number; grain: number };
export type Realm = {
  key: string; name: string; country: string; seat: string; title: string; style: "he" | "she"; season: "spring" | "summer" | "autumn" | "winter"; folk: number; gold: number; week: number; tax: string;
  love: number; order: number; grain: number; mood: string; villages: { name: string; what: string; x: number; y: number }[]; taxes: { key: string; name: string; note: string }[];
  works: { key: string; name: string; does: string; price: number; weeks: number; stands: boolean }[]; building: { key: string; name: string; left: number; weeks: number } | null;
  next: { title: string; folk: number; works: number } | null; log: string[]; heard: number; fight: boolean; here: boolean;
  war?: War | null; neighbor?: string; peace?: number; may_march?: boolean;
  card: { title: string; who: string; told: string; crisis: boolean; ways: { label: string; how: string; can: boolean }[] } | null;
};
export type RealmHolding = { land: Realm | null; offers: LandOffer[]; purse: number };
export type RealmMove = { do: "take" | "answer" | "build" | "tax" | "gold" | "name" | "style" | "give_back" | "war"; what?: string; way?: number; gold?: number };
/** The neighbor, who'd like to have the land: a letter, four weeks, the day, and what came of it. */
export type War = {
  stage: "letter" | "ready" | "field" | "over"; foe: string; short: string; arms: string; color: string; why: string; letter: string; mine: boolean;
  men: number; foes: string; heart: number; theirs: number | null; craft: number; line: number; rout: number; won: number; round: number; rounds: number; weeks: number;
  has: string[]; log: string[]; result: "" | "won" | "duel" | "drawn" | "lost"; scene?: string; title: string; told: string; at: "left" | "middle" | "right" | "behind" | "front";
  ways: { label: string; how: string; can: boolean; why?: string }[];
  measures: { key: string; name: string; does: string; how: string; done: boolean; times: number; can: boolean; why: string }[]; fight: boolean;
};
/** A beast that has a name: on the board, or out there with the party after it. */
export type HuntNotice = { key: string; name: string; what: string; told: string; land: string; pay: number; match: "easy" | "fair" | "hard" | "beyond" };
export type HuntMove = { do: "take" | "ask" | "set_out" | "step" | "ready" | "fight" | "follow" | "finish" | "give_up"; what?: string };
export type HuntChoice = { do: HuntMove["do"]; what: string; label: string; how: string; can: boolean; note: string };
export type Hunt = HuntNotice & {
  ground: string; stage: "town" | "trail" | "ground" | "wounded" | "lair" | "won"; near: number; need: number; wary: number; days: number; left: number; log: string[];
  choices: HuntChoice[]; known: { key: string; title: string; text: string }[]; edge: string; rid: boolean; ready: { key: string; made: boolean; text: string }[]; fight: boolean;
};
export type Hunting = { hunt: Hunt | null; board: HuntNotice[]; wall: { name: string; trophy: string; how: string; day: number; days: number }[]; why: string; all: number; rations?: number; mouths?: number };
export type JourneyMove = { do: "set_out" | "on" | "choose" | "ask" | "back"; what?: string; way?: number };
export type Heist = {
  stage: "in" | "seen" | "court"; house: string; alarm: number; most: number; log: string[]; sack: string[]; zone: string; step: number; steps: number; told: string;
  ways: { label: string; how: string }[]; fine?: number; days?: number; can_pay?: boolean; talked?: boolean; tried?: boolean;
};
/** The other trade, in this town and this week. */
export type Crime = {
  job: Heist | null; heat: number; word: string; late: boolean; pocket: boolean; table: boolean; asked: boolean; dues: number; good: number; hot: string[]; hot_worth: number;
  marks: { key: string; name: string; owner: string; look: string; worth: number; known: string[]; can_case: boolean }[];
};
export type CrimeMove = { do: "case" | "crowd" | "in" | "try" | "leave" | "run" | "fight" | "yield" | "pay" | "serve" | "talk" | "slip" | "fence" | "table"; what?: string; way?: number };
/** Ships for sale, or the way to where they are. */
export type ShipYard = {
  owned: false; gold: number; say: string;
  for_sale: { key: string; name: string; price: number; miles: number; crew: number; wages: number; tons: number; hp: number; guns: number; pitch: string }[];
};
/** The hero's own ship: where she lies, what's in her, or how far she has got. */
export type Ship = {
  owned: true; name: string; hull: string; key: string; hp: number; max_hp: number; crew: number; mood: string; mate: string; about: string; hands: number;
  wages: number; tons: number; load: number; worth: number; gold: number; here: boolean; port: string; place: string; miles: number; say: string;
  cargo: { good: string; name: string; tons: number; paid: number }[];
  ports: { key: string; name: string; x: number; y: number; been: boolean; miles: number; days: number; cheap: string[]; dear: string[]; talk: string; look: string }[];
  repair: { points: number; gold: number; days: number } | null; leave: number;
  goods: { key: string; name: string; each: number; book: number; stock: number; wanted: number }[];
  voyage: null | {
    from: string; to: string; from_name: string; to_name: string; miles: number; left: number; days: number; log: string[]; fought: boolean;
    event: null | { title: string; told: string; choices: { label: string; how: string }[] };
  };
};
export type ShipMove = { do: "buy" | "sell" | "rename" | "repair" | "leave" | "load" | "unload" | "sail" | "on" | "choose"; what?: string; name?: string; count?: number; way?: number };
/** Somebody runs, and somebody runs after them. */
export type Chase = {
  stage: "offer" | "run"; mode: "hunter" | "quarry"; who: string; key: string; hero: string; klass: string; ground: "town" | "wild";
  gap: number; far: number; round: number; rounds: number; hp: number; max_hp: number; hurdle: string; log: string[];
  choices: { do: string; who: number; label: string; how: string }[];
};
/** Somebody who travels along: their loyalty, what they've told, and what they've asked for. */
export type Bond = {
  id: number; name: string; loyalty: number; most: number; mood: string; title: string; ended: "" | "good" | "poor";
  story: { day: number; text: string; said: boolean }[]; place: string; here: boolean; say: string; there: string;
  ways: { label: string; how: string }[];
};
/** An old map with a cross missing: landmarks, clues, and the holes dug so far. */
export type Chart = {
  item: string; place: string; here: boolean; say: string; size: number; left: number;
  marks: { kind: string; name: string; x: number; y: number }[]; clues: string[]; dug: [number, number][];
};
/** A device that keeps a chest shut, as far as it shows. Which of `shown` is there depends on its kind. */
export type PuzzleView = {
  kind: "riddle" | "levers" | "dials" | "scales" | "statues" | "floor";
  title: string; ask: string; chest: string; attempt: number;
  shown: {
    text?: string; signs?: string[]; stones?: number[]; goal?: number; statues?: string[]; verse?: string[]; sides?: string[];
    rows?: string[][]; words?: string[]; start?: boolean[]; dials?: number;
  };
  state: {
    now: unknown; said: string; left: number;
    past: { tried?: string | number[] | string[]; white?: number; grey?: number; said?: string; good?: number; sunk?: [number, number][] }[];
  };
  hint: string; can_hint: boolean; hint_skill: string; hint_dc: number; force_dc: number;
  /** Somebody in the room is awake, and wouldn't stand by. */
  watched?: boolean;
};
export type DelveMapView = {
  title: string; room: string; chest: string; won: boolean; out: boolean;
  puzzle?: PuzzleView | null;
  /** A word for what it looks and sounds like: "crypt", "sea cavern", "lava". */
  scene?: string;
  rooms: DelveRoom[]; ways: { a: number; b: number; shut: boolean; kind: string }[]; exits: DelveExit[];
};
export type OldPlace = { theme: string; title: string; size: string; length: string; rumour: string; begun: string; say: string };

/** One game of Bones as the player sees it: their hand, and what shows of the other one. */
export type BonesGame = {
  with: string; name: string; stake: number; mine: number[]; total: number;
  theirs: { count: number; showing: number; total: number | null; dice: number[] | null };
  can: string[]; log: string[]; result: { won: boolean; gold: number; text: string } | null;
};
export type BonesTable = {
  open: boolean; why: string; gold: number; stakes: number[]; net: number; games: number;
  /** What an exact 21 pays on top of the stake, in hundredths. */
  crown: number;
  players: { key: string; name: string; role: string; says: string; purse: number }[];
  game: BonesGame | null;
};
export type PitView = {
  open: boolean; why: string; champion: boolean; beaten: number; bets: number[];
  next: { rung: number; name: string; kind: string; line: string; purse: number; danger: string; pays: number; seconds: number; hurt: boolean } | null;
  board: { rung: number; name: string; state: "beaten" | "next" | "below" | "ahead" }[];
};
export type Contest = { title: string; skill: string; bonus: number; what: string; stages: string[] };
export type FeastView = {
  here: boolean; prize: number; next: { name: string; days: number };
  today: { name: string; kept: string; gift: string; keepsake: string; contests: Contest[] } | null;
  contest: {
    which: number; round: number; place: number | null; gold: number;
    mine: { how: string; points: number; shown: string }[];
    standing: { name: string; points: number; you: boolean }[];
  } | null;
};
export type Evening = { here: boolean; late: boolean; nudge: string; feast: FeastView; bones: BonesTable; pit: PitView };

export type Quest = {
  id: number;
  title: string;
  objective: string;
  status: "active" | "complete" | "failed";
  milestone_reward: number;
};

export type StreamEventName = keyof StreamEventData;

export type StreamEnvelope<T> = {
  protocol_version: 1;
  request_id: string;
  campaign_id: number;
  sequence: number;
  timestamp: string;
  data: T;
};

export type TypedStreamEvent<K extends StreamEventName = StreamEventName> =
  K extends StreamEventName
    ? { name: K; envelope: StreamEnvelope<StreamEventData[K]> }
    : never;

export interface StoryHit {
  turn_id: number;
  turn_number: number;
  speaker: string;
  snippet: string;
}

export interface DiceLogRoll {
  id: number;
  what: string;
  formula: string;
  faces: number[];
  natural: number | null;
  modifier: number;
  total: number;
  dc: number | null;
  outcome: "rolled" | "success" | "failure";
}

export interface DiceLog {
  rolls: DiceLogRoll[];
  d20_count: number;
  d20_average: number | null;
}

export interface Deed {
  id: string;
  title: string;
  how: string;
  earned: boolean;
}

export interface Tally {
  moves: number;
  fights_won: number;
  fights_fled: number;
  foes_defeated: number;
  natural_20s: number;
  natural_1s: number;
  gold_found: number;
  /** Coin in the party's packs plus gold tied up at the bastion. */
  fortune?: number;
}

export interface JobsView {
  /** Somewhere people hire. */
  in_town: boolean;
  /** As many jobs in hand as the hero may have. */
  full: boolean;
  offers: { key: string; title: string; who: string; role: string; pitch: string; pay: number; risk: string; haggled: boolean }[];
  /** `has`: what the job is about, when it's in the pack already. */
  taken: { title: string; who: string; pay: number; spot: string; has?: string }[];
  /** Done, but the one who pays doesn't know it yet. */
  owed?: { title: string; who: string; pay: number }[];
  /** Swords, scouts and healers for so much a day. */
  hands?: { key: string; name: string; character_class: string; ancestry: string; role: string; says: string; quirk: string; wage: number }[];
  hired?: { id: number; name: string; wage: number }[];
  party_full?: boolean;
}

export interface BastionCard {
  can_found: boolean;
  name?: string;
  kind?: string;
  place?: string;
  at_home?: boolean;
  /** Rooms with an order running, and rooms without one. */
  working?: number;
  idle?: number;
  next_day?: number;
  asks?: boolean;
  waiting?: number;
  free_rooms?: number;
}

export interface BastionChoice { key: string; label: string; cost: number; days: number; ask: string }

export interface BastionRoom {
  key: string;
  name: string;
  order: string;
  what: string;
  always: string;
  shut: number;
  doing: { label: string; due: number; topic: string } | null;
  choices: BastionChoice[];
}

export interface BastionView {
  note?: string;
  day: number;
  level: number;
  gold: number;
  slots: number;
  founded_at: number;
  kinds: string[];
  catalog: { key: string; name: string; level: number; order: string; what: string; always: string; why_not: string }[];
  plain_rooms: string[];
  sizes: Record<string, [number, number]>;
  walls_cost: [number, number];
  bastion: {
    name: string;
    kind: string;
    place: string;
    founded: number;
    at_home: boolean;
    week_ends: number;
    rooms: string[];
    works: { what: string; due: number }[];
    walls: boolean;
    defenders: number;
    beasts: number;
    lieutenants: number;
    armed: boolean;
    goods: number;
    horses: number;
    waiting: string[];
    vault: number;
    ask: { text: string; options: [string, string][] } | null;
    log: string[];
    can_swap: boolean;
    special: BastionRoom[];
  } | null;
}

export interface FoeFaced {
  name: string;
  met: number;
  defeated: number;
  fled: number;
  surrendered: number;
  known: string;
}

/** What waits to be chosen on the Party sheet: feats, skills and double proficiency. */
export interface PathChoiceGroup {
  key: string;
  label: string;
  note: string;
  count: number;
  options: { key: string; name: string; text: string }[];
  chosen: string[];
  /** Picks that can't be given up right now. */
  fixed: string[];
}
/** A hero's subclass, as the Party sheet shows it. */
export interface HeroPath {
  name: string;
  summary: string;
  features: { level: number; name: string; text: string; reached: boolean }[];
  pools: { name: string; left: number; most: number }[];
  /** What the day has brought: portents, an omen, how much of a ward is left. */
  notes?: string[];
  choices: PathChoiceGroup[];
  /** A class's trades between fights: a spell slot into sorcery points. */
  acts?: { key: string; label: string; note: string; group?: string }[];
}
/** A spell for the story. `now`: the game carries it out at once; otherwise it goes into the next move. */
export type StorySpell = {
  key: string; name: string; level: number; text: string; tags: string[]; cost: string;
  ready: boolean; ritual: boolean; now: boolean; who: string; choices: string[];
};
export type MagicAtWork = { key: string; name: string; caster: string; caster_id: string; on: string; ends: string; held: string };
export type FeatChoices = {
  feats: { key: string; name: string; summary: string; kind: string; abilities: string[] }[];
  origin: number;
  skill_picks: number;
  skills: string[];
  expertise_picks: number;
  expertise: string[];
};

/** A caster's magic on the Party sheet: what's ready, what could be, and what a change costs. */
export type SpellCard = {
  cantrips: string[];
  cantrip_limit: number;
  prepared: string[];
  prepared_limit: number;
  always: string[];
  arcana: string[];
  chosen: string[];
  changes: number;
  when: string;
  reactions: Record<string, boolean>;
  book: string[];
  book_size: number;
  book_chosen: string[];
  scrolls: { key: string; name: string; price: number }[];
  options: { key: string; name: string; level: number; text: string; tags: string[] }[];
};

/** Treasure found here and not taken yet. */
export interface Find { items: { item: string; name: string; note: string }[] }

export type Offer = { item: string; who: string; price: string; count: number; haggled: boolean };

export type QuestMystery = { title: string; clues: string[]; left: number; truth: string };

export type RichPerson = { name: string; who: string; worth: number };
/** Businesses: what the hero owns, and what's for sale here. */
export type Holdings = {
  weekly: number;
  owned: { key: string; title: string; who: string; price: number; weekly: number; trouble: string; mend: number; sells_for: number }[];
  for_sale: { key: string; title: string; who: string; role: string; pitch: string; price: number; weekly: number; can: boolean }[];
};
export type RichLetter = {
  name: string;
  says: string;
  /** Others waiting behind this one. */
  more: number;
  answers: { key: string; label: string; what: string; can: boolean }[];
};
/** What the party is worth, who is just above and below, and money at work. */
export type Fortune = {
  worth: number;
  rank: number;
  of: number;
  above: RichPerson[];
  below: RichPerson[];
  ventures: {
    in_town: boolean;
    most: number;
    full: boolean;
    offers: Venture[];
    /** What the hero's own boats could carry. */
    cargo?: (Venture & { most: number })[];
    running: { title: string; who: string; stake: number; due: number }[];
  };
  holdings?: Holdings;
  letter?: RichLetter | null;
  /** Everything the hero owes. */
  debt?: number;
  debts?: Debt[];
};

/** Somebody who has the hero's word, and wants their money or their goods by a certain day. */
export type Debt = { id: number; who: string; back: number; what: string; due: number; late: boolean; can: boolean };

/** Somebody with a plan, and no money. */
export type Venture = { key: string; title: string; who: string; role: string; pitch: string; risk: string; weeks: number };

/** The workbench: what can be made by hand, what is on it, and lessons in a trade. */
export type Bench = {
  trades: string[];
  to_pick: number;
  can_make: { item: string; takes: string; who: string; days: number; cost: string; makes: number; can: boolean; scroll: boolean }[];
  making: { item: string; count: number; left: number; days: number; who: string } | null;
  learning: { trade: string; left: number; name: string } | null;
  lessons: { trade: string; name: string; does: string; free: boolean; weeks: number }[];
  a_week: number;
};
export type BenchRequest = { do: "make" | "go_on" | "learn" | "pick"; item?: string; count?: number; trade?: string; weeks?: number };
export type BenchApi = {
  load: () => Promise<Bench>;
  pick: (trade: string) => Promise<Bench>;
  work: (request: BenchRequest) => Promise<void>;
};

/** A letter from somebody the hero has met. */
export type PostLetter = { id: number; title: string; from: string; text: string; signed: string; day: number; mine: string; new: boolean };
export type Post = {
  letters: PostLetter[];
  on_the_way: { to: string; day: number; text: string }[];
  people: { name: string; attitude: string }[];
  why_not: string;
  price: string;
};

/** A town's own sheet. */
type Story = { headline: string; text: string };
export type Sheet = {
  title: string; motto: string; issue: number; day: number; number: number;
  stories: Story[]; wanted: string[]; notices: string[]; letter: { text: string; signed: string }; advice: Story; weather: string;
};
export type News = { sale: { title: string; headline: string; price: string } | null; sheet: Sheet | null };
