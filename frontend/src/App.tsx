import {
  AlertTriangle, Archive, BookOpen, BrainCircuit, Check, Download, Menu,
  RefreshCw, ScrollText, Settings, Trash2, UserRound, Users, X, CircleHelp } from "lucide-react";
import { gpuNote } from "./lib/gpu";
import { nextInTheFight } from "./lib/forTheEar";
import { AmbienceToggle, DiceSoundToggle, ReadingSize } from "./components/ReadingSize";
import { useTurnReadyTitle } from "./hooks/useTurnReadyTitle";
import { BackupsPanel, type Backup } from "./components/BackupsPanel";
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { Drawer } from "./components/Drawer";
import { revealedView } from "./features/play/reveal";
import { DesktopControls } from "./components/DesktopControls";
import { VoiceButton } from "./components/VoiceButton";
import { useVoice } from "./hooks/useVoice";
import { CampaignSidebar } from "./features/campaigns/CampaignSidebar";
import type { CampaignDraft } from "./features/campaigns/CreateCampaignDialog";
import { PlayScreen } from "./features/play/PlayScreen";
import { useCampaignPlay } from "./hooks/useCampaignPlay";
import { deleteJson, downloadJson, errorMessage, getJson, getStatusJson, patchJson, postJson, uploadFile } from "./lib/api";
import type { Campaign, CampaignPayload, Health, Hero, HeroPayload, LoreDocument, StorytellerView } from "./types";
import "./styles/app.css";
import { WhatsNew } from "./components/WhatsNew";
import { HowToPlay } from "./components/HowToPlay";
import { FullScreenButton } from "./components/FullScreenButton";

const CreateCampaignDialog = lazy(() => import("./features/campaigns/CreateCampaignDialog")
  .then((module) => ({ default: module.CreateCampaignDialog })));
const HeroManager = lazy(() => import("./features/heroes/HeroManager").then((module) => ({ default: module.HeroManager })));
const LorePanel = lazy(() => import("./features/lore/LorePanel").then((module) => ({ default: module.LorePanel })));
import { useHearing } from "./hooks/useHearing";
import { useWay } from "./hooks/useWay";
import { useStoryteller, type StorytellerControls } from "./hooks/useStoryteller";
import { StorytellerCard, StorytellerSettings } from "./features/settings/Storyteller";
import { RehearsalPanel } from "./features/settings/Rehearsal";
import { useRehearsal } from "./hooks/useRehearsal";
const ModelSettingsPanel = lazy(() => import("./features/settings/ModelSettingsPanel")
  .then((module) => ({ default: module.ModelSettingsPanel })));

const DEFAULT_CAMPAIGN: CampaignDraft = {
  title: "The Shattered Gate",
  setting: "A frontier city built above sealed ruins where old oaths are failing.",
  tone: "tense heroic fantasy",
  adventure_story: 1
};

type DrawerName = "campaigns" | "library" | "heroes" | "lore" | "runtime" | "settings" | "party" | "journal" | "help";

function savedCampaignId(): number | null {
  const value = window.localStorage.getItem("tavernlight.activeCampaign");
  const parsed = value ? Number(value) : NaN;
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export default function App() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [campaignsLoaded, setCampaignsLoaded] = useState(false);
  const [whatsNewOpen, setWhatsNewOpen] = useState(false);
  const [activeId, setActiveIdState] = useState<number | null>(savedCampaignId);
  const [health, setHealth] = useState<Health | null>(null);
  const [heroes, setHeroes] = useState<Hero[]>([]);
  const [lore, setLore] = useState<LoreDocument[]>([]);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [drawer, setDrawer] = useState<DrawerName | null>(null);
  const [railCollapsed, setRailCollapsed] = useState(
    () => window.localStorage.getItem("tavernlight.campaignRailCollapsed") === "true"
  );
  const [showCampaignDialog, setShowCampaignDialog] = useState(false);
  const [creatingCampaign, setCreatingCampaign] = useState(false);
  const [campaignDraft, setCampaignDraft] = useState<CampaignDraft>(DEFAULT_CAMPAIGN);
  const [protagonistId, setProtagonistId] = useState<number | null>(null);
  const [companionIds, setCompanionIds] = useState<number[]>([]);
  const [selectedLoreIds, setSelectedLoreIds] = useState<number[]>([]);
  const [pendingOpeningId, setPendingOpeningId] = useState<number | null>(null);

  const activeCampaign = campaigns.find((campaign) => campaign.id === activeId) ?? null;

  const setActiveId = useCallback((id: number | null) => {
    setActiveIdState(id);
    if (id) window.localStorage.setItem("tavernlight.activeCampaign", String(id));
    else window.localStorage.removeItem("tavernlight.activeCampaign");
  }, []);

  const refreshCampaigns = useCallback(async () => {
    const rows = await getJson<Campaign[]>("/campaigns?include_archived=true");
    setCampaigns(rows);
    setCampaignsLoaded(true);
    setActiveIdState((current) => {
      if (current && rows.some((campaign) => campaign.id === current && !campaign.archived_at)) return current;
      const next = rows.find((campaign) => !campaign.archived_at)?.id ?? null;
      if (next) window.localStorage.setItem("tavernlight.activeCampaign", String(next));
      else window.localStorage.removeItem("tavernlight.activeCampaign");
      return next;
    });
  }, []);

  const refreshHealth = useCallback(async () => {
    const status = await getStatusJson<Health>("/health/ready", [200, 503]);
    setHealth(status);
  }, []);
  const refreshLoreRows = useCallback(async () => {
    const rows = await getJson<LoreDocument[]>("/lore");
    setLore(rows);
    setSelectedLoreIds((current) => current.filter((id) =>
      rows.some((document) => document.id === id && document.status === "ready")
    ));
  }, []);

  const refreshMetadata = useCallback(async () => {
    const results = await Promise.allSettled([
      refreshHealth(), getJson<Hero[]>("/heroes"), refreshLoreRows()
    ] as const);
    const heroRows = results[1];
    if (heroRows.status === "fulfilled") {
      setHeroes(heroRows.value);
      setProtagonistId((current) => current && heroRows.value.some((hero) => hero.id === current) ? current : null);
      setCompanionIds((current) => current.filter((id) => heroRows.value.some((hero) => hero.id === id)));
    }
    const failure = results.find((result) => result.status === "rejected");
    if (failure?.status === "rejected") throw failure.reason;
  }, [refreshHealth, refreshLoreRows]);

  const refreshAll = useCallback(async () => {
    const results = await Promise.allSettled([refreshCampaigns(), refreshMetadata()]);
    const failure = results.find((result) => result.status === "rejected");
    if (failure?.status === "rejected") throw failure.reason;
  }, [refreshCampaigns, refreshMetadata]);

  const play = useCampaignPlay(activeId, refreshCampaigns);
  useTurnReadyTitle(play.state.streaming);
  const teller = useStoryteller(Boolean(health) && health?.connection.status !== "ok", useCallback((note: string) => {
    void refreshHealth().catch(() => {});
    setNotice(`Your storyteller is here. ${note}`.trim());
  }, [refreshHealth]));
  const ways = useWay(activeId);
  const hearing = useHearing(activeId, setNotice);
  const voice = useVoice(play.detail?.campaign.id ?? null,
    play.detail ? revealedView(play.state, play.detail.turns).turns : null,
    ways.way === "aloud" ? nextInTheFight(play.detail?.encounter) : null);

  useEffect(() => {
    if (
      !pendingOpeningId ||
      play.detail?.campaign.id !== pendingOpeningId ||
      play.detail.opening.status !== "needed" ||
      play.state.streaming
    ) return;
    setPendingOpeningId(null);
    void play.generateOpening(pendingOpeningId);
  }, [pendingOpeningId, play.detail, play.generateOpening, play.state.streaming]);

  useEffect(() => {
    refreshAll().catch((error: unknown) => setGlobalError(errorMessage(error))).finally(() => setInitializing(false));
  }, [refreshAll]);

  const indexingActive = useMemo(
    () => lore.some((document) => document.status === "queued" || document.status === "indexing"
      || document.adventure_status === "waiting" || document.adventure_status === "building"), [lore]
  );
  useEffect(() => {
    const heartbeat = window.setInterval(() => {
      if (!document.hidden) void refreshHealth().catch(() => {});
    }, 20_000);
    const queue = indexingActive ? window.setInterval(() => {
      if (!document.hidden) void refreshLoreRows().catch(() => {});
    }, 2500) : undefined;
    return () => {
      window.clearInterval(heartbeat);
      window.clearInterval(queue);
    };
  }, [indexingActive, refreshHealth, refreshLoreRows]);
  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(null), 4000);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  function toggleRail() {
    setRailCollapsed((current) => {
      window.localStorage.setItem("tavernlight.campaignRailCollapsed", String(!current));
      return !current;
    });
  }

  async function createCampaign() {
    if (creatingCampaign || !protagonistId) return;
    setCreatingCampaign(true);
    setGlobalError(null);
    const payload: CampaignPayload = {
      ...campaignDraft,
      title: campaignDraft.title.trim(), setting: campaignDraft.setting.trim(), tone: campaignDraft.tone.trim(),
      protagonist_id: protagonistId, companion_ids: companionIds.filter((id) => id !== protagonistId),
      lore_document_ids: selectedLoreIds
    };
    try {
      const campaign = await postJson<Campaign>("/campaigns", payload);
      setCampaigns((current) => [campaign, ...current]);
      setActiveId(campaign.id);
      setPendingOpeningId(campaign.id);
      setShowCampaignDialog(false);
      setProtagonistId(null); setCompanionIds([]); setSelectedLoreIds([]); setCampaignDraft(DEFAULT_CAMPAIGN);
      setNotice("Adventure created.");
    } catch (error) { setGlobalError(errorMessage(error)); }
    finally { setCreatingCampaign(false); }
  }

  async function createHero(payload: HeroPayload) {
    try { await postJson<Hero>("/heroes", payload); await refreshMetadata(); setNotice("Hero added to your library."); }
    catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }
  async function updateHero(id: number, payload: HeroPayload) {
    try { await patchJson<Hero>(`/heroes/${id}`, payload); await refreshMetadata(); setNotice("Hero changes saved."); }
    catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }
  async function deleteHero(id: number) {
    try { await deleteJson(`/heroes/${id}`); await refreshMetadata(); setNotice("Hero removed from the reusable library."); }
    catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }
  async function uploadLore(file: File) {
    try { await uploadFile<LoreDocument>("/lore/upload", file); await refreshMetadata(); setNotice("Lore stored and queued for indexing."); }
    catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }
  async function refreshLore(force = false) {
    try { await postJson(`/lore/refresh-index?force=${force ? "true" : "false"}`); await refreshMetadata(); setNotice(force ? "Failed lore queued again." : "Lore queue refreshed."); }
    catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }
  async function deleteLore(id: number) {
    try { await deleteJson(`/lore/${id}`); setSelectedLoreIds((current) => current.filter((value) => value !== id)); await refreshMetadata(); setNotice("Lore document removed."); }
    catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }
  async function toggleAdventure(id: number, on: boolean) {
    try {
      if (on) await postJson(`/lore/${id}/adventure`); else await deleteJson(`/lore/${id}/adventure`);
      await refreshMetadata();
      setNotice(on ? "Preparing the adventure guide. You can keep playing meanwhile." : "This book is no longer an adventure.");
    } catch (error) { setGlobalError(errorMessage(error)); }
  }
  async function updateCampaign(id: number, changes: { title?: string; archived?: boolean }) {
    try {
      await patchJson<Campaign>(`/campaigns/${id}`, changes); await refreshCampaigns();
      setNotice(changes.archived === true ? "Campaign archived." : changes.archived === false ? "Campaign restored." : "Campaign renamed.");
    } catch (error) { setGlobalError(errorMessage(error)); throw error; }
  }

  return (
    <div className={`app-shell way-${activeCampaign ? ways.way : "whole"}`}>
      <a href="#main-play" className="skip-link">Skip to adventure</a>
      <WhatsNew hasCampaigns={campaignsLoaded ? campaigns.length > 0 : undefined} onOpenChange={setWhatsNewOpen} />
      <header className="topbar">
        <div className="brand"><span className="brand-mark"><img src="/favicon.png" alt="" width={34} height={34} /></span>
          <div><strong>Tavernlight</strong><small>Your AI Game Master</small></div></div>
        <button type="button" className="mobile-campaign-button" onClick={() => setDrawer("campaigns")}>
          <Menu size={18} aria-hidden="true" /><span>{activeCampaign?.title ?? "Campaigns"}</span>
        </button>
        <div className="top-actions" aria-label="Application tools">
          <button type="button" title="Heroes" onClick={() => setDrawer("heroes")}><UserRound size={17} /><span>Heroes</span></button>
          <button type="button" title="Lore" onClick={() => setDrawer("lore")}><BookOpen size={17} /><span>Lore</span></button>
          <button type="button" title={runtimeLabel(health, teller.view)} onClick={() => setDrawer("runtime")} className={`runtime-button ${health?.status ?? "loading"}`}>
            <BrainCircuit size={17} /><span>{runtimeLabel(health, teller.view)}</span>
          </button>
          <VoiceButton voice={voice} onNotice={setNotice} />
          <DesktopControls onNotice={setNotice} />
          <FullScreenButton />
          <button type="button" className="icon-button settings-button" onClick={() => setDrawer("help")} aria-label="How to play" title="How to play"><CircleHelp size={17} /></button>
          <button type="button" className="icon-button settings-button" onClick={() => setDrawer("settings")} aria-label="Application settings" title="Settings"><Settings size={17} /></button>
        </div>
      </header>

      {globalError && <div className="global-error" role="alert"><AlertTriangle size={17} /><span>{globalError}</span>
        <button type="button" onClick={() => void refreshAll().then(() => setGlobalError(null)).catch((error) => setGlobalError(errorMessage(error)))}><RefreshCw size={15} /> Retry</button>
        <button type="button" className="icon-button" onClick={() => setGlobalError(null)} aria-label="Dismiss application error"><X size={15} /></button></div>}
      {notice && <div className="toast" role="status"><Check size={16} />{notice}</div>}

      <StorytellerCard teller={teller} onHeroes={() => setDrawer("heroes")} />
      <main className={railCollapsed ? "workspace rail-collapsed" : "workspace"}>
        <CampaignSidebar campaigns={campaigns} activeId={activeId} collapsed={railCollapsed}
          onSelect={(id) => { setActiveId(id); setDrawer(null); }} onCreate={() => setShowCampaignDialog(true)}
          onToggleCollapsed={toggleRail} onRestore={(id) => void updateCampaign(id, { archived: false })} />
        <PlayScreen ways={ways} hearing={hearing} voice={voice} detail={play.detail?.campaign.id === activeId ? play.detail : null} state={initializing && !activeId ? { ...play.state, phase: "loading", statusMessage: "Loading your adventures..." } : play.state} onSetAction={play.setAction}
          onSubmitAction={play.submitAction} onSubmitCombatAction={play.submitCombatAction}
          onResolvePendingRoll={play.resolvePendingRoll} onRetry={play.retry} onCancel={play.cancel}
          onGenerateOpening={() => play.generateOpening()}
          onClearError={() => play.dispatch({ type: "clear_error" })} onLoadOlderTurns={play.loadOlderTurns}
          onRest={play.rest} onDowntime={play.downtime} market={play.market} bastion={play.bastion} jobs={play.jobs} ending={!play.ending || !activeCampaign ? undefined : { book: () => downloadJson(`/campaigns/${activeCampaign.id}/book`, `campaign-${activeCampaign.id}-book.html`), write: play.ending.write, keep: async (id: number) => { const said = await play.ending!.keep(id); await refreshMetadata(); return said; } }} offers={play.offers} onTakeFind={play.takeFind} onPutIn={play.putIn} riches={play.riches} post={play.post} onBuyNews={play.buyNews} evening={play.evening} onDevice={play.workDevice} onDig={play.dig} onNemesis={play.oldScore} onBond={play.standBy} onChase={play.runAfter} onShip={play.sail} onCrime={play.steal} onJourney={play.walk} onHunt={play.hunt} onRule={play.rule} onDoor={play.goThrough} onNameTown={play.nameTown} onTalk={async (words: string) => { const answer = await play.talkToBlade(words); if (answer) voice.speakIfOn(answer); return answer; }} bench={play.bench} magic={play.magic} onForage={play.forage} onSetPlotPull={play.setPlotPull} onTakeUpStory={play.takeUpStory} onTurnThePage={play.turnThePage} onSpendAbilityIncrease={play.spendAbilityIncrease} onLoadHealing={play.loadHealing} onHeal={play.heal} onLoadSubclasses={play.loadSubclasses} onChooseSubclass={play.chooseSubclass} onChoosePath={play.choosePath} onClassAct={play.classAct} onTakeFeat={play.takeFeat} onPickSkill={play.pickSkill} onPickLanguage={play.pickLanguage} onChooseSpells={play.chooseSpells} onSetReaction={play.setReaction} onCopyScroll={play.copyScroll} onLoadStyles={play.loadStyles} onChooseStyle={play.chooseStyle} onWield={play.wield} onAttune={play.attune} onUseItem={play.applyItem} onSetOrders={play.setOrders} onGive={play.give} onDrop={play.drop} onCallItANight={play.callItANight} onListenRumours={play.listenRumours} onNewIdeas={play.newIdeas} onUploadPortrait={play.uploadPortrait} onRemovePortrait={play.removePortrait} onLoadRevive={play.loadRevive} onRevive={play.revive} onDownloadSheet={activeCampaign ? (id: number, name: string) => downloadJson(`/campaigns/${activeCampaign.id}/characters/${id}/sheet`, `${name}-sheet.md`) : undefined} onSetAvoid={play.setAvoid} onSetWantedMore={play.setWantedMore} onSetHeroGoal={play.setHeroGoal} innerVoices={play.innerVoices} onVow={play.takeTheVow} onPlayAs={play.playAs} onSetNotes={play.setNotes} onShowGuide={() => setDrawer("help")} onAskGm={async (question: string) => { const answer = await play.askGm(question); if (answer) voice.speakIfOn(answer); return answer; }} onEditFacts={play.editFacts} onClearAsked={play.clearAsked} onSearchStory={play.searchStory} holdDialogs={whatsNewOpen} onCompleteQuest={play.completeQuest} onAbandonQuest={play.abandonQuest} onTakeUpQuest={play.takeUpQuest} onSetSpokenOf={play.setSpokenOf} onForgetPerson={play.forgetPerson} onRetell={play.retell} onTakeBack={play.takeBack} onNewOpening={play.newOpening} onCreateCampaign={() => setShowCampaignDialog(true)}
          onOpenParty={() => setDrawer("party")} onOpenJournal={() => setDrawer("journal")}
          utilityDrawer={drawer === "party" || drawer === "journal" ? drawer : null}
          onCloseUtilityDrawer={() => setDrawer(null)} mutationPending={play.mutationPending}
          maxActionChars={health?.request_max_chars ?? 2000}
          onOpenSettings={() => setDrawer("settings")}
          onDiceLanded={(rollId) => play.dispatch({ type: "dice_landed", rollId })}
          successor={{ heroes, onChoose: play.chooseSuccessor, onOpenHeroes: () => setDrawer("heroes") }} />
      </main>

      <nav className="mobile-nav" aria-label="Primary navigation">
        <button type="button" onClick={() => setDrawer("campaigns")}><ScrollText size={18} /><span>Campaigns</span></button>
        <button type="button" onClick={() => setDrawer("party")} disabled={!activeCampaign}><Users size={18} /><span>Party</span></button>
        <button type="button" onClick={() => setDrawer("journal")} disabled={!activeCampaign}><BookOpen size={18} /><span>Journal</span></button>
        <button type="button" onClick={() => setDrawer("library")}><BookOpen size={18} /><span>Library</span></button>
      </nav>

      {drawer === "campaigns" && <Drawer title="Campaigns" eyebrow="Adventure Library" side="left" onClose={() => setDrawer(null)}>
        <CampaignSidebar campaigns={campaigns} activeId={activeId} collapsed={false}
          onSelect={(id) => { setActiveId(id); setDrawer(null); }} onCreate={() => { setDrawer(null); setShowCampaignDialog(true); }}
          onToggleCollapsed={() => undefined} onRestore={(id) => void updateCampaign(id, { archived: false })} />
      </Drawer>}
      {drawer === "library" && <Drawer title="Library" onClose={() => setDrawer(null)}>
        <div className="library-actions">
          <button type="button" className="secondary" onClick={() => setDrawer("heroes")}><UserRound size={18} /> Heroes</button>
          <button type="button" className="secondary" onClick={() => setDrawer("lore")}><BookOpen size={18} /> Lore PDFs</button>
        </div>
      </Drawer>}
      <Suspense fallback={<div className="toast" role="status">Opening panel…</div>}>
      {drawer === "heroes" && <Drawer title="Hero Library" eyebrow="Reusable Characters" onClose={() => setDrawer(null)}><HeroManager heroes={heroes} onCreate={createHero} onUpdate={updateHero} onDelete={deleteHero} /></Drawer>}
      {drawer === "lore" && <Drawer title="Lore Library" eyebrow="Campaign Sources" onClose={() => setDrawer(null)}><LorePanel lore={lore} worker={health?.worker ?? null} onRefresh={refreshLore} onUpload={uploadLore} onDelete={deleteLore} onToggleAdventure={toggleAdventure} /></Drawer>}
      {drawer === "help" && <Drawer title="How to play" eyebrow="Guide" onClose={() => setDrawer(null)}><HowToPlay /></Drawer>}
      {drawer === "runtime" && <Drawer title="Local Runtime" eyebrow="System Status" onClose={() => setDrawer(null)}><RuntimeDetails health={health} onRefresh={refreshMetadata} /></Drawer>}
      {drawer === "settings" && <Drawer title="Settings" eyebrow="Models & Adventure" onClose={() => setDrawer(null)}>
        <ApplicationSettings teller={teller} campaign={activeCampaign} onModelsSaved={async (message) => { await refreshMetadata(); setNotice(message); }}
          onError={(error) => setGlobalError(errorMessage(error))}
          onRename={activeCampaign ? (title) => updateCampaign(activeCampaign.id, { title }) : undefined}
          onArchive={activeCampaign ? async () => { await updateCampaign(activeCampaign.id, { archived: true }); setDrawer(null); } : undefined}
          onDelete={activeCampaign ? async () => { await deleteJson(`/campaigns/${activeCampaign.id}`); await refreshCampaigns(); setDrawer(null); setNotice(`Deleted ${activeCampaign.title}. A backup was saved first.`); } : undefined}
          onExport={activeCampaign ? () => downloadJson(`/campaigns/${activeCampaign.id}/export`, `campaign-${activeCampaign.id}.json`) : undefined}
          onStory={activeCampaign ? () => downloadJson(`/campaigns/${activeCampaign.id}/story`, `campaign-${activeCampaign.id}-story.md`) : undefined}
          onBook={activeCampaign ? () => downloadJson(`/campaigns/${activeCampaign.id}/book`, `campaign-${activeCampaign.id}-book.html`) : undefined} />
      </Drawer>}

      {showCampaignDialog && <CreateCampaignDialog draft={campaignDraft} heroes={heroes} lore={lore}
        protagonistId={protagonistId} companionIds={companionIds} selectedLoreIds={selectedLoreIds}
        creating={creatingCampaign} onDraftChange={setCampaignDraft}
        onSelectProtagonist={(id) => { setProtagonistId(id); setCompanionIds((current) => current.filter((value) => value !== id)); }}
        onToggleCompanion={(id) => setCompanionIds((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id])}
        onToggleLore={(id) => setSelectedLoreIds((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id])}
        onCancel={() => setShowCampaignDialog(false)} onConfirm={() => void createCampaign()} />}
      </Suspense>
    </div>
  );
}

function runtimeLabel(health: Health | null, teller: StorytellerView | null): string {
  if (!health) return "Connecting";
  if (teller?.coming) return `On its way: ${Math.floor((teller.coming.done / Math.max(1, teller.coming.total)) * 100)}%`;
  if (teller && ["none", "missing", "failed"].includes(teller.state)) return "No storyteller yet";
  if (health.model_runtime.narrator.status === "failed") return "Narrator needs attention";
  if (health.status === "error") return "Runtime unavailable";
  if (!health.chat_model || health.connection.status !== "ok") return "Check model";
  if (health.provider.remote) return health.provider.label + " · Hosted";
  return gpuNote(health.gpu_share)?.short ?? "Local model ready";
}

function RuntimeDetails({ health, onRefresh }: { health: Health | null; onRefresh: () => Promise<void> }) {
  const worker = health?.worker;
  const components = health ? [["Database", health.database], ["Storage", health.filesystem], [health.provider.label, health.connection], ["Lore worker", health.worker]] as const : [];
  return <div className="runtime-details"><div className={`runtime-summary ${health?.status ?? "loading"}`}><BrainCircuit size={24} /><div>
    <strong>{health?.status === "ok" ? "Everything is ready" : health ? "Some services need attention" : "Checking local services"}</strong><span>{health?.provider.remote ? "Hosted inference is enabled." : "Campaigns are stored on this device."}</span></div></div>
    {components.map(([label, component]) => <article className="runtime-component" key={label}><span className={`status-dot ${component.status}`} /><div><strong>{label}</strong><span>{component.detail ?? component.status}</span></div><b>{component.status}</b></article>)}
    {health && Object.entries(health.model_runtime).map(([role, component]) => <article className="runtime-component" key={role}><span className={`status-dot ${component.status}`} /><div><strong>{role === "narrator" ? "Narrator generation" : role === "utility" ? "Rules and memory" : "Lore embeddings"}</strong><span>{component.detail ?? (component.status === "unverified" ? "Waiting for first use" : component.status)}</span></div><b>{component.status}</b></article>)}
    {health && gpuNote(health.gpu_share) && <article className="runtime-component"><span className="status-dot degraded" /><div><strong>Graphics card</strong><span>{gpuNote(health.gpu_share)?.detail}</span></div><b>slow</b></article>}
    {health && <dl className="model-list"><dt>Dungeon Master</dt><dd>{health.chat_model}</dd><dt>Rules utility</dt><dd>{health.utility_model}</dd><dt>Embeddings</dt><dd>{health.embed_model}</dd></dl>}
    <div className="worker-note"><span className={`status-dot ${worker?.running ? "ok" : "error"}`} />{worker?.running ? worker.active_document_id ? `Indexing lore document ${worker.active_document_id}` : `${worker.queued_count} lore documents queued` : "Lore indexer unavailable"}</div>
    <button type="button" className="secondary" onClick={() => void onRefresh()}><RefreshCw size={16} />Refresh status</button></div>;
}

export function CampaignSettings({ campaign, onRename, onArchive, onExport, onStory, onBook, onDelete }: { campaign: Campaign; onRename: (title: string) => Promise<void>; onArchive: () => Promise<void>; onExport: () => Promise<void>; onStory?: () => Promise<void>; onBook?: () => Promise<void>; onDelete?: () => Promise<void> }) {
  const [title, setTitle] = useState(campaign.title);
  const [pending, setPending] = useState<string | null>(null);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [typedName, setTypedName] = useState("");
  const nameMatches = typedName.trim().toLowerCase() === campaign.title.trim().toLowerCase();
  async function run(kind: string, action: () => Promise<void>) { setPending(kind); try { await action(); } catch { /* Parent surfaces the actionable error. */ } finally { setPending(null); } }
  return <div className="settings-stack"><label><span>Campaign name</span><input value={title} maxLength={120} onChange={(event) => setTitle(event.target.value)} /></label>
    <button type="button" className="primary" disabled={!title.trim() || title.trim() === campaign.title || pending !== null} onClick={() => void run("rename", () => onRename(title.trim()))}><Check size={16} />{pending === "rename" ? "Saving..." : "Save name"}</button>
    {onBook && <section className="settings-card"><BookOpen size={20} /><div><strong>Make a book of it</strong><p>Your tale with a title page, portraits, chapters and the people in it. It opens in any browser, and prints well.</p></div><button type="button" className="secondary" disabled={pending !== null} onClick={() => void run("book", onBook)}>{pending === "book" ? "Binding..." : "Download the book"}</button></section>}
    {onStory && <section className="settings-card"><BookOpen size={20} /><div><strong>Download story</strong><p>The whole tale as plain text: the party, the story so far, and every turn in order.</p></div><button type="button" className="secondary" disabled={pending !== null} onClick={() => void run("story", onStory)}>{pending === "story" ? "Preparing..." : "Download .md"}</button></section>}
    <section className="settings-card"><Download size={20} /><div><strong>Export campaign</strong><p>Download the story, party, world, quests, and encounters as JSON. Lore PDFs are not included.</p></div><button type="button" className="secondary" disabled={pending !== null} onClick={() => void run("export", onExport)}>{pending === "export" ? "Preparing..." : "Export JSON"}</button></section>
    <section className="settings-card archive-card"><Archive size={20} /><div><strong>Archive campaign</strong><p>Hide this adventure without deleting its story or recovery state.</p></div>
      {!confirmArchive ? <button type="button" className="secondary" onClick={() => setConfirmArchive(true)}>Archive...</button> : <div className="confirm-actions"><button type="button" className="secondary" onClick={() => setConfirmArchive(false)}>Cancel</button><button type="button" className="danger-button" disabled={pending !== null} onClick={() => void run("archive", onArchive)}>Confirm archive</button></div>}</section>
    {onDelete && <section className="settings-card archive-card"><Trash2 size={20} /><div><strong>Delete campaign</strong><p>Remove this adventure and everything in it for good. A backup of your save is made first, and your vault notes stay where they are.</p>
      {confirmDelete && <label className="delete-confirm"><span>Type the campaign's name to confirm</span>
        <input value={typedName} onChange={(event) => setTypedName(event.target.value)} placeholder={campaign.title} /></label>}</div>
      {!confirmDelete ? <button type="button" className="secondary" onClick={() => setConfirmDelete(true)}>Delete...</button> : <div className="confirm-actions"><button type="button" className="secondary" onClick={() => { setConfirmDelete(false); setTypedName(""); }}>Cancel</button><button type="button" className="danger-button" disabled={pending !== null || !nameMatches} onClick={() => void run("delete", onDelete)}>Delete for good</button></div>}</section>}</div>;
}

const loadBackups = () => getJson<Backup[]>("/backups");
const backUpNow = async () => { await postJson("/backups"); };
const restoreBackup = async (name: string) => (await postJson<{ message: string }>("/backups/restore", { name })).message;

function ApplicationSettings({ teller, campaign, onModelsSaved, onError, onRename, onArchive, onExport, onStory, onBook, onDelete }: {
  teller: StorytellerControls;
  campaign: Campaign | null;
  onModelsSaved: (message: string) => Promise<void>;
  onError: (error: unknown) => void;
  onRename?: (title: string) => Promise<void>;
  onArchive?: () => Promise<void>;
  onExport?: () => Promise<void>;
  onStory?: () => Promise<void>;
  onBook?: () => Promise<void>;
  onDelete?: () => Promise<void>;
}) {
  const rehearsal = useRehearsal();
  return <div className="settings-stack">
    <StorytellerSettings teller={teller} />
    <div className="settings-divider" />
    <RehearsalPanel rehearsal={rehearsal} />
    <div className="settings-divider" />
    <ModelSettingsPanel onSaved={(message) => void onModelsSaved(message).catch(onError)} />
    <div className="settings-divider" />
    <section><span className="eyebrow">Reading and sound</span><ReadingSize /><DiceSoundToggle /><AmbienceToggle /></section>
    <div className="settings-divider" />
    <section><span className="eyebrow">Backups</span><BackupsPanel load={loadBackups} onRestore={restoreBackup} onBackUp={backUpNow} /></section>
    {campaign && onRename && onArchive && onExport && <><div className="settings-divider" /><section><span className="eyebrow">Current adventure</span><h3>{campaign.title}</h3></section><CampaignSettings key={campaign.id} campaign={campaign} onRename={onRename} onArchive={onArchive} onExport={onExport} onStory={onStory} onBook={onBook} onDelete={onDelete} /></>}
  </div>;
}
