import {
  Skull,
  Activity,
  AlertTriangle,
  Drama,
  BookOpen,
  BrainCircuit,
  Check,
  CheckCircle2,
  Dice5,
  LoaderCircle,
  MapPin,
  RefreshCw,
  ScrollText,
  Send,
  Shield,
  Sparkles,
  Sun,
  Square,
  Moon,
  Store,
  Users,
  X,
  NotebookPen,
  Heart,
  Ban
} from "lucide-react";
import { rollInWords } from "./odds";
import { BattleMap, type BattleScene } from "./BattleMap";
import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode, type RefObject } from "react";
import { Dialog } from "../../components/Dialog";
import { Drawer } from "../../components/Drawer";
import { revealedView } from "./reveal";
import { InventoryGrid } from "../../components/InventoryGrid";
import { GiveForm } from "./GiveForm";
import { NightDialog, type NightTally } from "./NightDialog";
import { RumoursPanel } from "./RumoursPanel";
import { DiceTray } from "../../components/DiceTray";
import { FallenPanel } from "../../components/FallenPanel";
import { RollResultCard } from "../../components/RollResultCard";
import type { BenchApi, HeroPath, CampaignDetail, PlotPull, Character, Combatant, Encounter, FallenHero, FeatChoices, Hero, PendingRoll, SpellCard, StoryHit, Turn, ShipMove, CrimeMove, JourneyMove, HuntMove, RealmMove, WorldMove, NemesisMove, Sheet } from "../../types";
import type { PlayState } from "./state";
import { checkTitle, isAutomaticRoll } from "../../lib/dice";
import { isForTheGm } from "../../lib/forTheGm";
import { edgeNote, luckPoints, portents } from "../../lib/luck";
import { milestoneLabel } from "../../lib/milestones";
import { RecapCard } from "../../components/RecapCard";
import { TravelMap } from "./TravelMap";
import { ChroniclePanel } from "./ChroniclePanel";
import { StorySearch } from "./StorySearch";
import { ClassIcon } from "../../components/ClassIcon";
import { TallyPanel } from "./TallyPanel";
import { DeedsPanel } from "./DeedsPanel";
import { DiceLogPanel } from "./DiceLogPanel";
import { MagicItems, type MagicCard } from "./MagicItems";
import { FightActions } from "./FightActions";
import { Languages, type LanguageSheet } from "./Languages";
import { PlayThemAll, TakeAlive } from "./TakeAlive";
import { DelveMap } from "./DelveMap";
import { OldPlaces } from "./OldPlaces";
import { PuzzleCard, type PuzzleMove } from "./PuzzleCard";
import { TreasureMaps } from "./TreasureMaps";
import { NemesisPanel } from "./NemesisPanel";
import { BondMoment, BondsPanel } from "./BondsPanel";
import { SpiritPanel } from "./SpiritPanel";
import { ChaseCard } from "./ChaseCard";
import { ShipPanel, VoyageCard } from "./ShipPanel";
import { CrimePanel, HeistCard } from "./CrimePanel";
import { JourneyPanel, RoadCard } from "./JourneyPanel";
import { HuntCard, HuntPanel } from "./HuntPanel";
import { PetitionCard, RealmPanel } from "./RealmPanel";
import { WarCard } from "./WarCard";
import { TownPanel } from "./TownPanel";
import { DoorPanel, WorldCard } from "./DoorPanel";
import { EveningNudge, EveningPanel, type EveningHandlers } from "./EveningPanel";
import { SpellBook, type SpellChoice } from "./SpellBook";
import { LevelChoices, type PickSkill, type TakeFeat } from "./FeatChoices";
import { WeaponPicker } from "./WeaponPicker";
import { ForageNudge, MarketNudge, RestNudge, WieldNudge } from "./RestNudge";
import { FoesPanel } from "./FoesPanel";
import { AcrossTheTable, type HeldQuestion } from "./AcrossTheTable";
import { AskGmPanel } from "./AskGmPanel";
import { Portrait } from "./Portrait";
import { API_BASE, patchJson } from "../../lib/api";
import { GmMemoryPanel } from "./GmMemoryPanel";

function ordersOf(raw: string): string {
  try {
    const parsed = JSON.parse(raw || "{}") as { orders?: unknown };
    return parsed.orders === "hold_magic" ? "hold_magic" : "all_out";
  } catch {
    return "all_out";
  }
}

function readFacts(raw: string | undefined): string[] {
  try {
    const parsed: unknown = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [];
  }
}
import { DowntimeDialog, type DowntimeActivity } from "./DowntimeDialog";
import { useDocks } from "../../lib/useDocks";
import { Dock } from "./Dock";
import { AdventureDialog } from "./AdventureDialog";
import { AdventureRow } from "./AdventureRow";
import { BusinessPanel, type BusinessAct } from "./BusinessPanel";
import { FortunePanel } from "./FortunePanel";
import { LetterCard } from "./LetterCard";
import { PapersPanel } from "./PapersPanel";
import { NewsPanel } from "./NewsSheet";
import { PostCard, PostPanel, type PostHandlers } from "./PostPanel";
import { StoryParagraph } from "../../components/Written";
import type { WrittenThing } from "../../lib/papers";
import { EndingPanel } from "./EndingPanel";
import { HiredHands } from "./HiredHands";
import { JobsPanel } from "./JobsPanel";
import { LooseEnds } from "./LooseEnds";
import { FindCard } from "./FindCard";
import { OffersCard } from "./OffersCard";
import { QuestClues, TruthsTold } from "./QuestClues";
import { gold, goldIn } from "../../lib/purse";
import { BastionPanel } from "./BastionPanel";
import type { BastionHandlers } from "./BastionDialog";
import { MagicDialog, type CastRequest, type Caster } from "./MagicDialog";
import { MarketDialog, type MarketView } from "./MarketDialog";
import { FightTips } from "./FightTips";

const LOOK_FOR_A_SHOP = "I look for a shop or a trader.";

export type MagicHandlers = {
  cast: (casterId: number, request: CastRequest) => Promise<string>;
  letGo: (casterId: number, spell: string) => Promise<void>;
};
export type MarketHandlers = {
  load: () => Promise<MarketView>;
  buy: (heroId: number, item: string, quantity: number) => Promise<string>;
  sell: (heroId: number, item: string, quantity: number) => Promise<string>;
  done: () => Promise<void>;
};
import { PatchUp, type HealOption } from "./PatchUp";
import { PathCard, PathsAhead } from "./PathCard";
import { InnerVoicesPanel, InnerWhisper } from "./InnerVoices";
import { MicButton, OutLoud } from "./OutLoud";
import { Storybook } from "./Storybook";
import { WaysButton } from "./WaysToPlay";
import { asDiary } from "../../lib/diary";
import { inAFight, sayable } from "../../lib/fightWords";
import { setAmbience } from "../../lib/ambience";
import type { WayKey } from "../../lib/ways";
import type { HearingControls } from "../../hooks/useHearing";
import type { VoiceControls } from "../../hooks/useVoice";
import type { WayControls } from "../../hooks/useWay";
import { SubclassChoice, pathName, type PathCatalog, type PathOption } from "./SubclassChoice";
import { SkillsList } from "./SkillsList";
import { ReviveOffer, type ReviveOption } from "../../components/ReviveOffer";
import { magicArmor } from "../../lib/inventory";
import { useAmbience } from "../../hooks/useAmbience";
import { actionName, readResources } from "../../lib/resources";
import { isHired } from "../../lib/veteran";
import { readActionIds, useActionHelp } from "../../lib/actionHelp";
import { conditionName, describeCondition, exhaustionLevel, readConditions } from "../../lib/conditions";
import { PanelTitle, showPanel, unfold } from "../../components/PanelTitle";
import { Told } from "../../components/Told";

/** Ancestry traits that give advantage on a saving throw (the backend names them as the helper). */

export function PlayScreen({
  detail,
  state,
  onSetAction,
  onSubmitAction,
  onSubmitCombatAction,
  onResolvePendingRoll,
  onGenerateOpening,
  onRetry,
  onCancel,
  onClearError,
  onLoadOlderTurns,
  onRest,
  onDowntime,
  bastion,
  jobs,
  offers,
  onTakeFind,
  onPutIn,
  riches,
  post,
  onBuyNews,
  evening,
  onDevice,
  onDig,
  onNemesis,
  onBond,
  onChase,
  onShip,
  onCrime,
  onJourney,
  onHunt,
  onRule,
  onDoor,
  onTalk,
  bench,
  market,
  magic,
  onSetPlotPull,
  onTakeUpStory,
  onTurnThePage,
  onSpendAbilityIncrease,
  onDownloadSheet,
  ending,
  onLoadHealing,
  onHeal,
  onLoadSubclasses,
  onPickSkill,
  onPickLanguage,
  onChooseSpells,
  onSetReaction,
  onCopyScroll,
  onTakeFeat,
  onLoadStyles,
  onChooseStyle,
  onWield,
  onAttune,
  onUseItem,
  onSetOrders,
  onGive,
  onDrop,
  onCallItANight,
  onListenRumours,
  onNewIdeas,
  onForage,
  onUploadPortrait,
  onRemovePortrait,
  onLoadRevive,
  onRevive,
  onChooseSubclass,
  onChoosePath,
  onClassAct,
  onSetAvoid,
  onSetWantedMore,
  onSetHeroGoal,
  onVow,
  onPlayAs,
  innerVoices,
  ways,
  hearing,
  voice,
  onSetSpokenOf,
  onTakeUpQuest,
  onNameTown,
  onSetNotes,
  onAskGm,
  onShowGuide,
  onClearAsked,
  onEditFacts,
  onAbandonQuest,
  onForgetPerson,
  onRetell,
  onTakeBack,
  onNewOpening,
  onSearchStory,
  holdDialogs = false,
  onCreateCampaign,
  onOpenParty,
  onOpenJournal,
  utilityDrawer,
  onCloseUtilityDrawer,
  mutationPending,
  maxActionChars,
  onOpenSettings,
  onDiceLanded,
  successor
}: {
  detail: CampaignDetail | null;
  state: PlayState;
  onSetAction: (value: string) => void;
  onSubmitAction: (content: string) => Promise<void>;
  onSubmitCombatAction: (encounterId: number, actionId: string, targetId: number | null,
    destinationLane?: "front" | "back" | null, slotLevel?: number | null, also?: string | null, words?: string) => Promise<void>;
  onResolvePendingRoll: (useInspiration?: boolean, manualRolls?: number[], portent?: number) => Promise<void>;
  onGenerateOpening: () => Promise<void>;
  onRetry: () => Promise<void>;
  onCancel: () => void;
  onClearError: () => void;
  onLoadOlderTurns: () => Promise<void>;
  onRest: (kind: "short" | "long", hitDice?: number) => Promise<void>;
  onSetPlotPull?: (pull: PlotPull) => Promise<void>;
  onTakeUpStory?: (story: number) => Promise<void>;
  onTurnThePage?: () => Promise<void>;
  onDowntime?: (activity: DowntimeActivity, days: number, topic: string) => Promise<void>;
  bastion?: BastionHandlers;
  jobs?: {
    take: (key: string) => Promise<string>; haggle: (key: string) => Promise<string>;
    hire: (key: string) => Promise<string>; letGo: (id: number) => Promise<string>;
  };
  onTakeFind?: (items: string[] | null) => Promise<string>;
  offers?: { accept: (item: string) => Promise<string>; haggle: (item: string) => Promise<string> };
  onPutIn?: (venture: string, gold: number) => Promise<string>;
  /** Businesses of the hero's own, and letters from the rich. */
  bench?: BenchApi;
  /** The feast, the dice table and the fighting pit. */
  evening?: EveningHandlers;
  /** A move on the device that keeps a chest shut in an old place. */
  onDevice?: (move: PuzzleMove) => Promise<string>;
  onDig?: (map: string, x: number, y: number) => Promise<string>;
  onNemesis?: (what: NemesisMove) => Promise<string>;
  onBond?: (who: number, way: number) => Promise<string>;
  onChase?: (move: string, who: number) => Promise<void>;
  onShip?: (move: ShipMove) => Promise<string>;
  onCrime?: (move: CrimeMove) => Promise<string>;
  onJourney?: (move: JourneyMove) => Promise<string>;
  onHunt?: (move: HuntMove) => Promise<string>;
  onRule?: (move: RealmMove) => Promise<string>;
  onDoor?: (move: WorldMove) => Promise<string>;
  onTalk?: (words: string) => Promise<string>;
  /** Letters to people the hero has met, and what they write back. */
  post?: PostHandlers;
  /** The town's own sheet, for two coppers. */
  onBuyNews?: () => Promise<Sheet>;
  riches?: { business: (what: BusinessAct, holding: string, name?: string) => Promise<string>; writeBack: (name: string, answer: string) => Promise<string>; payBack?: (debt: number) => Promise<string> };
  market?: MarketHandlers;
  magic?: MagicHandlers;
  onSpendAbilityIncrease?: (characterId: number, abilities: string[]) => Promise<void>;
  onDownloadSheet?: (characterId: number, name: string) => Promise<void>;
  /** The last page of the tale, and a hero kept for another. */
  ending?: { write: (wish: string) => Promise<string>; keep: (id: number) => Promise<string>; book?: () => Promise<void> };
  onLoadHealing?: () => Promise<HealOption[]>;
  onHeal?: (healerId: number, method: string, targetId: number) => Promise<string>;
  onLoadSubclasses?: () => Promise<PathCatalog>;
  onPickSkill?: PickSkill;
  onPickLanguage?: (characterId: number, language: string) => Promise<unknown>;
  onChooseSpells?: (characterId: number, choice: SpellChoice) => Promise<void>;
  onSetReaction?: (characterId: number, spell: string, on: boolean) => Promise<void>;
  onCopyScroll?: (characterId: number, spell: string) => Promise<void>;
  onTakeFeat?: TakeFeat;
  onLoadStyles?: () => Promise<PathOption[]>;
  onChooseStyle?: (characterId: number, style: string) => Promise<void>;
  onWield?: (characterId: number, item: string) => Promise<void>;
  onAttune?: (characterId: number, item: string, on: boolean) => Promise<void>;
  onUseItem?: (characterId: number, item: string, choice?: string) => Promise<void>;
  onSetOrders?: (characterId: number, orders: string) => Promise<void>;
  onGive?: (characterId: number, item: string, amount: number, to: number) => Promise<void>;
  onDrop?: (characterId: number, item: string, amount: number) => Promise<void>;
  onCallItANight?: () => Promise<NightTally | undefined>;
  onListenRumours?: () => Promise<void>;
  onNewIdeas?: () => Promise<void>;
  onForage?: () => Promise<void>;
  onUploadPortrait?: (characterId: number, file: File) => Promise<void>;
  onRemovePortrait?: (characterId: number) => Promise<void>;
  onLoadRevive?: () => Promise<ReviveOption[]>;
  onRevive?: (fallenId: number, casterId: number) => Promise<string>;
  onChooseSubclass?: (characterId: number, subclass: string) => Promise<void>;
  onChoosePath?: (characterId: number, choice: string, picks: string[]) => Promise<void>;
  onClassAct?: (characterId: number, act: string) => Promise<void>;
  onSetAvoid?: (text: string) => Promise<void>;
  onSetWantedMore?: (text: string) => Promise<void>;
  onSetHeroGoal?: (text: string) => Promise<void>;
  onVow?: () => Promise<void>;
  /** See through somebody else's eyes from now on. */
  onPlayAs?: (characterId: number) => Promise<void>;
  ways?: WayControls;
  hearing?: HearingControls;
  voice?: VoiceControls;
  innerVoices?: { choose: (voices: string[]) => Promise<void>; answer: (giveIn: boolean) => Promise<string> };
  onSetSpokenOf?: (word: string) => Promise<void>;
  onNameTown?: (name: string) => Promise<string>;
  onTakeUpQuest?: (questId: number) => Promise<void>;
  onSetNotes?: (text: string) => Promise<void>;
  /** Gives back the answer, or nothing when there was trouble. */
  onAskGm?: (question: string) => Promise<string | void>;
  onShowGuide?: () => void;
  onClearAsked?: () => Promise<void>;
  onEditFacts?: (change: { add?: string; remove?: string; pin?: string; unpin?: string }) => Promise<void>;
  onSearchStory?: (query: string) => Promise<StoryHit[]>;
  holdDialogs?: boolean;
  onCompleteQuest?: (questId: number) => Promise<void>;
  onAbandonQuest?: (questId: number) => Promise<void>;
  onForgetPerson?: (name: string) => Promise<void>;
  onRetell?: (note?: string) => Promise<void>;
  onTakeBack?: () => Promise<void>;
  onNewOpening?: () => Promise<void>;
  onCreateCampaign: () => void;
  onOpenParty: () => void;
  onOpenJournal: () => void;
  utilityDrawer: "party" | "journal" | null;
  onCloseUtilityDrawer: () => void;
  mutationPending: string | null;
  maxActionChars: number;
  onOpenSettings?: () => void;
  onDiceLanded?: (rollId: number) => void;
  successor?: { heroes: Hero[]; onChoose: (heroId: number) => Promise<void>; onOpenHeroes: () => void };
}) {
  const actionInput = useRef<HTMLTextAreaElement>(null);
  const [setAsideRollId, setSetAsideRollId] = useState<number | null>(null);
  const [held, setHeld] = useState<HeldQuestion | null>(null);
  const [night, setNight] = useState<NightTally | null>(null);
  const [shoppingHere, setShoppingHere] = useState(false);
  const [choosingAdventure, setChoosingAdventure] = useState(false);
  const docks = useDocks();
  const [castingHere, setCastingHere] = useState(false);
  const casters: Caster[] = (detail?.characters ?? []).filter((character) => (detail?.story_magic?.[String(character.id)]?.length ?? 0) > 0)
    .map((character) => ({ id: character.id, name: character.name, hero: character.role === "protagonist", spells: detail!.story_magic![String(character.id)]! }));
  useAmbience({
    weather: detail?.clock?.weather ?? "",
    location: detail?.delve?.map?.scene ?? detail?.world_state.current_location ?? "",
    time: detail?.clock?.time ?? "",
    fight: detail?.encounter?.status === "active"
  });

  const resolveRoll = useRef(onResolvePendingRoll);
  resolveRoll.current = onResolvePendingRoll;
  const rollNow = useCallback(() => void resolveRoll.current(), []);
  const hearsYou = hearing?.status?.state === "ready";

  function submit(event: FormEvent) {
    event.preventDefault();
    const words = state.action;
    if (!forTheGm(words, () => void onSubmitAction(words))) void onSubmitAction(words);
  }

  /** A question of the player's own, typed where the moves go: held until they've said whom it's for. */
  function forTheGm(words: string, say: () => void): boolean {
    if (!onAskGm || !isForTheGm(words)) return false;
    setHeld({ words, say });
    return true;
  }

  /** What goes with a way to play is switched on with it, and stays as it is when that changes again. */
  function wayChosen(chosen: WayKey) {
    if (chosen === "aloud") {
      if (voice && !voice.enabled) void voice.toggle();
      void hearing?.ready();
    }
    if (chosen === "table") {
      try { window.localStorage.setItem(OWN_DICE_KEY, "true"); } catch { /* a click in the roll window does it too */ }
      setAmbience(true);
      if (document.fullscreenEnabled && !document.fullscreenElement) void document.documentElement.requestFullscreen().catch(() => undefined);
    }
  }

  if (!detail && state.phase === "loading") {
    return (
      <section id="main-play" className="play loading-screen" aria-live="polite" tabIndex={-1}>
        <LoaderCircle className="spin" size={34} aria-hidden="true" />
        <h1>Loading campaign</h1>
      </section>
    );
  }

  if (!detail) {
    return (
      <section id="main-play" className="play empty-screen" tabIndex={-1}>
        {state.error && (
          <OperationError
            message={state.error}
            canRetry={Boolean(state.retry)}
            onRetry={onRetry}
            onDismiss={onClearError}
          />
        )}
        <div className="empty">
          <BookOpen size={42} aria-hidden="true" />
          <h1>Create or select a campaign</h1>
          <p>Pick a hero, enter a setting and play through it with your Dungeon Master.</p>
          <div className="empty-actions">
            <button type="button" className="primary inline-primary" onClick={onCreateCampaign}>Begin an adventure</button>
            {onOpenSettings && <button type="button" className="secondary" onClick={onOpenSettings}>Configure model</button>}
          </div>
        </div>
      </section>
    );
  }

  const way: WayKey = ways?.way ?? "whole";
  const asTold = ways?.words === "i" ? asDiary : asItIs;
  /** Whoever gives in to a voice makes its move. */
  const giveIn = async (yes: boolean) => {
    const move = await innerVoices?.answer(yes);
    if (move) void onSubmitAction(move);
  };
  const view = revealedView(state, detail.turns);
  const activeEncounter = detail.encounter?.status === "active" ? detail.encounter : null;
  const running = (Boolean(onChase) && detail?.chase?.stage === "run") || Boolean(onCrime && detail?.crime?.job); // nothing else matters just now
  const openingGenerating = state.streaming && state.retry?.kind === "opening";
  const openingReady = detail.opening.status === "complete";
  const acrossTheTable = onAskGm && (
    <AcrossTheTable held={held && (activeEncounter || held.words === state.action) ? held : null} talk={detail.table_talk} onAsk={onAskGm} onGuide={onShowGuide}
      disabled={state.streaming || Boolean(state.pendingRoll)}
      onSettled={(asked) => { setHeld(null); if (asked && !activeEncounter) { onSetAction(""); window.setTimeout(() => actionInput.current?.focus(), 0); } }} />
  );
  const partyPanel = (
        <PartyPanel characters={detail.characters} fallen={detail.fallen ?? []}
          onSpendAbilityIncrease={onSpendAbilityIncrease} onDownloadSheet={onDownloadSheet} onKeep={ending?.keep}
          onLoadHealing={onLoadHealing} onHeal={onHeal} inFight={detail.encounter?.status === "active"}
          onLoadSubclasses={onLoadSubclasses} onChooseSubclass={onChooseSubclass} heroPaths={detail.paths} heroClasses={detail.classes} heroFolk={detail.folk} heroFeats={detail.feats} onChoosePath={onChoosePath} onClassAct={onClassAct}
          featChoices={detail.feat_choices} spellcasting={detail.spellcasting}
          onChooseSpells={onChooseSpells} onSetReaction={onSetReaction} onCopyScroll={onCopyScroll} onTakeFeat={onTakeFeat} onPickSkill={onPickSkill} onPickLanguage={onPickLanguage} languages={detail.languages} onLoadStyles={onLoadStyles} onChooseStyle={onChooseStyle}
          onLoadRevive={onLoadRevive} onRevive={onRevive} onWield={onWield} onAttune={onAttune} onUseItem={onUseItem} onSetOrders={onSetOrders} onPlayAs={activeEncounter || detail.one_life?.vowed || state.streaming || state.pendingRoll ? undefined : onPlayAs} onGive={onGive} onDrop={onDrop}
          portraitUrl={(id) => detail.portraits?.[String(id)] ? `${API_BASE}/campaigns/${detail.campaign.id}/characters/${id}/portrait?v=${detail.portraits[String(id)]}` : undefined}
          onUploadPortrait={onUploadPortrait} onRemovePortrait={onRemovePortrait} features={detail.features} skillSheets={detail.skill_sheets} armor={detail.armor} untrained={detail.untrained_weapons} magicAc={detail.magic_ac} magic={detail.magic} />
  );
  const any = (many?: unknown[] | null) => (many?.length ?? 0) > 0;
  const nothing = [ // parts of the Journal with nothing in them just now
    ...(onListenRumours || detail.news || detail.evening || detail.crime || detail.jobs || detail.town ? [] : ["journal-town"]),
    ...(any(detail.bonds) || detail.nemesis || detail.spirit || any(detail.post?.letters) || any(detail.post?.on_the_way) || any(detail.post?.people) ? [] : ["journal-people"]),
    ...(detail.fortune || detail.ship || detail.bastion ? [] : ["journal-money"]),
    ...(detail.realm ? [] : ["journal-land"]),
    ...(any(detail.charts) || any(detail.delve?.places) || any(detail.journey?.places) || detail.hunt || detail.worlds || (detail.map?.places?.length ?? 0) > 1 ? [] : ["journal-places"]),
    ...(any(detail.foes_faced) || any(detail.foes_at_large) ? [] : ["journal-foes"])
  ];
  const journalPanel = (
    <>
        <JournalJumps hidden={nothing} />
        <div className="journal-stack">
          <LooseEnds detail={detail} disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
            onMove={(move) => { onSetAction(move); onCloseUtilityDrawer(); window.setTimeout(() => actionInput.current?.focus(), 0); }} />
          <div id="journal-world" className="journal-anchor" />
          <WorldPanel detail={detail} mutationPending={mutationPending}
            interactionBlocked={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
            onRest={onRest} onDowntime={onDowntime} bench={bench} market={market} onForage={onForage} onSetPlotPull={onSetPlotPull} onTurnThePage={onTurnThePage} onChooseAdventure={onTakeUpStory && (() => setChoosingAdventure(true))} onAbandonQuest={onAbandonQuest} onTakeUpQuest={onTakeUpQuest} onForgetPerson={onForgetPerson}
            onSeek={activeEncounter || state.streaming || state.pendingRoll || state.retry ? undefined
              : (move) => { onSetAction(move); onCloseUtilityDrawer(); window.setTimeout(() => actionInput.current?.focus(), 0); }} />
          {!nothing.includes("journal-town") && <h3 id="journal-town" className="journal-group">In town</h3>}
          {detail.town && <TownPanel town={detail.town} onName={onNameTown} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)}
            onSay={(words) => { onCloseUtilityDrawer(); void onSubmitAction(words); }} />}
          {onBuyNews && <NewsPanel news={detail.news} onBuy={onBuyNews} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} />}
          {onListenRumours && <RumoursPanel rumours={detail.rumours ?? []} onListen={onListenRumours}
            alone={Boolean(detail.in_the_wild) && !detail.shop}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
            onFollow={(move) => { onSetAction(move); onCloseUtilityDrawer(); window.setTimeout(() => actionInput.current?.focus(), 0); }} />}
          {jobs && detail.jobs && <JobsPanel jobs={detail.jobs} onTake={jobs.take} onHaggle={jobs.haggle}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
            onMove={(move) => { onSetAction(move); onCloseUtilityDrawer(); window.setTimeout(() => actionInput.current?.focus(), 0); }} />}
          {jobs && detail.jobs && <HiredHands jobs={detail.jobs} onHire={jobs.hire} onLetGo={jobs.letGo}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
          {evening && detail.evening && <EveningPanel evening={detail.evening}
            handlers={{ ...evening, fight: async (bet) => { const note = await evening.fight(bet); onCloseUtilityDrawer(); return note; } }}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
          {onCrime && detail.crime && !detail.crime.job && <CrimePanel crime={detail.crime} onAct={onCrime} onWait={evening?.wait} onInside={onCloseUtilityDrawer}
            disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} />}
          {!nothing.includes("journal-people") && <h3 id="journal-people" className="journal-group">People</h3>}
          {onBond && <BondsPanel bonds={detail.bonds ?? []} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)}
            onGo={async (who, way) => { const said = await onBond(who, way); onCloseUtilityDrawer(); return said; }}
            onSay={(words) => { onCloseUtilityDrawer(); void onSubmitAction(words); }} />}
          {post && <PostPanel post={detail.post} handlers={post} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} />}
          {onNemesis && detail.nemesis && <NemesisPanel nemesis={detail.nemesis} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)}
            onDo={async (what) => { const said = await onNemesis(what); if (what !== "ask") onCloseUtilityDrawer(); return said; }}
            onSay={(words) => { onCloseUtilityDrawer(); void onSubmitAction(words); }} />}
          {onTalk && detail.spirit && <SpiritPanel spirit={detail.spirit} onTalk={onTalk} disabled={state.streaming} />}
          {!nothing.includes("journal-money") && <h3 id="journal-money" className="journal-group">Money</h3>}
          {onPutIn && detail.fortune && <FortunePanel fortune={detail.fortune} onStake={onPutIn} onPayBack={riches?.payBack}
            purse={goldIn(detail.characters.find((character) => character.role === "protagonist")?.inventory_json)}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
          {riches && detail.fortune?.holdings && <BusinessPanel holdings={detail.fortune.holdings} onAct={riches.business}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
          {onShip && detail.ship && <ShipPanel ship={detail.ship} onAct={onShip} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)}
            onSay={(words) => { onCloseUtilityDrawer(); void onSubmitAction(words); }} />}
          {bastion && detail.bastion && <BastionPanel card={detail.bastion} handlers={bastion}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
            onGoHome={(move) => { onSetAction(move); onCloseUtilityDrawer(); window.setTimeout(() => actionInput.current?.focus(), 0); }} />}
          {onRule && detail.realm && <><h3 id="journal-land" className="journal-group">Your land</h3>
            <RealmPanel holding={detail.realm} spoken={detail.spoken_of ?? ""} onAct={onRule} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} /></>}
          {!nothing.includes("journal-places") && <h3 id="journal-places" className="journal-group">Places</h3>}
          {onJourney && detail.journey && <JourneyPanel journey={detail.journey} onAct={onJourney} onGone={onCloseUtilityDrawer}
            disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} />}
          {onHunt && detail.hunt && <HuntPanel hunting={detail.hunt} onAct={onHunt} onGone={onCloseUtilityDrawer}
            disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} />}
          {onDoor && detail.worlds && <DoorPanel worlds={detail.worlds} onAct={onDoor} onGone={onCloseUtilityDrawer}
            disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)} />}
          {onDig && <TreasureMaps charts={detail.charts ?? []} onDig={onDig} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)}
            onSay={(words) => { onCloseUtilityDrawer(); void onSubmitAction(words); }} />}
          <OldPlaces places={detail.delve?.places ?? []} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(activeEncounter)}
            onSay={(words) => { onCloseUtilityDrawer(); void onSubmitAction(words); }} />
          <TravelMap map={detail.map} onTravel={activeEncounter || state.streaming || state.pendingRoll || state.retry ? undefined
            : (move) => { onSetAction(move); onCloseUtilityDrawer(); window.setTimeout(() => actionInput.current?.focus(), 0); }} />
          <h3 id="journal-table" className="journal-group">Your table</h3>
          <AskGmPanel talk={detail.table_talk} onAsk={onAskGm} onClear={onClearAsked} />
          <NotesPanel value={detail.notes ?? ""} onSave={onSetNotes} />
          <GmMemoryPanel facts={readFacts(detail.world_state.facts_json)} pinned={detail.pinned_facts} onEdit={onEditFacts} />
          {detail.inner && <InnerVoicesPanel inner={detail.inner} onChoose={innerVoices?.choose}
            hero={detail.characters.find((one) => one.role === "protagonist")?.name.split(" ")[0] ?? ""} />}
          <WishesPanel more={detail.wanted_more ?? ""} goal={detail.hero_goal ?? ""}
            onSaveMore={onSetWantedMore} onSaveGoal={onSetHeroGoal} spoken={detail.spoken_of ?? ""} onSaveSpoken={onSetSpokenOf}
            hero={detail.characters.find((one) => one.role === "protagonist")?.name.split(" ")[0] ?? "the hero"} />
          <AvoidPanel value={detail.avoid ?? ""} onSave={onSetAvoid} />
          {ending && detail.ending && detail.characters.filter((one) => one.role === "protagonist").map((one) => <EndingPanel key={one.id} hero={one.name.split(" ")[0]!}
            ready={Boolean(detail.ending?.ready)} ended={Boolean(detail.ending?.ended)} onEnd={ending.write} onKeep={() => ending.keep(one.id)} onBook={ending.book}
            disabled={Boolean(activeEncounter) || state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />)}
          <h3 id="journal-story" className="journal-group">Story</h3>
          <ChroniclePanel entries={detail.chronicle} />
          <PapersPanel papers={detail.papers} />
          <StorySearch onSearch={onSearchStory} />
          <TallyPanel tally={detail.tally} />
          <DeedsPanel deeds={detail.deeds} />
          <DiceLogPanel log={detail.dice_log} />
          {!nothing.includes("journal-foes") && <h3 id="journal-foes" className="journal-group">Foes</h3>}
          <FoesPanel foes={detail.foes_faced} atLarge={detail.foes_at_large} />
          <h3 id="journal-log" className="journal-group">Log</h3>
          {detail.encounter && !activeEncounter && detail.encounter.moved_on && <EncounterOutcome encounter={detail.encounter} />}
          <AdventureLog draft={view.draft} streaming={state.streaming} turns={view.turns}
            hasMore={detail.turn_page.has_more} loading={mutationPending === "history"}
            onLoadOlder={onLoadOlderTurns} />
        </div>
    </>
  );
  const showParty = docks.wide ? () => docks.open("party") : onOpenParty;
  return (
    <section id="main-play" className={activeEncounter ? "play combat-mode" : detail.delve?.map ? "play delving" : "play"} aria-busy={state.streaming} tabIndex={-1}>
      {state.error && (
        <OperationError
          message={state.error}
          canRetry={Boolean(state.retry)}
          onRetry={onRetry}
          onDismiss={onClearError}
        />
      )}

      <CampaignHeader ways={ways} onWay={wayChosen} onVow={onVow} detail={detail} docked={docks.wide ? docks : undefined}
        onOpenParty={docks.party ? () => docks.close("party") : showParty}
        onOpenJournal={docks.journal ? () => docks.close("journal") : docks.wide ? () => docks.open("journal") : onOpenJournal}
        onCallItANight={onCallItANight && !activeEncounter && !state.streaming && !state.pendingRoll && mutationPending === null
          ? async () => { const tally = await onCallItANight(); if (tally) setNight(tally); } : undefined}
        onOpenMagic={magic && casters.length > 0 && !activeEncounter && !state.streaming && !state.pendingRoll
          ? () => setCastingHere(true) : undefined}
        onOpenMarket={market && detail.shop && !activeEncounter && !state.streaming && !state.pendingRoll
          ? () => setShoppingHere(true) : undefined} />
      {night && <NightDialog tally={night} onClose={() => setNight(null)} />}
      {choosingAdventure && onTakeUpStory && <AdventureDialog playing={detail.adventure?.story ?? null}
        leaving={detail.adventure && !detail.adventure.finished ? detail.adventure.book : null}
        onTakeUp={onTakeUpStory} onClose={() => setChoosingAdventure(false)} />}
      {castingHere && magic && !activeEncounter && <MagicDialog casters={casters} atWork={detail.magic_at_work ?? []}
        friends={detail.characters.map(({ id, name }) => ({ id, name }))} onCast={magic.cast} onLetGo={magic.letGo}
        onSay={(move) => { setCastingHere(false); onSetAction(move); window.setTimeout(() => actionInput.current?.focus(), 0); }} onClose={() => setCastingHere(false)} />}
      {shoppingHere && market && <MarketDialog load={market.load} onBuy={market.buy} onSell={market.sell}
        onClose={() => { setShoppingHere(false); void market.done(); }} />}
      <GameHud
        detail={detail}
        onShowTown={!detail.town?.in_town || activeEncounter || detail.world_state.current_location === "Campaign opening" ? undefined : () => {
          if (docks.journal || utilityDrawer === "journal") { showPanel("town"); return; }
          if (docks.wide) docks.open("journal"); else onOpenJournal();
          window.setTimeout(() => showPanel("town"), 120);
        }}
        phase={state.phase}
        rollResult={view.rollResult}
        statusMessage={detail.needs_successor && state.phase === "ready" ? "The hero has fallen. The story waits." : state.statusMessage}
      />

      <div className={`game-layout${docks.party ? " with-party" : ""}${docks.journal ? " with-journal" : ""}`}>
        {docks.party && <Dock title="Party" eyebrow="Character sheets" side="left" onHide={() => docks.close("party")}>{partyPanel}</Dock>}
        <div className="scene-column">
          {state.streaming && (!openingReady || activeEncounter) && <div className="scene-operation">
            <p className="hint">Your scene will be saved when generation finishes.</p>
            <button type="button" className="secondary" onClick={onCancel} aria-label="Stop generation">
              <Square size={15} aria-hidden="true" /> Stop
            </button>
          </div>}
          {state.pendingRoll && way === "storybook" && !activeEncounter && !state.streaming && !holdDialogs && <BehindTheScreen key={state.pendingRoll.id} onRoll={rollNow} />}
          {state.pendingRoll && !isAutomaticRoll(state.pendingRoll) && !(way === "storybook" && !activeEncounter) && !(way === "aloud" && hearsYou) && !holdDialogs && setAsideRollId !== state.pendingRoll.id && (
            <RollPrompt
              pendingRoll={state.pendingRoll}
              streaming={state.streaming}
              inspired={heroInspired(detail.characters)}
              luck={luckPoints(detail.characters.find((character) => character.role === "protagonist"))}
              foreseen={portents(detail.characters.find((character) => character.role === "protagonist"))}
              onResolve={onResolvePendingRoll}
              onSetAside={() => setSetAsideRollId(state.pendingRoll?.id ?? null)}
            />
          )}
          {state.pendingRoll && setAsideRollId === state.pendingRoll.id && way !== "storybook" && (
            <button type="button" className="roll-waiting" onClick={() => setSetAsideRollId(null)}>
              <Dice5 size={18} aria-hidden="true" /> A dice check is waiting: {/sav/i.test(`${state.pendingRoll.ability} ${state.pendingRoll.skill ?? ""}`) ? checkTitle(state.pendingRoll.ability, state.pendingRoll.skill) : state.pendingRoll.skill || state.pendingRoll.ability}, DC {state.pendingRoll.dc}. Roll when ready.
            </button>
          )}
          {state.lastRoll && !view.rolling && way !== "storybook" && <RollResultCard roll={state.lastRoll} />}
          {!openingReady ? (
            openingGenerating ? <OpeningGenerationState draft={state.draft} /> : (
              <OpeningCard opening={detail.opening} onGenerate={onGenerateOpening} />
            )
          ) : (
            <>
            {way === "storybook" && !activeEncounter ? <Storybook title={detail.campaign.title} place={detail.world_state.current_location ?? ""}
              when={detail.clock ? `Day ${detail.clock.day}, ${detail.clock.time}` : ""} turns={view.turns} draft={state.streaming ? view.draft : ""} asTold={asTold} papers={detail.papers}
              waiting={state.pendingRoll ? "Somewhere behind the screen, dice are rolling." : state.streaming && !view.draft ? "The Game Master turns the page…" : ""}
              onOlder={detail.turn_page?.has_more ? () => void onLoadOlderTurns() : undefined} /> :
            <SceneViewport
              asTold={asTold}
              papers={detail.papers}
              recap={<RecapCard campaignId={detail.campaign.id} title={detail.campaign.title} />}
              draft={view.draft}
              phase={state.phase}
              streaming={state.streaming}
              turns={view.turns}
              onRetell={onRetell && !activeEncounter && !state.pendingRoll && !state.retry && mutationPending === null ? onRetell : undefined}
              stands={detail.stands}
              onTakeBack={onTakeBack && !activeEncounter && !state.pendingRoll && !state.retry && mutationPending === null ? onTakeBack : undefined}
              onNewOpening={onNewOpening && !state.pendingRoll && !state.retry && mutationPending === null ? onNewOpening : undefined}
            />}
            {way === "aloud" && hearing && activeEncounter && <OutLoud key="fight" who={activeEncounter.by_hand?.on && activeEncounter.by_hand.can ? activeEncounter.by_hand.playing : ""} hearing={hearing} speaking={Boolean(voice?.speaking)} fight
              free={!state.streaming && !state.pendingRoll && !state.retry && !holdDialogs && activeEncounter.current_combatant_id === activeEncounter.protagonist_combatant_id}
              choices={sayable(activeEncounter.legal_actions)}
              roll={state.pendingRoll && !state.streaming ? rollName(state.pendingRoll) : ""}
              onMove={(words) => {
                const move = inAFight(words, activeEncounter);
                if (move) void onSubmitCombatAction(activeEncounter.id, move.action.id, move.target, move.lane ?? null, null, null, move.action.id === "improvise" ? move.words : undefined);
              }}
              onAgain={() => voice?.readLatest()} onRoll={rollNow} onHush={() => voice?.stop()} />}
            {way === "aloud" && hearing && !activeEncounter && <OutLoud hearing={hearing} speaking={Boolean(voice?.speaking)}
              free={!state.streaming && !state.pendingRoll && !state.retry && !holdDialogs && !detail.needs_successor && !running && mutationPending === null}
              choices={(detail.choices ?? []).map(cleanChoiceText)} roll={state.pendingRoll && !state.streaming ? rollName(state.pendingRoll) : ""}
              onMove={(words) => { if (onAskGm && isForTheGm(words)) void onAskGm(words); else void onSubmitAction(words); }}
              onAgain={() => voice?.readLatest()} onRetell={onRetell ? () => void onRetell() : undefined} onBack={onTakeBack ? () => void onTakeBack() : undefined}
              onYield={innerVoices && detail.inner?.now ? () => void giveIn(true) : undefined}
              onRoll={rollNow} onHush={() => voice?.stop()} />}
            </>
          )}
          {openingReady && detail.needs_successor && successor && (
            <FallenPanel fallen={detail.fallen ?? []} heroes={successor.heroes}
              partyNames={detail.characters.map((character) => character.name)}
              pending={mutationPending === "successor"} onChoose={successor.onChoose}
              friends={detail.characters.filter((character) => character.current_hp > 0)} onPlayAs={onPlayAs}
              onOpenHeroes={successor.onOpenHeroes}
              oneLife={detail.one_life?.vowed ? { days: detail.one_life.days, ended: Boolean(detail.ending?.ended), onEnd: ending ? () => ending.write("") : undefined, onBook: ending?.book } : undefined}
              revive={onLoadRevive && onRevive ? { load: onLoadRevive, onRevive } : undefined} />
          )}
          {openingReady && !detail.needs_successor && (activeEncounter ? (<>
            {acrossTheTable}
            <EncounterPanel encounter={activeEncounter} fightsWon={detail.tally?.fights_won ?? 0}
              pathName={detail.paths?.[String(detail.characters.find((character) => character.role === "protagonist")?.id)]?.name}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
              classes={Object.fromEntries(detail.characters.map((character) => [character.id, character.character_class]))}
              portraits={Object.fromEntries(Object.entries(detail.portraits ?? {}).map(([id, version]) =>
                [id, `${API_BASE}/campaigns/${detail.campaign.id}/characters/${id}/portrait?v=${version}`]))}
              scene={{ place: activeEncounter.bout ? "The fighting pit" : detail.delve?.map?.scene ?? detail.world_state.current_location, time: detail.clock?.time ?? "", weather: detail.clock?.weather ?? "" }}
              onTakeAlive={(on) => patchJson(`/campaigns/${detail.campaign.id}/take-alive`, { on })}
              onPlayAll={(on) => patchJson(`/campaigns/${detail.campaign.id}/by-hand`, { on })}
              onAct={async (...act) => {
                const words = act[6];
                if (!words || !forTheGm(words, () => void onSubmitCombatAction(...act))) await onSubmitCombatAction(...act);
              }} />
          </>) : (<>
            {detail.delve?.map && <DelveMap map={detail.delve.map} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
              onSay={(words) => void onSubmitAction(words)}>
              {onDevice && detail.delve.map.puzzle && <PuzzleCard key={`${detail.delve.map.title}-${detail.delve.map.room}`} puzzle={detail.delve.map.puzzle} onAct={onDevice}
                disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            </DelveMap>}
            {onShip && detail.ship?.owned && detail.ship.voyage && <VoyageCard ship={detail.ship} onAct={onShip}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {onJourney && detail.journey && (detail.journey.trip || detail.journey.at) && <RoadCard journey={detail.journey} onAct={onJourney}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {onDoor && detail.worlds?.visit && !activeEncounter && <WorldCard visit={detail.worlds.visit} onAct={onDoor}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {onRule && detail.realm?.land?.war && detail.realm.land.here && !activeEncounter && !running && <WarCard key={detail.realm.land.war.stage} realm={detail.realm.land} onAct={onRule} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {onRule && detail.realm?.land?.card && detail.realm.land.here && !activeEncounter && !running && <PetitionCard realm={detail.realm.land} onAct={onRule} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {onHunt && detail.hunt?.hunt && !activeEncounter && (detail.hunt.hunt.stage === "town"
              ? <div className="rest-nudge" role="note"><span>You're after {detail.hunt.hunt.name}.</span><button type="button" className="secondary" onClick={() => showPanel("hunts")}>What's known of it</button></div>
              : <HuntCard hunt={detail.hunt.hunt} onAct={onHunt} disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />)}
            {onCrime && detail.crime?.job ? <HeistCard heist={detail.crime.job} onAct={onCrime}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />
              : onChase && detail.chase ? <ChaseCard chase={detail.chase} onMove={onChase}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />
              : !(way === "aloud" && hearsYou) && <QuickActions onward={detail.adventure?.onward} choices={state.choices} selectedAction={state.action} onNewIdeas={onNewIdeas}
                disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
                onSelect={(choice) => { onSetAction(cleanChoiceText(choice)); actionInput.current?.focus(); }} />}
          </>))}
          {openingReady && !detail.needs_successor && !activeEncounter && !running && detail.encounter && !detail.encounter.moved_on && (
            <EncounterOutcome encounter={detail.encounter} />
          )}
          {openingReady && !detail.needs_successor && !activeEncounter && !running && (
            <>{detail.adventure?.finished && onTakeUpStory && !state.streaming && !state.pendingRoll && (
              <div className="rest-nudge" role="note">
                <span>{detail.adventure.book} has been told. Carry on as you like, or begin another adventure with the same hero.</span>
                <button type="button" className="secondary" onClick={() => setChoosingAdventure(true)}><BookOpen size={14} aria-hidden="true" />Choose an adventure</button>
              </div>
            )}
            {onTakeFind && <FindCard key={`find-${detail.campaign.id}`} find={detail.find ?? null} onTake={onTakeFind}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {offers && <OffersCard key={detail.campaign.id} offers={detail.offers ?? []} onAccept={offers.accept} onHaggle={offers.haggle}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {innerVoices && <InnerWhisper now={detail.inner?.now ?? null} busy={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)}
              onAnswer={giveIn} />}
            {post && <PostCard post={detail.post} handlers={post}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {riches && <LetterCard letter={detail.fortune?.letter} onAnswer={riches.writeBack}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {evening && detail.evening && <EveningNudge evening={detail.evening} handlers={evening}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />}
            {onBond && (detail.bonds ?? []).filter((bond) => bond.here).map((bond) => <BondMoment key={bond.id} bond={bond} onGo={onBond}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} />)}
            {onNemesis && detail.nemesis?.at_the_door && <div className="rest-nudge" role="note">
              <span>This is the place. {detail.nemesis.first} is in there.</span>
              <button type="button" className="secondary" disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} onClick={() => void onNemesis("call_out")}>Call {detail.nemesis.first} out</button>
              {detail.nemesis.listens && <button type="button" className="secondary" title="Persuasion, DC 12. The money's only taken if there's peace." disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry)} onClick={() => void onNemesis("pay").catch(() => showPanel("nemesis"))}>Offer {(detail.nemesis.price ?? 0).toLocaleString("en-US")} gp for peace</button>}
            </div>}
            <WieldNudge move={state.action} onOpen={showParty} />
            {onForage && detail.in_the_wild && !detail.foraged_today && !state.streaming && !state.pendingRoll && (
              <ForageNudge move={state.action} onForage={async () => { await onForage(); onSetAction(""); }} />
            )}
            {market && (detail.shop || !detail.in_the_wild) && !state.streaming && !state.pendingRoll && (
              <MarketNudge move={state.action} onLook={() => onSetAction(LOOK_FOR_A_SHOP)}
                onOpen={detail.shop ? () => { setShoppingHere(true); onSetAction(""); } : undefined} />
            )}
            <RestNudge move={state.action} onRest={async (kind, dice) => { await onRest(kind, dice); onSetAction(""); }}
              disabled={state.streaming || Boolean(state.pendingRoll) || Boolean(state.retry) || Boolean(mutationPending)} /></>
          )}
          {openingReady && !detail.needs_successor && !activeEncounter && !running && (
            <>{acrossTheTable}
            <ActionComposer
              inputRef={actionInput}
              action={state.action}
              pendingRoll={state.pendingRoll}
              streaming={state.streaming}
              blocked={Boolean(state.retry)}
              maxActionChars={maxActionChars}
              lastMove={[...detail.turns].reverse().find((turn) => turn.speaker === "Player")?.content ?? ""}
              hearing={way === "aloud" ? undefined : hearing}
              onSetAction={onSetAction}
              onSubmit={submit}
              onCancel={onCancel}
            /></>
          )}
        </div>
        {docks.journal && <Dock title="Journal" eyebrow="World and story" side="right" onHide={() => docks.close("journal")}>{journalPanel}</Dock>}
      </div>
      <DiceTray roll={state.lastRoll} onLanded={onDiceLanded} />
      {utilityDrawer === "party" && !docks.party && <Drawer title="Party" eyebrow="Character Sheets" onClose={onCloseUtilityDrawer}>{partyPanel}</Drawer>}
      {utilityDrawer === "journal" && !docks.journal && <Drawer title="Adventure Journal" eyebrow="World & Timeline" onClose={onCloseUtilityDrawer}>{journalPanel}</Drawer>}
    </section>
  );
}

function OpeningGenerationState({ draft }: { draft: string }) {
  const text = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (text.current) text.current.scrollTop = text.current.scrollHeight; }, [draft]);
  return (
    <section className="opening-generation" aria-label="Opening scene generation" aria-busy="true">
      <div className="opening-generation-heading">
        <LoaderCircle className="spin" size={24} aria-hidden="true" />
        <div>
          <span className="eyebrow">Creating your opening scene</span>
          <h2>The Dungeon Master is setting the stage…</h2>
        </div>
      </div>
      {draft ? <p className="opening-preview" ref={text}>{draft}</p> : <div className="opening-generation-lines" aria-hidden="true">
        <span /><span /><span />
      </div>}
    </section>
  );
}

function OpeningCard({ opening, onGenerate }: {
  opening: CampaignDetail["opening"];
  onGenerate: () => Promise<void>;
}) {
  return (
    <section className="opening-card" role={opening.status === "failed" ? "alert" : undefined}>
      <BrainCircuit size={28} aria-hidden="true" />
      <div>
        <span className="eyebrow">Opening scene</span>
        <h2>{opening.status === "failed" ? "The narrator could not finish" : "Your adventure is ready to begin"}</h2>
        <p>{opening.error ?? "Generate the first scene with your selected narrator."}</p>
      </div>
      <button type="button" className="primary inline-primary" onClick={() => void onGenerate()}>
        <RefreshCw size={16} />{opening.status === "failed" ? "Retry opening" : "Generate opening"}
      </button>
    </section>
  );
}

function OperationError({
  message,
  canRetry,
  onRetry,
  onDismiss
}: {
  message: string;
  canRetry: boolean;
  onRetry: () => Promise<void>;
  onDismiss: () => void;
}) {
  return (
    <div className="error operation-error" role="alert">
      <AlertTriangle size={18} aria-hidden="true" />
      <span>{message}</span>
      {canRetry && (
        <button type="button" className="secondary" onClick={() => void onRetry()}>
          <RefreshCw size={15} aria-hidden="true" /> Retry safely
        </button>
      )}
      {!canRetry && (
        <button type="button" className="icon-button" onClick={onDismiss} aria-label="Dismiss error">
          <X size={15} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

const asItIs = (text: string) => text;

/** In a storybook nobody asks for dice: they roll by themselves, a moment later. */
function BehindTheScreen({ onRoll }: { onRoll: () => void }) {
  useEffect(() => { const timer = window.setTimeout(onRoll, 1200); return () => window.clearTimeout(timer); }, [onRoll]);
  return null;
}

function CampaignHeader({ ways, onWay, onVow, detail, docked, onOpenParty, onOpenJournal, onCallItANight, onOpenMarket, onOpenMagic }: {
  ways?: WayControls;
  onWay: (way: WayKey) => void;
  onVow?: () => Promise<void>;
  detail: CampaignDetail;
  /** On a wide screen the two buttons show and hide the panels beside the story. */
  docked?: { party: boolean; journal: boolean };
  onOpenParty: () => void;
  onOpenJournal: () => void;
  onCallItANight?: () => void;
  onOpenMarket?: () => void;
  onOpenMagic?: () => void;
}) {
  return (
    <header className="campaign-header">
      <div>
        <span className="eyebrow">Active Campaign</span>
        <h1>{detail.campaign.title}</h1>
        <p>{detail.campaign.setting}</p>
      </div>
      <div className="campaign-header-actions">
        <span>{detail.campaign.tone}</span>
        <button type="button" className="secondary in-bottom-nav" aria-pressed={docked?.party} onClick={onOpenParty}><Users size={16} /> Party</button>
        <button type="button" className="secondary in-bottom-nav" aria-pressed={docked?.journal} onClick={onOpenJournal}><BookOpen size={16} /> Journal</button>
        {onOpenMagic && <button type="button" className="secondary" onClick={onOpenMagic}
          title="Cast a spell outside a fight"><Sparkles size={16} /> Magic{(detail.magic_at_work?.length ?? 0) > 0 && <span className="magic-count" aria-label={`, ${detail.magic_at_work!.length} at work`}>{detail.magic_at_work!.length}</span>}</button>}
        {onOpenMarket && <button type="button" className="secondary" onClick={onOpenMarket}
          title={`${detail.shop?.name ?? "The market"}: buy and sell at book prices`}><Store size={16} /> {detail.shop?.label ?? "Market"}</button>}
        {ways && <WaysButton ways={ways} onChosen={onWay} oneLife={detail.one_life} onVow={onVow}
          hero={detail.characters.find((one) => one.role === "protagonist")?.name.split(" ")[0]} />}
        {onCallItANight && <button type="button" className="secondary" onClick={onCallItANight}
          title="End tonight's session: see what happened and save a backup"><Moon size={16} /> Call it a night</button>}
      </div>
    </header>
  );
}

function GameHud({
  detail,
  phase,
  rollResult,
  statusMessage,
  onShowTown,
}: {
  /** Where you are, on the sheet of the town. */
  onShowTown?: () => void;
  detail: CampaignDetail;
  phase: PlayState["phase"];
  rollResult: string;
  statusMessage: string;
}) {
  const busy = ["checking", "generating", "rolling", "loading"].includes(phase);
  const protagonist = detail.characters.find((character) => character.role === "protagonist");
  return (
    <section className="context-strip" aria-label="Campaign status">
      <div className={`context-status status-pill ${phase}`} role="status" aria-live="polite" aria-atomic="true">
        {busy ? <LoaderCircle className="spin" size={16} /> : <Activity size={16} />}
        <strong>{statusMessage}</strong>
      </div>
      <dl className="context-facts">
        <div>
          {protagonist && detail.portraits?.[String(protagonist.id)]
            ? <img className="hero-avatar" alt="" src={`${API_BASE}/campaigns/${detail.campaign.id}/characters/${protagonist.id}/portrait?v=${detail.portraits[String(protagonist.id)]}`} />
            : <Shield size={16} aria-hidden="true" />}
          <dt>Hero</dt>
          <dd>{protagonist ? `${protagonist.name} · ${protagonist.current_hp}/${protagonist.max_hp} HP · AC ${heroAc(protagonist, detail.magic_ac)}`
            : fallenHeroName(detail.fallen) ? `${fallenHeroName(detail.fallen)} has fallen` : "No hero yet"}</dd>
        </div>
        <div>
          <MapPin size={16} aria-hidden="true" />
          <dt>Location</dt>
          <dd>{onShowTown ? <button type="button" className="fact-link" title="Show me on the map of the town" onClick={onShowTown}>{detail.world_state.current_location}</button> : detail.world_state.current_location}</dd>
        </div>
        {detail.clock && (
          <div>
            <Sun size={16} aria-hidden="true" />
            <dt>When</dt>
            <dd>Day {detail.clock.day} · {detail.clock.time}{detail.clock.weather ? ` · ${detail.clock.weather}` : ""}</dd>
          </div>
        )}
        <div className="context-objective">
          <ScrollText size={16} aria-hidden="true" />
          <dt>Objective</dt>
          <dd>{detail.world_state.active_objective}</dd>
        </div>
        <div>
          <Dice5 size={16} aria-hidden="true" />
          <dt>Last roll</dt>
          <dd>{rollResult}</dd>
        </div>
      </dl>
    </section>
  );
}

function SceneViewport({
  draft,
  phase,
  streaming,
  turns,
  onRetell,
  stands = "",
  onTakeBack,
  onNewOpening,
  recap,
  asTold = asItIs,
  papers
}: {
  asTold?: (text: string) => string;
  /** What's written down in the story, so that it can be laid out as what it is. */
  papers?: WrittenThing[];
  recap?: ReactNode;
  draft: string;
  phase: PlayState["phase"];
  streaming: boolean;
  turns: Turn[];
  onRetell?: (note?: string) => Promise<void>;
  onTakeBack?: () => Promise<void>;
  onNewOpening?: () => Promise<void>;
  /** Why the last move can't be taken back; empty when it can. */
  stands?: string;
}) {
  const onlyOpening = Boolean(onNewOpening) && !streaming && turns.some((turn) => turn.speaker === "DM")
    && !turns.some((turn) => turn.speaker === "Player");
  const [retelling, setRetelling] = useState(false);
  const [noting, setNoting] = useState(false);
  const [note, setNote] = useState("");
  const lastTurn = turns[turns.length - 1];
  // Only a scene that answered a move of yours can be told again or taken back, and the dice always stand.
  const lastMove = turns.map((turn) => turn.speaker).lastIndexOf("Player");
  const answeredMove = !streaming && !stands && lastTurn?.speaker !== "Player" && lastMove >= 0
    && turns.slice(lastMove).some((turn) => turn.speaker === "DM") && !turns.slice(lastMove).some((turn) => turn.speaker === "Roll");
  const canRetell = Boolean(onRetell) && answeredMove;
  const featured = streaming && draft ? { speaker: "DM", content: draft } : latestSceneTurn(turns);
  const contentRef = useRef<HTMLDivElement>(null);
  const featuredTurnId = [...turns].reverse().find((turn) => turn.speaker === "DM")?.id ?? 0;
  useEffect(() => {
    if (contentRef.current) contentRef.current.scrollTop = 0;
  }, [featuredTurnId, streaming]);
  return (
    <section className="scene-viewport">
      <div className="scene-header">
        <div>
          <span className="eyebrow">Current Scene</span>
          <h2>{speakerName(featured?.speaker ?? "DM")}</h2>
        </div>
        {phase !== "ready" && phase !== "idle" && <div className={`model-indicator ${phase}`}>
          {["generating", "checking", "rolling"].includes(phase) ? (
            <LoaderCircle className="spin" size={16} aria-hidden="true" />
          ) : (
            <BrainCircuit size={16} aria-hidden="true" />
          )}
          <span>{phaseLabel(phase)}</span>
        </div>}
        <div className="scene-actions">
          {canRetell && phase === "ready" && <button type="button" className="secondary retell-button" disabled={retelling}
            title="Didn't come out right? The GM tells this scene again, and anything that changed in it is undone first. What the dice decided stands."
            onClick={async () => { setRetelling(true); try { await onRetell?.(); } finally { setRetelling(false); } }}>
            {retelling ? "Retelling..." : "Tell it again"}
          </button>}
          {canRetell && phase === "ready" && !noting && <button type="button" className="link-button retell-note-toggle"
            disabled={retelling} onClick={() => setNoting(true)}>With a note</button>}
          {onTakeBack && answeredMove && phase === "ready" && <button type="button" className="secondary retell-button" disabled={retelling}
            title="Didn't mean that? Undo your last move, with everything it cost or brought, and get it back in the box to change. What the dice decided stands."
            onClick={async () => { setRetelling(true); try { await onTakeBack(); } finally { setRetelling(false); } }}>
            Take back my move
          </button>}
          {onlyOpening && phase === "ready" && <button type="button" className="secondary retell-button" disabled={retelling}
            title="Not grabbed by this start? The GM opens the adventure a different way."
            onClick={async () => { setRetelling(true); try { await onNewOpening?.(); } finally { setRetelling(false); } }}>
            {retelling ? "Starting over..." : "Try another opening"}
          </button>}
        </div>
      </div>
      {canRetell && phase === "ready" && noting && <div className="retell-note">
        <label><span>What should the GM do differently?</span>
          <input value={note} maxLength={300} placeholder="e.g. Mara should be friendlier; less gore" onChange={(event) => setNote(event.target.value)} /></label>
        <button type="button" className="secondary" onClick={() => { setNoting(false); setNote(""); }}>Cancel</button>
        <button type="button" className="secondary" disabled={retelling || !note.trim()}
          onClick={async () => { setRetelling(true); try { await onRetell?.(note.trim()); } finally { setRetelling(false); setNoting(false); setNote(""); } }}>Retell with this note</button>
      </div>}
      <div className="scene-content" ref={contentRef} tabIndex={0} role="region" aria-label="The story so far">
        {recap}
        {featured ? (
          formatSceneText(featured.speaker === "DM" ? asTold(featured.content) : featured.content).map((paragraph, index) => (
            <StoryParagraph key={`${paragraph.slice(0, 24)}-${index}`} text={paragraph} papers={streaming ? undefined : papers} />
          ))
        ) : (
          <p>Describe what your character does to begin.</p>
        )}
      </div>
      {!streaming && <RuleNotes notes={ruleNotes(turns)} />}
    </section>
  );
}

function timelineName(speaker: string): string {
  if (speaker === "DM") return "Game Master";
  if (speaker === "Roll") return "Dice";
  if (speaker === "System") return "Rules";
  return speaker === "Player" ? "You" : speaker;
}

function rollName(roll: PendingRoll): string {
  return /sav/i.test(`${roll.ability} ${roll.skill ?? ""}`) ? checkTitle(roll.ability, roll.skill) : roll.skill || roll.ability;
}

function speakerName(speaker: string): string {
  if (speaker === "DM") return "The Game Master";
  if (speaker === "Player") return "You";
  if (speaker === "System") return "The rules";
  return speaker;
}

/** System notes written after the latest narration: what the rules did this turn. */
/** What the game itself has done since the GM last spoke. On a long road that's a lot: the newest stays in sight. */
function RuleNotes({ notes }: { notes: Turn[] }) {
  const list = useRef<HTMLUListElement>(null);
  const last = notes[notes.length - 1]?.id;
  useEffect(() => { if (list.current) list.current.scrollTop = list.current.scrollHeight; }, [last]);
  if (!notes.length) return null;
  return (
    <ul className="rule-notes" ref={list} tabIndex={0} aria-label="What the rules did this turn">
      {notes.map((turn) => <li key={turn.id}><Told>{turn.content}</Told></li>)}
    </ul>
  );
}

function ruleNotes(turns: Turn[]): Turn[] {
  const lastDm = turns.map((turn) => turn.speaker).lastIndexOf("DM");
  return lastDm < 0 ? [] : turns.slice(lastDm + 1).filter((turn) => turn.speaker === "System");
}

function heroInspired(characters: CampaignDetail["characters"]): boolean {
  const hero = characters.find((character) => character.role === "protagonist");
  if (!hero) return false;
  try {
    return JSON.parse(hero.resources_json || "{}").inspiration === true;
  } catch {
    return false;
  }
}

const OWN_DICE_KEY = "tavernlight.ownDice";

/** What a GM tells the table about a foe: how hurt it looks, never its numbers. */
function enemyHealth(combatant: { current_hp: number; max_hp: number; defeated?: boolean; fate?: string }): string {
  if (combatant.fate === "knocked out") return "Out cold";
  if (combatant.fate === "fled") return "Fled";
  if (combatant.defeated || combatant.current_hp <= 0) return "Down";
  const share = combatant.current_hp / Math.max(1, combatant.max_hp);
  if (share >= 1) return "Unhurt";
  if (share > 0.5) return "Hurt";
  if (share > 0.25) return "Bloodied";
  return "Near death";
}

function RollPrompt({
  pendingRoll,
  streaming,
  inspired,
  luck = 0,
  foreseen = [],
  onResolve,
  onSetAside
}: {
  pendingRoll: PendingRoll;
  streaming: boolean;
  inspired: boolean;
  luck?: number;
  foreseen?: number[];
  onResolve: (useInspiration?: boolean, manualRolls?: number[], portent?: number) => Promise<void>;
  onSetAside?: () => void;
}) {
  const resuming = pendingRoll.status === "resolved";
  const dice = /^(\d*)d(\d+)/i.exec(pendingRoll.formula);
  const d20 = /^1d20/i.test(pendingRoll.formula);
  const helpedBy = d20 ? pendingRoll.helped_by ?? "" : "";
  const hinderedBy = d20 ? pendingRoll.hindered_by ?? "" : "";
  const helped = Boolean(helpedBy) && !hinderedBy;
  const hindered = Boolean(hinderedBy) && !helpedBy;
  const count = dice ? Number(dice[1] || "1") + (helped || hindered ? 1 : 0) : 0;
  const sides = dice ? Number(dice[2]) : 0;
  const [ownDice, setOwnDiceState] = useState(() => {
    try { return localStorage.getItem(OWN_DICE_KEY) === "1"; } catch { return false; }
  });
  function setOwnDice(value: boolean) {
    setOwnDiceState(value);
    try {
      if (value) localStorage.setItem(OWN_DICE_KEY, "1");
      else localStorage.removeItem(OWN_DICE_KEY);
    } catch { /* storage unavailable */ }
  }
  const [values, setValues] = useState<string[]>(() => Array.from({ length: count }, () => ""));
  const numbers = values.map((value) => Number(value));
  const valid = count > 0 && values.length === count &&
    numbers.every((value, index) => values[index] !== "" && Number.isInteger(value) && value >= 1 && value <= sides);
  return (
    <Dialog titleId="dice-check-title" onClose={() => onSetAside?.()} className="dice-dialog">
      <div className="roll-prompt">
        <div className="roll-emblem">
          <Dice5 size={30} aria-hidden="true" />
        </div>
        <div className="roll-copy">
          <span className="eyebrow">{resuming ? "Saved Dice Check" : "Dice Check"}</span>
          <strong id="dice-check-title">
            {checkTitle(pendingRoll.ability, pendingRoll.skill)}
          </strong>
          <p>{pendingRoll.reason}</p>
          {(helpedBy || hinderedBy) && <p className={hindered ? "hindered-note" : "helped-note"}>{edgeNote(helpedBy, hinderedBy)}</p>}
          {(pendingRoll.boosts ?? []).length > 0 && <p className="helped-note">{pendingRoll.boosts!.join(", ")}</p>}
          {pendingRoll.narration && !pendingRoll.reason.toLowerCase().includes(pendingRoll.narration.toLowerCase()) && <small>{pendingRoll.narration}</small>}
          <p className="roll-words">
            {rollInWords(pendingRoll.formula, pendingRoll.dc, helped ? "helped" : hindered ? "hindered" : "", (pendingRoll.boosts ?? []).length > 0)}
          </p>
        </div>
        <div className="roll-target" aria-label="Roll target">
          <span>{pendingRoll.formula}</span>
          <span title="Difficulty Class: the total to reach">DC {pendingRoll.dc}</span>
        </div>
        <button type="button" onClick={() => void onResolve(false)} disabled={streaming}>
          {streaming ? <LoaderCircle className="spin" size={20} /> : <Dice5 size={20} />}
          {streaming ? "Resolving..." : resuming ? "Continue roll" : "Roll Dice"}
        </button>
        {(inspired || luck > 0) && !helpedBy && !resuming && d20 && (
          <button type="button" className="inspired-roll" onClick={() => void onResolve(true)} disabled={streaming}>
            <Sparkles size={18} aria-hidden="true" />
            {inspired ? "Roll with Inspiration (advantage)" : `Spend a luck point (${luck} left): advantage`}
          </button>
        )}
        {foreseen.length > 0 && !resuming && d20 && (
          <div className="foreseen" role="group" aria-label="Portent">
            <span>Or use what you foresaw:</span>
            {foreseen.map((value, index) => (
              <button key={index} type="button" className="secondary" onClick={() => void onResolve(false, undefined, value)} disabled={streaming}>
                {value}
              </button>
            ))}
          </div>
        )}
        {!resuming && count > 0 && count <= 10 && ownDice && (
          <div className="own-dice">
            {values.map((value, index) => (
              <input key={index} type="number" min={1} max={sides} inputMode="numeric" aria-label={`d${sides} result`}
                value={value} onChange={(event) => setValues(values.map((item, at) => at === index ? event.target.value : item))} />
            ))}
            <button type="button" className="secondary" disabled={!valid || streaming}
              onClick={() => void onResolve(false, numbers)}>Use my roll</button>
          </div>
        )}
        <div className="roll-links">
          {!resuming && count > 0 && count <= 10 && (
            <button type="button" className="link-button" onClick={() => setOwnDice(!ownDice)}>
              {ownDice ? "Let the app roll" : "I rolled my own dice"}
            </button>
          )}
          {onSetAside && !streaming && (
            <button type="button" className="link-button roll-later" onClick={onSetAside}>Not yet</button>
          )}
        </div>
      </div>
    </Dialog>
  );
}

/** Loads the list of paths once, for names on the Party sheet and the level 3 choice. */
function PathCatalogLoader<T>({ load, onLoaded }: { load?: () => Promise<T>; onLoaded: (value: T) => void }) {
  useEffect(() => {
    let live = true;
    load?.().then((paths) => { if (live) onLoaded(paths); }).catch(() => undefined);
    return () => { live = false; };
  }, [load, onLoaded]);
  return null;
}

const STYLE_LEVEL: Record<string, number> = { Fighter: 1, Paladin: 2, Ranger: 2 };

type SheetPicks = { fighting_style?: string; second_style?: string; subclass?: string; blade_in_hand?: boolean };

function readSheet(resourcesJson: string): SheetPicks {
  try { return JSON.parse(resourcesJson || "{}") as SheetPicks; } catch { return {}; }
}

function styleName(styles: PathOption[], resourcesJson: string): string {
  const sheet = readSheet(resourcesJson);
  return [sheet.fighting_style, sheet.second_style]
    .map((key) => styles.find((option) => option.key === key)?.name)
    .filter(Boolean).join(" and ");
}

function needsStyle(character: Character): boolean {
  const level = STYLE_LEVEL[character.character_class];
  if (level === undefined || character.level < level) return false;
  const sheet = readSheet(character.resources_json);
  // A Champion learns a second style at level 7.
  return !sheet.fighting_style || (sheet.subclass === "champion" && character.level >= 7 && !sheet.second_style);
}

/** The weapons to choose from: a Soulknife can always make a blade of thought. */
function weaponEntries(character: Character): string[] {
  const pack = readStringList(character.inventory_json);
  const sheet = readSheet(character.resources_json);
  if (sheet.subclass !== "soulknife" || character.level < 3) return pack;
  return sheet.blade_in_hand === false ? [...pack, "psychic blade"] : ["psychic blade", ...pack];
}

function magicWeapons(card?: MagicCard): string[] {
  return Object.entries(card?.items ?? {}).filter(([, item]) => item.kind === "weapon" || item.kind === "staff").map(([name]) => name);
}

function heroAc(character: Character, magicAc?: Record<string, number>): number {
  const magic = magicAc?.[String(character.id)];
  return character.armor_class + (magic ?? magicArmor(readStringList(character.inventory_json)));
}

export function PartyPanel({ characters, fallen, onSpendAbilityIncrease, onDownloadSheet, onKeep, onLoadHealing, onHeal, inFight, onLoadSubclasses, onChooseSubclass, heroPaths = {}, heroClasses = {}, heroFolk = {}, heroFeats = {}, onChoosePath, onClassAct, featChoices = {}, spellcasting = {}, onChooseSpells, onSetReaction, onCopyScroll, onTakeFeat, onPickSkill, onLoadStyles, onChooseStyle, onLoadRevive, onRevive, onWield, onAttune, onUseItem, onSetOrders, onPlayAs, onGive, onDrop, portraitUrl, onUploadPortrait, onRemovePortrait, features = {}, skillSheets = {}, armor = {}, untrained = {}, magicAc, magic = {}, onPickLanguage, languages = {} }: {
  magicAc?: Record<string, number>;
  magic?: Record<string, MagicCard>;
  armor?: Record<string, string>;
  untrained?: Record<string, string[]>;
  portraitUrl?: (characterId: number) => string | undefined;
  onUploadPortrait?: (characterId: number, file: File) => Promise<void>;
  onRemovePortrait?: (characterId: number) => Promise<void>;
  onSetOrders?: (characterId: number, orders: string) => Promise<void>;
  onPlayAs?: (characterId: number) => Promise<void>;
  onGive?: (characterId: number, item: string, amount: number, to: number) => Promise<void>;
  onDrop?: (characterId: number, item: string, amount: number) => Promise<void>;
  features?: Record<string, string[]>;
  skillSheets?: Record<string, { bonuses: Record<string, number>; expertise: string[] }>;
  onLoadRevive?: () => Promise<ReviveOption[]>;
  onRevive?: (fallenId: number, casterId: number) => Promise<string>;
  featChoices?: Record<string, FeatChoices>;
  onPickSkill?: PickSkill;
  languages?: Record<string, LanguageSheet>;
  onPickLanguage?: (characterId: number, language: string) => Promise<unknown>;
  spellcasting?: Record<string, SpellCard>;
  onChooseSpells?: (characterId: number, choice: SpellChoice) => Promise<void>;
  onSetReaction?: (characterId: number, spell: string, on: boolean) => Promise<void>;
  onCopyScroll?: (characterId: number, spell: string) => Promise<void>;
  onTakeFeat?: TakeFeat;
  onLoadStyles?: () => Promise<PathOption[]>;
  onChooseStyle?: (characterId: number, style: string) => Promise<void>;
  onWield?: (characterId: number, item: string) => Promise<void>;
  onAttune?: (characterId: number, item: string, on: boolean) => Promise<void>;
  onUseItem?: (characterId: number, item: string, choice?: string) => Promise<void>;
  onLoadSubclasses?: () => Promise<PathCatalog>;
  heroPaths?: Record<string, HeroPath>;
  heroClasses?: Record<string, HeroPath>;
  heroFolk?: Record<string, HeroPath>;
  heroFeats?: Record<string, HeroPath>;
  onChoosePath?: (characterId: number, choice: string, picks: string[]) => Promise<void>;
  onClassAct?: (characterId: number, act: string) => Promise<void>;
  onChooseSubclass?: (characterId: number, subclass: string) => Promise<void>;
  characters: Character[];
  fallen: FallenHero[];
  onLoadHealing?: () => Promise<HealOption[]>;
  onHeal?: (healerId: number, method: string, targetId: number) => Promise<string>;
  inFight?: boolean;
  onSpendAbilityIncrease?: (characterId: number, abilities: string[]) => Promise<void>;
  onDownloadSheet?: (characterId: number, name: string) => Promise<void>;
  onKeep?: (characterId: number) => Promise<string>;
}) {
  const [paths, setPaths] = useState<PathCatalog>({});
  const [styles, setStyles] = useState<PathOption[]>([]);
  return (
    <section className="rail-panel">
      <div className="rail-title">
        <Shield size={16} aria-hidden="true" />
        <span>Party</span>
      </div>
      <PathCatalogLoader load={onLoadSubclasses} onLoaded={setPaths} />
      <PathCatalogLoader load={onLoadStyles} onLoaded={setStyles} />
      {onLoadHealing && onHeal && !inFight && <PatchUp heroes={characters} load={onLoadHealing} onHeal={onHeal} />}
      <div className="party">
        {characters.length === 0 && <p className="hint">No heroes joined this campaign.</p>}
        {characters.map((character) => (
          <article key={character.id}>
            <Portrait name={character.name} src={portraitUrl?.(character.id)}
              onUpload={onUploadPortrait ? (file) => onUploadPortrait(character.id, file) : undefined}
              onRemove={onRemovePortrait ? () => onRemovePortrait(character.id) : undefined} />
            <Shield size={18} aria-hidden="true" />
            <h2><ClassIcon characterClass={character.character_class} size={18} /> {character.name}</h2>
            <p>
              Level {character.level} {character.ancestry} {character.character_class}
              {pathName(paths, character.character_class, character.resources_json) &&
                ` (${pathName(paths, character.character_class, character.resources_json)})`} · {character.role === "protagonist" ? "your hero" : character.role}
            </p>
            {character.role === "protagonist" && character.level >= 3 && onChooseSubclass && paths[character.character_class] &&
              !pathName(paths, character.character_class, character.resources_json) && (
              <SubclassChoice name={character.name} options={paths[character.character_class]!}
                onChoose={(key) => onChooseSubclass(character.id, key)} />
            )}
            {character.role === "protagonist" && character.level < 3 && paths[character.character_class] &&
              <PathsAhead options={paths[character.character_class]!} />}
            {heroPaths[String(character.id)] && (
              <PathCard name={character.name} card={heroPaths[String(character.id)]!} inFight={Boolean(inFight)}
                mine={character.role === "protagonist"}
                onChoose={onChoosePath && ((choice, picks) => onChoosePath(character.id, choice, picks))} />
            )}
            {heroClasses[String(character.id)] && (
              <PathCard name={character.name} card={heroClasses[String(character.id)]!} of="class" inFight={Boolean(inFight)}
                mine={character.role === "protagonist"}
                onChoose={onChoosePath && ((choice, picks) => onChoosePath(character.id, choice, picks))}
                onAct={onClassAct && ((act) => onClassAct(character.id, act))} />
            )}
            {heroFolk[String(character.id)] && (
              <PathCard name={character.name} card={heroFolk[String(character.id)]!} of="folk" inFight={Boolean(inFight)}
                mine={character.role === "protagonist"}
                onChoose={onChoosePath && ((choice, picks) => onChoosePath(character.id, choice, picks))} />
            )}
            {heroFeats[String(character.id)] && (
              <PathCard name={character.name} card={heroFeats[String(character.id)]!} of="feat" inFight={Boolean(inFight)}
                mine={character.role === "protagonist"}
                onChoose={onChoosePath && ((choice, picks) => onChoosePath(character.id, choice, picks))} />
            )}
            {styleName(styles, character.resources_json) && <small className="style-line">{styleName(styles, character.resources_json)} style</small>}
            {character.role === "protagonist" && onChooseStyle && styles.length > 0 && needsStyle(character) && (
              <SubclassChoice name={character.name} legend={`Choose ${character.name}'s fighting style`}
                options={styles.filter((style) => !style.only_for || style.only_for === character.character_class)}
                action="Use this style" onChoose={(key) => onChooseStyle(character.id, key)} />
            )}
            <small title={heroAc(character, magicAc) > character.armor_class ? `${character.armor_class} + ${heroAc(character, magicAc) - character.armor_class} from magic items` : undefined}>
              HP {character.current_hp}/{character.max_hp} · AC {heroAc(character, magicAc)}{armor[String(character.id)] ? ` (${armor[String(character.id)]})` : ""}
            </small>
            <div className="hp-track" role="img" aria-label={`${character.current_hp} of ${character.max_hp} hit points`}>
              <span style={{ width: `${Math.max(0, Math.min(100, character.current_hp / character.max_hp * 100))}%` }} />
            </div>
            {readConditions(character.conditions_json).length > 0 && (
              <ul className="condition-chips" aria-label={`${character.name}'s conditions`}>
                {readConditions(character.conditions_json).map((condition) => (
                  <li key={condition} title={describeCondition(condition, exhaustionLevel(character.resources_json, character.conditions_json))}>{conditionName(condition, exhaustionLevel(character.resources_json, character.conditions_json))}</li>
                ))}
              </ul>
            )}
            <dl className="ability-grid">
              {([["STR", "strength"], ["DEX", "dexterity"], ["CON", "constitution"],
                ["INT", "intelligence"], ["WIS", "wisdom"], ["CHA", "charisma"]] as const).map(([label, ability]) => {
                const raised = magic[String(character.id)]?.boosted[ability];
                return <div key={label} data-boosted={raised !== undefined || undefined}
                  title={raised !== undefined ? `${character[ability]} by nature, ${raised} with magic` : undefined}>
                  <dt>{label}</dt><dd>{raised ?? character[ability]}</dd></div>;
              })}
            </dl>
            <LevelChoices character={character} choices={featChoices[String(character.id)]} onSpend={onSpendAbilityIncrease} onTakeFeat={onTakeFeat} onPickSkill={onPickSkill} />
            <Languages name={character.name} sheet={languages[String(character.id)]}
              onChoose={onPickLanguage ? (language) => onPickLanguage(character.id, language) : undefined} />
            <details><summary>Skills and saves</summary>
              <SkillsList character={character} sheet={skillSheets[String(character.id)]} />
            </details>
            {(features[String(character.id)]?.length ?? 0) > 0 && <details><summary>Feats and the rest</summary>
              <ul className="feature-list" aria-label={`${character.name}'s features`}>
                {features[String(character.id)]!.map((feature) => <li key={feature}>{feature}</li>)}
              </ul>
            </details>}
            {onPlayAs && character.role !== "protagonist" && character.current_hp > 0 && <button type="button" className="secondary play-as"
              title={`You become ${character.name}, and your hero comes along as a companion. You can change back whenever you like, except in a fight.`}
              onClick={() => void onPlayAs(character.id)}><Drama size={15} aria-hidden="true" /> Play {character.name.split(" ")[0]}</button>}
            {onSetOrders && character.role !== "protagonist" && <label className="orders-field">
              <span>Orders in a fight</span>
              <select aria-label={`Orders for ${character.name}`} value={ordersOf(character.resources_json)}
                onChange={(event) => void onSetOrders(character.id, event.target.value)}>
                <option value="all_out">Go all out</option>
                <option value="hold_magic">Hold their magic (heal only the fallen)</option>
              </select>
            </label>}
            {spellcasting[String(character.id)] && onChooseSpells && onSetReaction && onCopyScroll && (
              <SpellBook name={character.name} characterClass={character.character_class} card={spellcasting[String(character.id)]!} inFight={Boolean(inFight)}
                onChoose={(choice) => onChooseSpells(character.id, choice)} onReaction={(spell, on) => onSetReaction(character.id, spell, on)}
                onCopy={(spell) => onCopyScroll(character.id, spell)} />
            )}
            {magic[String(character.id)] && onAttune && onUseItem && <MagicItems name={character.name} card={magic[String(character.id)]!} inFight={Boolean(inFight)}
              onAttune={(item, on) => onAttune(character.id, item, on)} onUse={(item, choice) => onUseItem(character.id, item, choice)} />}
            <details><summary>Inventory & resources</summary>
              {onWield && <WeaponPicker name={character.name} entries={weaponEntries(character)} untrained={untrained[String(character.id)] ?? []}
                magic={magicWeapons(magic[String(character.id)])}
                inFight={Boolean(inFight)} onWield={(item) => onWield(character.id, item)} />}
              <InventoryGrid entries={readStringList(character.inventory_json)} magic={magic[String(character.id)]} />
              {onGive && !inFight && <GiveForm name={character.name} entries={readStringList(character.inventory_json)}
                others={characters.filter((other) => other.id !== character.id).map((other) => ({ id: other.id, name: other.name }))}
                onGive={(item, amount, to) => onGive(character.id, item, amount, to)}
                onDrop={onDrop ? (item, amount) => onDrop(character.id, item, amount) : undefined} />}
              <SheetResources json={character.resources_json} />
            </details>
            {onDownloadSheet && (
              <button type="button" className="link-button sheet-download" aria-label={`Download sheet: ${character.name}`}
                onClick={() => void onDownloadSheet(character.id, character.name)}>Download sheet</button>
            )}
            {onKeep && !inFight && character.role !== "protagonist" && !isHired(character.resources_json) && <KeepButton name={character.name} onKeep={() => onKeep(character.id)} />}
          </article>
        ))}
      </div>
      {fallen.length > 0 && <>
        <div className="rail-title"><Skull size={16} aria-hidden="true" /><h3>Fallen</h3></div>
        {onLoadRevive && onRevive && <ReviveOffer key={fallen.length} load={onLoadRevive} onRevive={onRevive} />}
        <div className="party">
          {fallen.map((hero) => (
            <article key={`${hero.name}-${hero.died_at}`} className="fallen-entry">
              <Skull size={18} aria-hidden="true" />
              <h2>{hero.name}</h2>
              <p>Level {hero.level} {hero.ancestry} {hero.character_class}</p>
              <small>{hero.cause} · {hero.place}</small>
            </article>
          ))}
        </div>
      </>}
    </section>
  );
}

/** The player's private notes. The GM never sees them. */
function NotesPanel({ value, onSave }: { value: string; onSave?: (text: string) => Promise<void> }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  if (!onSave) return null;
  return (
    <section className="rail-panel notes-panel">
      <PanelTitle id="notes" icon={<NotebookPen size={16} aria-hidden="true" />}>My notes</PanelTitle>
      <label>
        <textarea aria-label="My notes" value={text} maxLength={10000} rows={5}
          placeholder="Clues, names, plans… only you see these." onChange={(event) => setText(event.target.value)} />
      </label>
      <button type="button" disabled={text === value} onClick={() => void onSave(text)}>Save notes</button>
    </section>
  );
}

/** Companions can go on to a tale of their own. */
function KeepButton({ name, onKeep }: { name: string; onKeep: () => Promise<string> }) {
  const [said, setSaid] = useState("");
  return <>
    <button type="button" className="link-button sheet-download" title="Puts them in your Hero Library as they are now"
      onClick={() => { onKeep().then(setSaid, (reason: unknown) => setSaid(String((reason as Error)?.message ?? reason))); }}>Keep {name.split(" ")[0]} for another adventure</button>
    {said && <small role="status">{said}</small>}
  </>;
}

const JOURNAL_SECTIONS: [string, string][] = [
  ["journal-world", "World"], ["journal-town", "In town"], ["journal-people", "People"], ["journal-money", "Money"], ["journal-land", "Land"],
  ["journal-places", "Places"], ["journal-table", "Your table"], ["journal-story", "Story"], ["journal-foes", "Foes"], ["journal-log", "Log"]
];

/** The panel each jump lands on, so that it isn't folded when you get there. */
const FIRST_PANEL: Record<string, string> = {
  "journal-world": "world", "journal-table": "ask", "journal-story": "story", "journal-foes": "foes", "journal-log": "timeline"
};

/** Quick jumps down the long Journal. */
function JournalJumps({ hidden = [] }: { hidden?: string[] }) {
  return (
    <nav className="journal-jumps" aria-label="Journal sections">
      {JOURNAL_SECTIONS.filter(([id]) => !hidden.includes(id)).map(([id, label]) => (
        <button key={id} type="button" className="chip-button"
          onClick={() => {
            unfold(FIRST_PANEL[id] ?? "");
            document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
          }}>{label}</button>
      ))}
    </nav>
  );
}

/** Session zero, kept up to date: more of what the player enjoys, and the hero's own goal. */
/** What they'd like more of, for whoever knows what they want to be and not how to say it. */
const KINDS_OF_HERO: [string, string][] = [
  ["Talker", "chances to talk, bargain and lie my way out of trouble"], ["Thief", "things worth stealing and ways to do it unseen"],
  ["Fighter", "good fights with a reason"], ["Detective", "mysteries with real clues"], ["Explorer", "strange places with secrets in them"],
  ["Helper", "people who need help and remember it"], ["Villain", "offers that only a bad person would take"], ["Clown", "situations that get sillier"],
];

function WishesPanel({ more, goal, hero, spoken, onSaveMore, onSaveGoal, onSaveSpoken }: {
  hero: string;
  spoken: string;
  onSaveSpoken?: (word: string) => Promise<void>;
  more: string;
  goal: string;
  onSaveMore?: (text: string) => Promise<void>;
  onSaveGoal?: (text: string) => Promise<void>;
}) {
  const [moreText, setMoreText] = useState(more);
  const [goalText, setGoalText] = useState(goal);
  useEffect(() => setMoreText(more), [more]);
  useEffect(() => setGoalText(goal), [goal]);
  if (!onSaveMore || !onSaveGoal) return null;
  return (
    <section className="rail-panel avoid-panel wishes-panel">
      <PanelTitle id="wishes" icon={<Heart size={16} aria-hidden="true" />}>Your wishes</PanelTitle>
      <label>
        <span>More of this, please</span>
        <input aria-label="More of this, please" value={moreText} maxLength={300}
          placeholder="e.g. puzzles, haunted places, banter with companions" onChange={(event) => setMoreText(event.target.value)} />
      </label>
      <div className="wish-chips" role="group" aria-label="What kind of hero">{KINDS_OF_HERO.map(([name, wish]) => {
        const on = moreText.includes(wish);
        return <button type="button" key={name} aria-pressed={on} title={wish}
          onClick={() => setMoreText((now) => (on ? now.replace(wish, "") : [now.trim().replace(/[,;]$/, ""), wish].filter(Boolean).join(", ")).replace(/(^|, )(?:, )+/g, "$1").replace(/^, |, $/g, "").slice(0, 300))}>{name}</button>;
      })}</div>
      <button type="button" disabled={moreText === more} aria-label="Save more of this" onClick={() => void onSaveMore(moreText)}>Save</button>
      <label>
        <span>My hero's own goal</span>
        <input aria-label="My hero's own goal" value={goalText} maxLength={300}
          placeholder="e.g. Find my missing brother" onChange={(event) => setGoalText(event.target.value)} />
      </label>
      <small>The GM offers more of what you enjoy when it fits, and now and then lets a hint toward your goal turn up.</small>
      <button type="button" disabled={goalText === goal} onClick={() => void onSaveGoal(goalText)}>Save goal</button>
      {onSaveSpoken && <label>
        <span>People speak of {hero} as</span>
        <select aria-label={`People speak of ${hero} as`} value={spoken} onChange={(event) => void onSaveSpoken(event.target.value)}>
          <option value="">whatever they like</option>
          <option value="she">she (madam, miss)</option>
          <option value="he">he (sir)</option>
          <option value="they">they (friend)</option>
        </select>
      </label>}
    </section>
  );
}

/** Lines and veils: topics the player wants kept out of their game. */
function AvoidPanel({ value, onSave }: { value: string; onSave?: (text: string) => Promise<void> }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  if (!onSave) return null;
  return (
    <section className="rail-panel avoid-panel">
      <PanelTitle id="avoid" icon={<Ban size={16} aria-hidden="true" />}>Keep out</PanelTitle>
      <label>
        <span>Keep out of my game</span>
        <input aria-label="Keep out of my game" value={text} maxLength={500}
          placeholder="e.g. spiders, harm to animals" onChange={(event) => setText(event.target.value)} />
      </label>
      <small>The GM will never include these, not even as a hint. Separate topics with commas.</small>
      <button type="button" disabled={text === value} onClick={() => void onSave(text)}>Save</button>
    </section>
  );
}

function WorldPanel({ detail, mutationPending, interactionBlocked, onRest, onDowntime, bench, market, onForage, onSetPlotPull, onTurnThePage, onChooseAdventure, onAbandonQuest, onTakeUpQuest, onForgetPerson, onSeek }: {
  onTakeUpQuest?: (questId: number) => Promise<void>;
  onSeek?: (move: string) => void;
  onForage?: () => Promise<void>;
  onAbandonQuest?: (questId: number) => Promise<void>;
  onForgetPerson?: (name: string) => Promise<void>;
  onSetPlotPull?: (pull: PlotPull) => Promise<void>;
  onTurnThePage?: () => Promise<void>;
  onChooseAdventure?: () => void;
  bench?: BenchApi;
  onDowntime?: (activity: DowntimeActivity, days: number, topic: string) => Promise<void>;
  market?: MarketHandlers;
  detail: CampaignDetail;
  mutationPending: string | null;
  interactionBlocked: boolean;
  onRest: (kind: "short" | "long", hitDice?: number) => Promise<void>;
}) {
  const activeQuests = detail.quests.filter((quest) => quest.status === "active");
  const finishedQuests = detail.quests.filter((quest) => quest.status === "complete");
  const drawer = new Set(detail.quests_aside ?? []);
  const quietQuests = detail.quests.filter((quest) => quest.status === "failed" && drawer.has(quest.id));
  const failedQuests = detail.quests.filter((quest) => quest.status === "failed" && !drawer.has(quest.id));
  const [givingUp, setGivingUp] = useState<number | null>(null);
  const [confirmation, setConfirmation] = useState<{ kind: "short" | "long" } | null>(null);
  const [hitDice, setHitDice] = useState(1);
  const [planningDowntime, setPlanningDowntime] = useState(false);
  const [shopping, setShopping] = useState(false);
  return (
    <section className="rail-panel">
      <PanelTitle id="world" icon={<MapPin size={16} aria-hidden="true" />}>World</PanelTitle>
      <dl className="world-grid">
        <dt>Location</dt>
        <dd>{detail.world_state.current_location}</dd>
        {detail.clock && (
          <>
            <dt>When</dt>
            <dd>Day {detail.clock.day} · {detail.clock.time}{detail.clock.weather ? ` · ${detail.clock.weather}` : ""}</dd>
          </>
        )}
        <dt>Objective</dt>
        <dd>{detail.world_state.active_objective}</dd>
        {(detail.adventure || onChooseAdventure) && (
          <>
            <dt>Adventure</dt>
            <dd className="adventure-row">
              <AdventureRow adventure={detail.adventure ?? null} disabled={mutationPending !== null || interactionBlocked}
                onSetPlotPull={onSetPlotPull} onTurnThePage={onTurnThePage} onChoose={onChooseAdventure} />
            </dd>
          </>
        )}
        <dt>Scene</dt>
        <dd>{detail.world_state.scene_summary || detail.campaign.setting}</dd>
        {activeQuests.length > 0 && (
          <>
            <dt>Quests</dt>
            <dd>
              <ul className="quest-list">
                {activeQuests.map((quest) => (
                  <li key={quest.id}><strong>{quest.title}</strong><span>{quest.objective}</span>
                    <QuestClues mystery={detail.mysteries?.find((one) => one.title === quest.title)} />
                    {onSeek && givingUp !== quest.id && <button type="button" className="link-button" aria-label={`Work on it: ${quest.title}`}
                      onClick={() => onSeek(`I work on the quest: ${quest.title}.`)}>Work on it</button>}
                    {onAbandonQuest && (givingUp === quest.id
                      ? <span className="quest-give-up">
                        <button type="button" className="secondary" onClick={() => setGivingUp(null)}>Keep it</button>
                        <button type="button" disabled={mutationPending !== null || interactionBlocked}
                          aria-label={`Yes, give up ${quest.title}`}
                          onClick={() => { setGivingUp(null); void onAbandonQuest(quest.id); }}>Yes, give up</button>
                      </span>
                      : <button type="button" className="link-button" disabled={mutationPending !== null || interactionBlocked}
                        onClick={() => setGivingUp(quest.id)} aria-label={`Give up ${quest.title}`}>Give up</button>)}
                  </li>
                ))}
              </ul>
            </dd>
          </>
        )}
        {(detail.npcs?.length ?? 0) > 0 && (
          <>
            <dt>People</dt>
            <dd>
              <ul className="people-list" aria-label="People you've met">
                {detail.npcs?.map((npc) => (
                  <li key={npc.name}>
                    <strong>{npc.name}</strong>
                    <span className={`attitude attitude-${npc.attitude}`}>
                      {npc.attitude.charAt(0).toUpperCase() + npc.attitude.slice(1)}
                    </span>
                    {npc.note && <small>{npc.note}</small>}
                    {onSeek && <button type="button" className="link-button" aria-label={`Talk to ${npc.name}`}
                      onClick={() => onSeek(`I seek out ${npc.name} to talk.`)}>Talk</button>}
                    {onForgetPerson && <button type="button" className="icon-button" aria-label={`Forget ${npc.name}`}
                      title="Not someone you've met? Take them off the list." onClick={() => void onForgetPerson(npc.name)}><X size={14} /></button>}
                  </li>
                ))}
              </ul>
            </dd>
          </>
        )}
        {(detail.factions?.length ?? 0) > 0 && (
          <>
            <dt>Groups</dt>
            <dd>
              <ul className="people-list" aria-label="Groups and how they regard you">
                {detail.factions?.map((group) => (
                  <li key={group.name}>
                    <strong>{group.name}</strong>
                    <span className={`attitude attitude-${group.attitude}`}>
                      {group.attitude.charAt(0).toUpperCase() + group.attitude.slice(1)}
                    </span>
                    {group.notes.length > 0 && <small>{group.notes[group.notes.length - 1]}</small>}
                  </li>
                ))}
              </ul>
            </dd>
          </>
        )}
        <dt>Progress</dt>
        <dd>
          {milestoneLabel(detail.campaign.milestone_points)}
          {finishedQuests.length > 0 && <small className="quest-done">Completed: {finishedQuests.map((quest) => quest.title).join(", ")}</small>}
          <TruthsTold mysteries={detail.mysteries ?? []} />
          {quietQuests.length > 0 && <details className="quests-quiet"><summary>Put away: {quietQuests.length} that went quiet</summary>
            <ul className="quest-list">{quietQuests.map((quest) => <li key={quest.id}><strong>{quest.title}</strong>
              {onTakeUpQuest && <button type="button" className="link-button" disabled={mutationPending !== null || interactionBlocked} aria-label={`Take up again: ${quest.title}`}
                onClick={() => void onTakeUpQuest(quest.id)}>Take it up again</button>}</li>)}</ul></details>}
          {failedQuests.length > 0 && <small className="quest-done">Failed or given up: {failedQuests.map((quest) => quest.title).join(", ")}</small>}
        </dd>
      </dl>
      {detail.encounter?.status !== "active" && (
        <div className="rest-actions">
          <button type="button" disabled={mutationPending !== null || interactionBlocked} onClick={() => setConfirmation({ kind: "short" })}>
            {mutationPending === "rest-short" ? "Resting..." : "Short Rest"}
          </button>
          <button type="button" disabled={mutationPending !== null || interactionBlocked} onClick={() => setConfirmation({ kind: "long" })}>
            {mutationPending === "rest-long" ? "Resting..." : "Long Rest"}
          </button>
          {onDowntime && (detail.can_downtime ?? detail.safe_place) && <button type="button" disabled={mutationPending !== null || interactionBlocked}
            onClick={() => setPlanningDowntime(true)}>
            {mutationPending === "downtime" ? "Passing the days..." : "Downtime"}
          </button>}
          {market && detail.shop && <button type="button" disabled={mutationPending !== null || interactionBlocked}
            title={`${detail.shop.name}: buy and sell at book prices`} onClick={() => setShopping(true)}>{detail.shop.label}</button>}
          {market && !detail.shop && !detail.in_the_wild && onSeek && <button type="button" disabled={mutationPending !== null || interactionBlocked}
            title="Nobody here is selling. The Market opens once you're at a shop, a market or an inn."
            onClick={() => onSeek(LOOK_FOR_A_SHOP)}>Look for a shop</button>}
          {onForage && detail.in_the_wild && <button type="button" disabled={mutationPending !== null || interactionBlocked || Boolean(detail.foraged_today)}
            title={detail.foraged_today ? "Already searched for food today" : "Your best survivor spends a few hours looking for food (Survival check, once a day)"}
            onClick={() => void onForage()}>
            {mutationPending === "forage" ? "Foraging..." : "Forage"}
          </button>}
          {detail.in_the_wild && <small className={`ration-note${(detail.rations ?? 0) === 0 ? " empty" : ""}`}>
            {(detail.rations ?? 0) > 0
              ? `Out here, a long rest eats a ration each. Your party carries ${detail.rations}.`
              : "Out here, a long rest eats a ration each, and your party has none: whoever goes hungry makes a Constitution save or gains a level of exhaustion."}
          </small>}
        </div>
      )}
      {shopping && market && <MarketDialog load={market.load} onBuy={market.buy} onSell={market.sell}
        onClose={() => { setShopping(false); void market.done(); }} />}
      {planningDowntime && onDowntime && <DowntimeDialog bench={bench} onClose={() => setPlanningDowntime(false)}
        onSpend={(activity, days, topic) => { setPlanningDowntime(false); void onDowntime(activity, days, topic); }} />}
      {confirmation && <Dialog titleId="confirm-world-action" onClose={() => setConfirmation(null)} className="confirm-dialog">
        <div className="modal-head"><div><span className="eyebrow">Confirm action</span>
          <h2 id="confirm-world-action">{`Take a ${confirmation.kind} rest?`}</h2></div>
          <button type="button" className="icon-button" onClick={() => setConfirmation(null)} aria-label="Cancel action"><X size={17} /></button></div>
        <p className="dialog-copy">{confirmation.kind === "short" ? "The party will spend one hit die where available and recover class resources." : "The party will recover fully and wake the next morning. Outside an inn, town or other safe place, there is a 1-in-6 chance something interrupts the night."}</p>
        {confirmation.kind === "short" && <label className="rest-dice-field"><span>Hit dice to spend per eligible hero</span>
          <select value={hitDice} onChange={(event) => setHitDice(Number(event.target.value))}>
            {[0, 1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value}</option>)}
          </select></label>}
        <div className="modal-actions"><button type="button" className="secondary" onClick={() => setConfirmation(null)}>Cancel</button>
          <button type="button" className="primary inline-primary" onClick={() => {
            const current = confirmation; setConfirmation(null);
            void onRest(current.kind, current.kind === "short" ? hitDice : 0);
          }}>Confirm</button></div>
      </Dialog>}
    </section>
  );
}

export function QuickActions({
  onward = "",
  choices,
  selectedAction,
  disabled,
  onSelect,
  onNewIdeas
}: {
  /** The idea that leads into the next chapter of an adventure. */
  onward?: string;
  choices: string[];
  selectedAction: string;
  disabled: boolean;
  onSelect: (value: string) => void;
  onNewIdeas?: () => Promise<void>;
}) {
  const [thinking, setThinking] = useState(false);
  const actions = choices.map(cleanChoiceText).filter(Boolean);
  const leadsOn = (text: string) => Boolean(onward) && text === cleanChoiceText(onward);
  const refresh = async () => {
    if (!onNewIdeas) return;
    setThinking(true);
    try { await onNewIdeas(); } finally { setThinking(false); }
  };
  return (
    <section className="quick-actions" aria-label="Suggested actions">
      <div className="quick-title">
        <Sparkles size={16} aria-hidden="true" />
        <span>Suggested actions</span>
        <small>{actions.length ? "Choose one to edit" : "Type your own move, or ask for ideas"}</small>
        {onNewIdeas && (
          <button type="button" className="secondary new-ideas" disabled={disabled || thinking} onClick={() => void refresh()}
            title="Ask the GM for different suggestions that fit the scene">
            <RefreshCw size={14} aria-hidden="true" className={thinking ? "spinning" : undefined} />
            {thinking ? "Thinking..." : "New ideas"}
          </button>
        )}
      </div>
      {actions.map((text) => (
        <button type="button" key={text} disabled={disabled} onClick={() => onSelect(text)}
          className={[cleanChoiceText(selectedAction) === text && "selected", leadsOn(text) && "onward"].filter(Boolean).join(" ")}
          title={leadsOn(text) ? "This leads into the next chapter" : undefined}
          aria-pressed={cleanChoiceText(selectedAction) === text}>
          {cleanChoiceText(selectedAction) === text ? <Check size={15} aria-hidden="true" /> : leadsOn(text) ? <BookOpen size={15} aria-hidden="true" /> : <Sparkles size={15} aria-hidden="true" />}
          {leadsOn(text) ? <span>{text}<small>The next chapter</small></span> : text}
        </button>
      ))}
    </section>
  );
}

const FIGHT_VIEW = "tavernlight.fightView";
const readFightView = (): "map" | "list" => {
  try { return localStorage.getItem(FIGHT_VIEW) === "list" ? "list" : "map"; } catch { return "map"; }
};
const NOWHERE: BattleScene = { place: "", time: "", weather: "" };

export function EncounterPanel({ encounter, disabled, onAct, classes = {}, portraits = {}, scene = NOWHERE, fightsWon, pathName: ownPath, onTakeAlive, onPlayAll }: {
  encounter: Encounter;
  onTakeAlive?: (on: boolean) => Promise<unknown>;
  onPlayAll?: (on: boolean) => Promise<unknown>;
  /** What the hero's path is called. */
  pathName?: string;
  fightsWon?: number;
  disabled: boolean;
  classes?: Record<number, string>;
  portraits?: Record<number, string>;
  scene?: BattleScene;
  onAct: (encounterId: number, actionId: string, targetId: number | null,
    destinationLane?: "front" | "back" | null, slotLevel?: number | null, also?: string | null, words?: string) => Promise<void>;
}) {
  const [targetId, setTargetId] = useState<number | null>(
    encounter.combatants.find((combatant) => combatant.side === "enemy" && !combatant.defeated)?.id ?? null
  );
  const [allyTargetId, setAllyTargetId] = useState<number | null>(encounter.protagonist_combatant_id);
  const [selectedSide, setSelectedSide] = useState<"party" | "enemy">("enemy");
  const [view, setView] = useState<"map" | "list">(readFightView);
  const switchView = () => {
    const next = view === "map" ? "list" : "map";
    setView(next);
    try { localStorage.setItem(FIGHT_VIEW, next); } catch { /* the choice lasts until the page closes */ }
  };
  const enemies = encounter.combatants.filter((combatant) => combatant.side === "enemy" && !combatant.defeated && !combatant.conditions.includes("banished"));
  const protagonist = encounter.combatants.find((combatant) => combatant.id === encounter.protagonist_combatant_id);
  const allies = encounter.combatants.filter((combatant) => combatant.side === "party" && !combatant.defeated);
  useEffect(() => {
    setTargetId((current) => enemies.some((combatant) => combatant.id === current) ? current : enemies[0]?.id ?? null);
    setAllyTargetId((current) => allies.some((combatant) => combatant.id === current) ? current : allies[0]?.id ?? null);
  }, [encounter.id, encounter.round_number, encounter.combatants]);
  useEffect(() => { setAllyTargetId(encounter.protagonist_combatant_id); setSelectedSide("enemy"); }, [encounter.protagonist_combatant_id]);
  const selectedTargetId = selectedSide === "enemy" ? targetId : allyTargetId;
  const pick = (combatant: Combatant) => {
    setSelectedSide(combatant.side);
    if (combatant.side === "enemy") setTargetId(combatant.id);
    else setAllyTargetId(combatant.id);
  };
  const spoken = (combatant: Combatant, acting: boolean) =>
    `${combatant.name}, ${combatant.side === "enemy" ? enemyHealth(combatant).toLowerCase() : `${combatant.current_hp} of ${combatant.max_hp} hit points`}${acting ? ", acting now" : ""}`;
  const chosen = encounter.combatants.find((combatant) => combatant.id === selectedTargetId);
  return (
    <section className="encounter-panel" aria-label="Active encounter">
      <div className="quick-title"><Shield size={16} /><span>{encounter.name} · Round {encounter.round_number}</span>
        {encounter.danger && (
          <span className={`danger-chip ${encounter.danger.toLowerCase()}`} title="How these foes measure up against your party">
            {encounter.danger} fight
          </span>
        )}
        <button type="button" className="link-button fight-view" onClick={switchView}>
          {view === "map" ? "Show as a list" : "Show the map"}
        </button>
      </div>
      {encounter.bout && <p className="bout-stakes">A bout to the knock-out: nobody dies here. The purse is {gold(encounter.bout.purse)}{encounter.bout.bet > 0
        ? `, and you have ${gold(encounter.bout.bet)} on yourself, for ${gold(Math.floor(encounter.bout.bet * encounter.bout.pays / 100))} on top` : ""}.</p>}
      {encounter.by_hand?.can && (encounter.by_hand.on || encounter.by_hand.playing !== encounter.by_hand.hero) && <p className="whose-turn" role="status">
        {encounter.by_hand.playing === encounter.by_hand.hero ? <>Your turn: <strong>{encounter.by_hand.playing}</strong></> : <>You're playing <strong>{encounter.by_hand.playing}</strong> now</>}</p>}
      <div className="initiative-strip" aria-label="Initiative order">
        {encounter.combatants.map((combatant) => <span className={combatant.id === encounter.current_combatant_id ? "current" : ""}
          key={combatant.id}>{combatant.initiative} · {combatant.name}</span>)}
      </div>
      {view === "map" ? (<>
        <BattleMap encounter={encounter} scene={scene} classes={classes} portraits={portraits}
          selectedId={selectedTargetId} onSelect={pick} label={spoken} />
        {chosen && <p className="token-details" role="status" aria-label="Selected fighter">
          <strong>{chosen.name}</strong>
          <span>{chosen.side === "enemy" ? enemyHealth(chosen) : `HP ${chosen.current_hp}/${chosen.max_hp} · AC ${chosen.armor_class}`}</span>
          <span>{chosen.lane} lane</span>
          {chosen.current_hp === 0 && chosen.side === "party" && <span>Death saves {chosen.death_successes}✓ / {chosen.death_failures}✕</span>}
          {chosen.conditions.map((condition) => <span key={condition} title={describeCondition(condition)}>{conditionName(condition)}</span>)}
          {chosen.concentrating && <span title="A hard hit can break it">Holding {chosen.concentrating}</span>}
        </p>}
      </>) : (
      <div className="battlefield">
        {(["back", "front"] as const).map((lane) => {
          const laneCombatants = encounter.combatants.filter((combatant) => combatant.lane === lane);
          return <div className={`combat-lane${laneCombatants.length ? "" : " empty"}`} key={lane}>
            <strong>{lane} lane</strong>
            <div className="combatants">{laneCombatants.map((combatant) => {
              const selected = selectedTargetId === combatant.id;
              const acting = encounter.current_combatant_id === combatant.id;
              return <button type="button" key={combatant.id} disabled={combatant.defeated}
                className={`combatant${selected ? " selected" : ""}${acting ? " acting" : ""}`}
                aria-label={spoken(combatant, acting)}
                aria-pressed={selected}
                aria-current={acting ? "true" : undefined}
                onClick={() => pick(combatant)}>
                <span className="combatant-heading"><strong>{combatant.character_id && classes[combatant.character_id]
                  ? <><ClassIcon characterClass={classes[combatant.character_id]!} size={14} /> </> : null}{combatant.name}</strong>
                  {acting && <small className="acting-label">Acting</small>}
                  {selected && <small className="target-label">Target</small>}
                </span>
                <span className="sr-only">{combatant.lane} lane</span>
                {combatant.side === "enemy"
                  ? <small className={`enemy-health ${enemyHealth(combatant).toLowerCase().replace(" ", "-")}`}>{enemyHealth(combatant)}</small>
                  : <small>HP {combatant.current_hp}/{combatant.max_hp} · AC {combatant.armor_class}</small>}
                {combatant.current_hp === 0 && combatant.side === "party" &&
                  <small>Death saves {combatant.death_successes}✓ / {combatant.death_failures}✕</small>}
                {combatant.conditions.length > 0 && <small>{combatant.conditions.map((condition) => conditionName(condition)).join(", ")}</small>}
                {combatant.concentrating && <small className="holding" title="A hard hit can break it">Holding {combatant.concentrating}</small>}
              </button>;
            })}</div>
          </div>;
        })}
      </div>
      )}
      {encounter.recent_events.length > 0 && (
        <div className="combat-round-log" role="log" aria-label="Recent combat results">
          <div><ScrollText size={14} aria-hidden="true" /><strong>Recent results</strong></div>
          <ul>{encounter.recent_events.map((event, index) => (
            <li key={`${index}-${event}`}>{event}</li>
          ))}</ul>
          {(encounter.log?.length ?? 0) > encounter.recent_events.length && (
            <details className="whole-fight">
              <summary>Whole fight ({encounter.log!.length} lines)</summary>
              <ol aria-label="Whole fight">{encounter.log!.map((line, index) => <li key={index}>{line}</li>)}</ol>
            </details>
          )}
        </div>
      )}
      {fightsWon !== undefined && <FightTips fightsWon={fightsWon} company={encounter.by_hand?.can && !encounter.by_hand.on} />}
      {encounter.legal_actions.some((action) => [action.edge, ...Object.values(action.edges ?? {})].some((edge) => edge?.includes("Shooting in melee")))
        && encounter.legal_actions.some((action) => action.id === "disengage") && (
        <p className="close-quarters-hint">{encounter.legal_actions.some((action) => action.id === "cunning_action")
          ? "Your shot is at disadvantage with a foe this close. Cunning Action slips you to the back lane as a bonus action, and you can still shoot this turn."
          : "Your shot is at disadvantage with a foe this close. Disengage to the back lane (no parting swing), then shoot from there next turn."}</p>
      )}
      <FightActions key={encounter.protagonist_combatant_id} encounter={encounter} disabled={disabled} targetId={targetId} allyTargetId={allyTargetId}
        heroLane={protagonist?.lane} pathName={ownPath} waiting={enemies.length > 0} onAct={onAct} />
      {onPlayAll && encounter.by_hand?.can && <PlayThemAll key={`all-${encounter.id}`} wanted={encounter.by_hand.on} onChange={onPlayAll} />}
      {onTakeAlive && !encounter.bout && <TakeAlive key={encounter.id} wanted={encounter.take_alive ?? false} onChange={onTakeAlive} />}
    </section>
  );
}

export function EncounterOutcome({ encounter }: { encounter: Encounter }) {
  const labels: Record<string, string> = encounter.bout ? {
    victory: `You win the bout against ${encounter.bout.name}.`,
    defeat: `The bout is ${encounter.bout.name}'s. Your things are where you left them.`,
    fled: `You leave the ring to ${encounter.bout.name}.`
  } : {
    victory: "Victory — the way forward is open.",
    defeat: "Defeat — the fight is lost.",
    fled: "Escaped — you got clear of the danger."
  };
  return <section className={`encounter-outcome ${encounter.status}`}>
    <Shield size={17} /><strong>{labels[encounter.status] ?? "The encounter has ended."}</strong>
    {encounter.summary && (
      <ul className="fight-summary" aria-label="Fight summary">
        <li>{encounter.summary.rounds} round{encounter.summary.rounds === 1 ? "" : "s"}</li>
        {encounter.summary.damage.length > 0 && (
          <li>Damage: {encounter.summary.damage.map((row) => `${row.name} ${row.dealt}`).join(", ")}</li>
        )}
        {encounter.summary.crits > 0 && (
          <li>{encounter.summary.crits} critical hit{encounter.summary.crits === 1 ? "" : "s"}</li>
        )}
        {encounter.summary.found.length > 0 && <li>Found {encounter.summary.found.join(", ")}</li>}
      </ul>
    )}
    {(encounter.log?.length ?? 0) > 0 && (
      <details className="whole-fight">
        <summary>Read the whole fight</summary>
        <ol aria-label="Whole fight">{encounter.log!.map((line, index) => <li key={index}>{line}</li>)}</ol>
      </details>
    )}
  </section>;
}

function AdventureLog({
  draft,
  streaming,
  turns,
  hasMore,
  loading,
  onLoadOlder
}: {
  draft: string;
  streaming: boolean;
  turns: Turn[];
  hasMore: boolean;
  loading: boolean;
  onLoadOlder: () => Promise<void>;
}) {
  const [expandedId, setExpandedId] = useState<number | "draft" | null>(null);
  return (
    <section className="rail-panel timeline-panel">
      <PanelTitle id="timeline" folded icon={<ScrollText size={16} aria-hidden="true" />}>Timeline</PanelTitle>
      <div className="log">
        {hasMore && (
          <button type="button" className="load-older" disabled={loading}
            onClick={() => void onLoadOlder()}>
            {loading ? "Loading..." : "Load older turns"}
          </button>
        )}
        {turns.slice(-12).map((turn) => (
          <button
            type="button"
            className={
              expandedId === turn.id
                ? `timeline-entry ${turn.speaker.toLowerCase()} expanded`
                : `timeline-entry ${turn.speaker.toLowerCase()}`
            }
            key={turn.id}
            onClick={() => setExpandedId(expandedId === turn.id ? null : turn.id)}
            aria-expanded={expandedId === turn.id}
          >
            <span>
              {turn.speaker === "DM" && <CheckCircle2 size={15} aria-hidden="true" />}
              {timelineName(turn.speaker)}
            </span>
            <p>{expandedId === turn.id ? turn.content : summariseTurn(turn.content)}</p>
          </button>
        ))}
        {streaming && draft && (
          <button
            type="button"
            className={expandedId === "draft" ? "timeline-entry dm expanded" : "timeline-entry dm"}
            onClick={() => setExpandedId(expandedId === "draft" ? null : "draft")}
            aria-expanded={expandedId === "draft"}
          >
            <span>Game Master · writing</span>
            <p>{draft}</p>
          </button>
        )}
      </div>
    </section>
  );
}

function ActionComposer({
  inputRef,
  action,
  pendingRoll,
  streaming,
  blocked,
  maxActionChars,
  lastMove = "",
  hearing,
  onSetAction,
  onSubmit,
  onCancel
}: {
  hearing?: HearingControls;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  action: string;
  pendingRoll: PendingRoll | null;
  streaming: boolean;
  blocked: boolean;
  maxActionChars: number;
  lastMove?: string;
  onSetAction: (value: string) => void;
  onSubmit: (event: FormEvent) => void;
  onCancel: () => void;
}) {
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "ArrowUp" && !action && lastMove && !event.shiftKey) {
      event.preventDefault();
      onSetAction(lastMove);
      return;
    }
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter" && action.trim() &&
      !streaming && !pendingRoll && !blocked) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }
  const remaining = maxActionChars - action.length;
  return (
    <form className="action-bar" onSubmit={onSubmit}>
      <label className="sr-only" htmlFor="player-action">
        Describe your character action
      </label>
      <textarea
        ref={inputRef}
        id="player-action"
        value={action}
        maxLength={maxActionChars}
        onChange={(event) => onSetAction(event.target.value)}
        onKeyDown={onKeyDown}
        placeholder={
          pendingRoll
            ? "Resolve the dice check to continue..."
            : streaming
              ? "Type your next move while the GM finishes..."
              : blocked
                ? "Retry the interrupted operation to continue..."
                : "Describe what your character does... (↑ brings back your last move)"
        }
        disabled={Boolean(pendingRoll) || (blocked && !streaming)}
        rows={2}
      />
      <div className={remaining < 200 ? "composer-meta near-limit" : "composer-meta"}>
        <span>Draft saved locally · {navigator.platform.includes("Mac") ? "⌘" : "Ctrl"}+Enter to send</span>
        <span>{action.length.toLocaleString()} / {maxActionChars.toLocaleString()}</span>
      </div>
      {hearing && hearing.status && !(hearing.status.state === "missing_package" && !hearing.status.can_install) && <MicButton hearing={hearing} disabled={Boolean(pendingRoll) || blocked || streaming}
        onHeard={(words) => { onSetAction(action.trim() ? `${action.trim()} ${words}` : words); inputRef.current?.focus(); }} />}
      {streaming ? (
        <button type="button" className="cancel-stream" onClick={onCancel} aria-label="Stop generation">
          <Square size={17} aria-hidden="true" />
        </button>
      ) : (
        <button
          type="submit"
          disabled={Boolean(pendingRoll) || blocked || !action.trim()}
          aria-label="Send action"
        >
          <Send size={18} aria-hidden="true" />
          <span>Send</span>
        </button>
      )}
    </form>
  );
}

function latestSceneTurn(turns: Turn[]): Pick<Turn, "speaker" | "content"> | null {
  return (
    [...turns].reverse().find((turn) => turn.speaker === "DM") ??
    [...turns].reverse().find((turn) => turn.speaker !== "System") ??
    null
  );
}

function formatSceneText(content: string): string[] {
  const withoutChoices = content.split(
    /\n\s*(?:(?:you have )?the following options|choices|options|what do you do)[?:]?\s*\n/i
  )[0] ?? content;
  const clean =
    withoutChoices
      .replace(/^\s*(?:here(?:'s| is)|this is|a possible|possible)\b[^:\n]*:\s*/i, "")
      .split(/\n?\s*(?:this message establishes|the message establishes|it establishes)\b/i)[0] ?? "";
  return clean
    .split(/\n{2,}/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean);
}

function cleanChoiceText(value: string): string {
  return value
    .replace(/^\s*(?:\d+[).:]|-|\*)\s+/, "")
    .replace(/\*\*/g, "")
    .trim();
}

function summariseTurn(content: string): string {
  const clean = content.replace(/\s+/g, " ").trim();
  return clean.length > 150 ? `${clean.slice(0, 147)}...` : clean;
}

function phaseLabel(phase: PlayState["phase"]): string {
  switch (phase) {
    case "checking":
      return "Rules referee";
    case "generating":
      return "DM generating";
    case "rolling":
      return "Resolving roll";
    case "roll_required":
      return "Awaiting roll";
    case "error":
      return "Recovery available";
    case "loading":
      return "Loading";
    default:
      return "Ready";
  }
}

function readStringList(value: string): string[] {
  try {
    const parsed: unknown = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch { return []; }
}

function SheetResources({ json }: { json: string }) {
  const help = useActionHelp();
  const rows = readResources(json).filter(([label]) => label !== "Actions & spells");
  const actions = readActionIds(json);
  if (rows.length === 0 && actions.length === 0) return <p className="hint">No tracked resources.</p>;
  return (
    <dl className="sheet-resources">
      {rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      {actions.length > 0 && (
        <div>
          <dt>Actions & spells</dt>
          <dd className="action-chips">
            {actions.map((id) => (
              <span key={id} title={help[id]?.summary ?? actionName(id)}>{help[id]?.label ?? actionName(id)}</span>
            ))}
          </dd>
        </div>
      )}
    </dl>
  );
}

/** The most recently fallen protagonist, for the header while a successor is chosen. */
export function fallenHeroName(fallen: FallenHero[] | undefined): string | null {
  const hero = [...(fallen ?? [])].reverse().find((dead) => dead.role === "protagonist");
  return hero?.name ?? null;
}
