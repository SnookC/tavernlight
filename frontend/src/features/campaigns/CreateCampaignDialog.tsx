import { ArrowLeft, ArrowRight, BookOpen, CheckCircle2, LoaderCircle, Shield, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Dialog } from "../../components/Dialog";
import { adventureBooks, bookName } from "../../lib/adventure";
import type { CampaignPayload, Hero, LoreDocument, ReadyStory } from "../../types";
import { StoryShelf, useStories } from "./StoryShelf";
import { OPEN_IDEAS, SETTING_IDEAS, type SettingIdea } from "../../lib/settingIdeas";
import { veteranOf } from "../../lib/veteran";

export type CampaignDraft = Omit<CampaignPayload, "protagonist_id" | "companion_ids" | "lore_document_ids">;

export function CreateCampaignDialog({ draft, heroes, lore, protagonistId, companionIds,
  selectedLoreIds, creating, onDraftChange, onSelectProtagonist, onToggleCompanion,
  onToggleLore, onCancel, onConfirm }: {
  draft: CampaignDraft; heroes: Hero[]; lore: LoreDocument[]; protagonistId: number | null;
  companionIds: number[]; selectedLoreIds: number[]; creating: boolean;
  onDraftChange: (draft: CampaignDraft) => void; onSelectProtagonist: (id: number) => void;
  onToggleCompanion: (id: number) => void; onToggleLore: (id: number) => void;
  onCancel: () => void; onConfirm: () => void;
}) {
  const [step, setStep] = useState(1);
  const heading = useRef<HTMLHeadingElement>(null);
  const previousStep = useRef(step);
  useEffect(() => {
    if (step !== previousStep.current) heading.current?.focus();
    previousStep.current = step;
  }, [step]);
  const ready = draft.adventure_story != null;
  const stories = useStories();
  // Whoever looks at the other page and comes back finds what they had chosen.
  const before = useRef<{ story: number | null; own: CampaignDraft | null }>({ story: draft.adventure_story ?? null, own: null });
  const pick = (story: ReadyStory | undefined) => {
    if (!ready) before.current.own = draft;
    if (story) before.current.story = story.number;
    if (story) onDraftChange({ ...draft, title: story.title, tone: story.tone, setting: story.setting,
      adventure_story: story.number, adventure_document_id: null, start_level: story.level });
  };
  const begin = (idea: Pick<SettingIdea, "title" | "tone" | "setting">) => onDraftChange({ ...draft, title: idea.title, tone: idea.tone, setting: idea.setting, adventure_story: null, adventure_document_id: null });
  const level = draft.start_level ?? 1;
  const chosenStory = ready ? stories?.find((story) => story.number === draft.adventure_story) : undefined;
  const conceptValid = Boolean(draft.title.trim() && draft.setting.trim() && draft.tone.trim());
  const canCreate = conceptValid && Boolean(protagonistId);
  const protagonist = heroes.find((hero) => hero.id === protagonistId);
  const cameFrom = protagonist ? veteranOf(protagonist.resources_json) : "";
  const least = cameFrom ? protagonist!.level : 1;
  return <Dialog titleId="create-campaign-title" onClose={creating ? () => undefined : onCancel} className="campaign-dialog">
    <div className="modal-head"><div><span className="eyebrow">New adventure · Step {step} of 3</span>
      <h2 ref={heading} tabIndex={-1} id="create-campaign-title">{step === 1 ? "Shape your world" : step === 2 ? "Choose your party" : "Review your adventure"}</h2></div>
      <button type="button" className="icon-button" onClick={onCancel} disabled={creating} aria-label="Close campaign setup"><X size={17} /></button></div>
    <div className="step-progress" role="img" aria-label={`Step ${step} of 3`}><span className={step >= 1 ? "active" : ""} /><span className={step >= 2 ? "active" : ""} /><span className={step >= 3 ? "active" : ""} /></div>

    {step === 1 && <div className="wizard-page">
      <div className="start-kind" role="group" aria-label="Where the story comes from">
        <button type="button" aria-pressed={ready} data-dialog-initial-focus={ready || undefined} onClick={() => { if (!ready) pick(stories?.find((story) => story.number === before.current.story) ?? stories?.find((story) => story.title === draft.title) ?? stories?.[0]); }}>
          <strong>Ready-made adventure</strong><span>A whole story with secrets, foes and an ending</span></button>
        <button type="button" aria-pressed={!ready} onClick={() => { if (ready) begin(before.current.own ?? OPEN_IDEAS[Math.floor(Math.random() * OPEN_IDEAS.length)]!); }}>
          <strong>My own idea</strong><span>Free play from a few lines of yours, or an adventure PDF</span></button>
      </div>
      {ready && <><p className="step-intro">The GM knows the whole story and keeps its secrets. Go anywhere you like: it bends round you. Foes are matched to your party, so a hero of any level can play any of them.</p>
        <StoryShelf stories={stories} chosen={draft.adventure_story ?? null} onChoose={pick} />
        <div className="campaign-form-grid"><label className="full-field"><span>Campaign title</span><input value={draft.title} maxLength={120} onChange={(event) => onDraftChange({ ...draft, title: event.target.value })} /></label></div></>}
      {!ready && <><p className="step-intro">Give your Dungeon Master a strong starting point. You can keep the example or make it entirely yours.
      {" "}<button type="button" className="link-button" onClick={() => {
        const at = SETTING_IDEAS.findIndex((idea) => idea.title === draft.title);
        const next = SETTING_IDEAS[(at + 1) % SETTING_IDEAS.length]!;
        onDraftChange({ ...draft, title: next.title, tone: next.tone, setting: next.setting });
      }}>Try another idea</button></p>
      <div className="open-ideas" role="group" aria-label="Ten beginnings that are ready">
        {OPEN_IDEAS.map((idea) => <button type="button" key={idea.title} className="secondary" aria-pressed={draft.setting === idea.setting} title={idea.setting} onClick={() => begin(idea)}>{idea.title}</button>)}
      </div>
      <p className="hint open-ideas-note" role="status">{OPEN_IDEAS.some((idea) => idea.setting === draft.setting)
        ? "This one begins at once, and there's something behind it that only the GM knows. Change the setting, and the GM works out its own."
        : "While you read the first scene, the GM works out what's really going on."}</p>
      <div className="campaign-form-grid"><label><span>Campaign title</span><input autoFocus data-dialog-initial-focus value={draft.title} maxLength={120} onChange={(event) => onDraftChange({ ...draft, title: event.target.value })} /></label>
        <label><span>Tone</span><input value={draft.tone} maxLength={160} placeholder="Hopeful, eerie, swashbuckling..." onChange={(event) => onDraftChange({ ...draft, tone: event.target.value })} /></label>
        <label className="full-field"><span>Setting brief</span><textarea value={draft.setting} maxLength={2000} placeholder="Where does this story begin, and what makes it interesting?" onChange={(event) => onDraftChange({ ...draft, setting: event.target.value })} /></label>
        <label className="full-field"><span>Play a published adventure</span>
          <select aria-label="Play a published adventure" value={draft.adventure_document_id ?? ""} onChange={(event) => {
            const id = event.target.value ? Number(event.target.value) : null;
            const book = lore.find((document) => document.id === id);
            onDraftChange({ ...draft, adventure_document_id: id, ...(book ? { title: bookName(book.filename) } : {}) });
          }}>
            <option value="">None: free play</option>
            {adventureBooks(lore).map((document) => <option key={document.id} value={document.id}>{bookName(document.filename)}</option>)}
          </select>
          <small className="hint">Mark a PDF as an adventure in the Lore Library. The GM follows its story, but you can roam.</small>
        </label></div></>}</div>}

    {step === 2 && <div className="wizard-page party-step"><label className="start-level"><span>Starting level</span>
      <select value={Math.max(level, least)} aria-describedby="start-level-note" onChange={(event) => onDraftChange({ ...draft, start_level: Number(event.target.value) })}>
        {Array.from({ length: 20 }, (_, at) => at + 1).filter((one) => one >= least).map((one) => <option key={one} value={one}>{one === 1 ? "1 (a new hero)" : one}</option>)}
      </select>
      <small className="hint" id="start-level-note">{cameFrom ? `${protagonist!.name} comes from ${cameFrom} at level ${protagonist!.level}, with everything they won there. Foes will be matched to that.` : level === 1 ? "Everybody begins at the beginning." : `The whole party begins at level ${level}, with ${level >= 5 ? "gold and magic items" : "a magic trinket"} to match. Their choices are waiting on the Party sheet.`}
        {chosenStory && level < chosenStory.level ? ` ${chosenStory.title} is best from level ${chosenStory.level}, but its foes will be matched to you.` : ""}</small></label><section><div className="picker-section-title"><Shield size={14} /> Your protagonist</div>
      <p className="hint">This is the character you control directly.</p><div className="hero-picker-list">{heroes.length === 0 && <p className="empty-note">Create a hero in the Hero Library before starting a campaign.</p>}
        {heroes.map((hero) => <HeroChoice key={hero.id} hero={hero} selected={protagonistId === hero.id} onClick={() => onSelectProtagonist(hero.id)} />)}</div></section>
      {protagonistId && heroes.length > 1 && <section><div className="picker-section-title">Optional companions</div><p className="hint">The Dungeon Master controls companions during the adventure.</p>
        <div className="hero-picker-list compact">{heroes.filter((hero) => hero.id !== protagonistId).map((hero) => <HeroChoice key={hero.id} hero={hero} selected={companionIds.includes(hero.id)} onClick={() => onToggleCompanion(hero.id)} />)}</div></section>}</div>}

    {step === 3 && <div className="wizard-page review-page"><section className="review-card"><Sparkles size={22} /><div><span className="eyebrow">Campaign</span><h3>{draft.title}</h3><p>{draft.setting}</p><small>{draft.tone}</small></div></section>
      <section className="review-card"><Shield size={22} /><div><span className="eyebrow">Party</span><h3>{protagonist?.name ?? "Choose a protagonist"}</h3><p>{protagonist ? `Level ${Math.max(level, protagonist.level)} ${protagonist.ancestry} ${protagonist.character_class}` : "Return to the previous step to choose your hero."}</p><small>{companionIds.length ? `${companionIds.length} companion${companionIds.length === 1 ? "" : "s"}` : "Solo adventure"}</small></div></section>
      <section className="lore-review"><div className="picker-section-title"><BookOpen size={14} /> Optional campaign lore</div><p className="hint">Ready PDFs help the DM stay grounded in your setting.</p>
        <div className="hero-picker-list compact">{lore.length === 0 && <p className="empty-note">Index a PDF in the Lore Library to attach it to a new adventure.</p>}
          {lore.map((document) => { const selected = selectedLoreIds.includes(document.id); const ready = document.status === "ready"; return <button type="button" className={selected ? "hero-select selected" : "hero-select"} key={document.id} disabled={!ready} onClick={() => onToggleLore(document.id)} aria-pressed={selected}>
            <strong>{document.filename}</strong><span>{ready ? `${document.chunks} indexed passages` : document.status}</span>{selected && <CheckCircle2 size={17} />}</button>; })}</div></section>
      {creating && <div className="creation-progress" role="status"><LoaderCircle className="spin" size={22} /><div><strong>Creating your world...</strong><span>Your opening scene will appear once the campaign is saved.</span></div></div>}</div>}

    <div className="modal-actions wizard-actions"><button type="button" className="secondary" disabled={creating} onClick={() => step === 1 ? onCancel() : setStep(step - 1)}>{step > 1 && <ArrowLeft size={16} />}{step === 1 ? "Cancel" : "Back"}</button>
      {step < 3 ? <button type="button" className="primary inline-primary" disabled={(step === 1 && !conceptValid) || (step === 2 && !protagonistId)} onClick={() => setStep(step + 1)}>Continue <ArrowRight size={16} /></button>
        : <button type="button" className="primary inline-primary" disabled={!canCreate || creating} onClick={onConfirm}>{creating ? <LoaderCircle className="spin" size={17} /> : <BookOpen size={17} />}{creating ? "Preparing adventure..." : "Begin Adventure"}</button>}</div>
  </Dialog>;
}

function HeroChoice({ hero, selected, onClick }: { hero: Hero; selected: boolean; onClick: () => void }) {
  return <button type="button" className={selected ? "hero-select selected" : "hero-select"} onClick={onClick} aria-pressed={selected}>
    <strong>{hero.name}</strong><span>Level {hero.level} · {hero.ancestry} {hero.character_class}{veteranOf(hero.resources_json) ? ` · from ${veteranOf(hero.resources_json)}` : ""}</span><small>{hero.backstory}</small>{selected && <CheckCircle2 size={17} />}
  </button>;
}
