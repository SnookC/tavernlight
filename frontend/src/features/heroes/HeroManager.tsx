import { CLASS_KITS, CLASS_PACKS } from "../../lib/classKits";
import { ClassIcon } from "../../components/ClassIcon";
import { Dices, Edit3, Plus, Save, Shield, Trash2, UserPlus, X } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import type { Hero, HeroPayload } from "../../types";
import { AbilityScores, type Scores } from "./AbilityScores";
import { suggestName } from "../../lib/heroNames";
import { surpriseHero } from "../../lib/surprise";
import { BACKGROUNDS, FOLK } from "../../lib/folk";
import { veteranOf } from "../../lib/veteran";
import { EMPTY_PAST, missing, OwnBackground } from "./OwnBackground";

const EMPTY_HERO: HeroPayload = {
  name: "",
  ancestry: "Human",
  character_class: "Fighter",
  backstory: "",
  inventory: []
};

const abilityName = (key: string) => key[0]!.toUpperCase() + key.slice(1);

function backgroundOf(resourcesJson: string): string {
  try { return String((JSON.parse(resourcesJson || "{}") as { background?: string }).background ?? ""); } catch { return ""; }
}

function spokenOf(resourcesJson: string): HeroPayload["spoken_of"] {
  try { return (JSON.parse(resourcesJson || "{}") as { spoken_of?: HeroPayload["spoken_of"] }).spoken_of; } catch { return undefined; }
}

function ownPastOf(resourcesJson: string): HeroPayload["own_background"] {
  try { return (JSON.parse(resourcesJson || "{}") as { own_past?: HeroPayload["own_background"] }).own_past; } catch { return undefined; }
}

function lineageOf(resourcesJson: string, choice: string | undefined): string {
  if (!choice) return "";
  try {
    const picks = (JSON.parse(resourcesJson || "{}") as { path_picks?: Record<string, string[]> }).path_picks ?? {};
    return Object.values(picks).flat().find((one) => FOLK.some((folk) => folk.choice?.options.some((option) => option.key === one))) ?? "";
  } catch { return ""; }
}

function parseInventory(value: string): string[] {
  try {
    const parsed: unknown = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

const CLASS_NOTES: Record<string, string> = {
  Fighter: "Armoured front-liner. Second Wind heals; Action Surge hits twice as hard.",
  Barbarian: "Toughest hit points. Rage for extra damage and half damage taken.",
  Paladin: "Heavy armour and faith. Lay on Hands heals and spells from level 1; Divine Smite from level 2.",
  Monk: "Fast unarmoured fighter. Flurry of Blows from level 2.",
  Rogue: "Sneaky and skilled. Sneak Attack deals big damage.",
  Ranger: "Bow and wilderness. Hunter's Mark and a little healing from level 1.",
  Cleric: "Healer with armour. Cure Wounds, Bless and Sacred Flame.",
  Druid: "Nature magic. Produce Flame, healing, Moonbeam and lightning.",
  Wizard: "Book of spells. Fire Bolt, Magic Missile, Shield and Fireball; fragile.",
  Sorcerer: "Born with magic. Fire Bolt, Magic Missile and Fireball; fragile.",
  Warlock: "Pact magic. Eldritch Blast at will, Hex, and a few strong spell slots.",
  Bard: "Music and words. Inspires allies, heals, and mocks foes to pieces."
};

export function HeroManager({
  heroes,
  onCreate,
  onUpdate,
  onDelete
}: {
  heroes: Hero[];
  onCreate: (payload: HeroPayload) => Promise<void>;
  onUpdate: (id: number, payload: HeroPayload) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}) {
  const [draft, setDraft] = useState<HeroPayload>(EMPTY_HERO);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [scores, setScores] = useState<Scores | null | "incomplete">(null);

  function edit(hero: Hero) {
    setEditingId(hero.id);
    setShowForm(true);
    setConfirmDeleteId(null);
    setDraft({
      name: hero.name,
      ancestry: hero.ancestry,
      character_class: hero.character_class,
      backstory: hero.backstory,
      background: backgroundOf(hero.resources_json) || undefined,
      spoken_of: spokenOf(hero.resources_json),
      own_background: ownPastOf(hero.resources_json),
      lineage: lineageOf(hero.resources_json, FOLK.find((folk) => folk.name === hero.ancestry)?.choice?.label) || undefined,
      inventory: parseInventory(hero.inventory_json),
      strength: hero.strength,
      dexterity: hero.dexterity,
      constitution: hero.constitution,
      intelligence: hero.intelligence,
      wisdom: hero.wisdom,
      charisma: hero.charisma
    });
  }

  function reset() {
    setScores(null);
    setEditingId(null);
    setDraft(EMPTY_HERO);
    setShowForm(false);
  }

  async function save() {
    if (!draft.name.trim() || saving || unfinished) return;
    const payload: HeroPayload = {
      ...draft,
      ...(!editingId && scores && scores !== "incomplete" ? scores : {}),
      ...(kind ? { lineage: kind.key } : {}),
      name: draft.name.trim(),
      ancestry: draft.ancestry.trim() || "Human",
      character_class: draft.character_class.trim() || "Fighter",
      backstory: draft.backstory.trim() || "An adventurer looking for a reason to risk everything.",
      inventory: draft.inventory.map((item) => item.trim()).filter(Boolean)
    };
    setSaving(true);
    try {
      if (editingId) await onUpdate(editingId, payload);
      else await onCreate(payload);
      reset();
    } catch {
      // The application-level error banner owns mutation failures.
    } finally {
      setSaving(false);
    }
  }

  const folk = FOLK.find((item) => item.name === draft.ancestry);
  const kind = folk?.choice?.options.find((option) => option.key === draft.lineage) ?? folk?.choice?.options[0];
  const own = draft.background === "own" ? draft.own_background ?? EMPTY_PAST : undefined;
  const past = BACKGROUNDS.find((item) => item.key === draft.background);
  const raised = past?.abilities ?? (own?.abilities.length === 3 ? own.abilities : undefined);
  const cameFrom = editingId ? veteranOf(heroes.find((hero) => hero.id === editingId)?.resources_json ?? "") : "";
  const unfinished = (!editingId && scores === "incomplete") || Boolean(own && missing(own));
  const spread = draft.raise_even ? "even" : draft.raise_two && draft.raise_one ? `${draft.raise_two} ${draft.raise_one}` : "";

  return (
    <section className="panel hero-manager">
      <div className="panel-title">
        <UserPlus size={16} aria-hidden="true" />
        <span>Hero Library</span>
        <button type="button" className="secondary hero-add" onClick={() => setShowForm(true)}><Plus size={15} aria-hidden="true" /> Create hero</button>
      </div>
      <div className="hero-list">
        {heroes.length === 0 && <p className="empty-note">No reusable heroes yet. Create one to begin an adventure.</p>}
        {heroes.map((hero) => (
          <article className="hero-row" key={hero.id}>
            <ClassIcon characterClass={hero.character_class} />
            <div>
              <strong>{hero.name}</strong>
              <small>
                {hero.ancestry} {hero.character_class}{veteranOf(hero.resources_json) && `, level ${hero.level}, from ${veteranOf(hero.resources_json)}`}
              </small>
            </div>
            <button
              type="button"
              className="icon-button"
              onClick={() => edit(hero)}
              aria-label={`Edit ${hero.name}`}
            >
              <Edit3 size={14} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="icon-button danger"
              onClick={() => setConfirmDeleteId(hero.id)}
              aria-label={`Delete ${hero.name}`}
            >
              <Trash2 size={14} aria-hidden="true" />
            </button>
          </article>
        ))}
      </div>

      {showForm && <><div className="form-stack">
        {!editingId && <button type="button" className="secondary surprise" title="A folk, a class, a past, a name and a reason to be on the road. Change what you like."
          onClick={() => setDraft(surpriseHero())}><Dices size={15} aria-hidden="true" /> Surprise me</button>}
        <label>
          <span>Hero name</span>
          <input
            value={draft.name}
            maxLength={100}
            onChange={(event) => setDraft({ ...draft, name: event.target.value })}
          />
        </label>
        <button type="button" className="link-button name-suggest"
          onClick={() => setDraft({ ...draft, name: suggestName(draft.ancestry, draft.name) })}>Suggest a name</button>
        {cameFrom && <p className="hint">{draft.name || "This hero"} comes from {cameFrom}. What they lived through stays as it is: only the name and the backstory can be changed.</p>}
        <label>
          <span>Spoken of as</span>
          <select value={draft.spoken_of ?? ""} aria-describedby="spoken-note"
            onChange={(event) => setDraft({ ...draft, spoken_of: (event.target.value || undefined) as HeroPayload["spoken_of"] })}>
            <option value="">Let the story decide</option>
            <option value="she">She</option>
            <option value="he">He</option>
            <option value="they">They</option>
          </select>
          <small className="pick-note" id="spoken-note">{draft.spoken_of === "she" ? "Madam or miss, and never sir." : draft.spoken_of === "he" ? "Sir, and never madam." : draft.spoken_of === "they" ? "Friend, or traveler. Neither sir nor madam." : "People may guess, and guess wrong."}</small>
        </label>
        {!cameFrom && <><div className="hero-form-grid">
          <label>
            <span>Ancestry</span>
            <select
              value={draft.ancestry}
              onChange={(event) => setDraft({ ...draft, ancestry: event.target.value, lineage: undefined })}
            >
              {FOLK.map((item) => <option key={item.name}>{item.name}</option>)}
            </select>
            <small className="pick-note" id="ancestry-note">{folk?.note}</small>
          </label>
          <label>
            <span>Class</span>
            <select
              value={draft.character_class}
              onChange={(event) => setDraft({ ...draft, character_class: event.target.value })}
            >
              {Object.keys(CLASS_NOTES).map((value) => <option key={value}>{value}</option>)}
            </select>
            <small className="pick-note" id="character_class-note">{CLASS_NOTES[draft.character_class]}</small>
          </label>
        </div>
        {folk?.choice && <label>
          <span>{folk.choice.label}</span>
          <select value={kind?.key} aria-describedby="lineage-note"
            onChange={(event) => setDraft({ ...draft, lineage: event.target.value })}>
            {folk.choice.options.map((option) => <option key={option.key} value={option.key}>{option.name}</option>)}
          </select>
          <small className="pick-note" id="lineage-note">{kind?.text}</small>
        </label>}
        <label>
          <span>Background</span>
          <select value={draft.background ?? ""} aria-describedby="background-note"
            onChange={(event) => setDraft({ ...draft, background: event.target.value || undefined, own_background: event.target.value === "own" ? draft.own_background ?? EMPTY_PAST : undefined,
              raise_two: undefined, raise_one: undefined, raise_even: undefined })}>
            <option value="">None (+2 and +1 where your class needs them)</option>
            {BACKGROUNDS.map((item) => <option key={item.key} value={item.key}>{item.name}</option>)}
            <option value="own">Make your own…</option>
          </select>
          {past && <small className="pick-note" id="background-note">{past.summary} Skilled in {past.skills[0]} and {past.skills[1]}. Feat: {past.feat}.</small>}
        </label>
        {own && <OwnBackground past={own} onChange={(next) => setDraft({ ...draft, own_background: next, raise_two: undefined, raise_one: undefined })} />}
        {!editingId && raised && <label>
          <span>Ability increases</span>
          <select value={spread} onChange={(event) => {
            const [two, one] = event.target.value.split(" ");
            setDraft({ ...draft, raise_even: event.target.value === "even" || undefined, raise_two: one ? two : undefined, raise_one: one });
          }}>
            <option value="">+2 and +1 where a {draft.character_class.toLowerCase()} needs them</option>
            {raised.flatMap((two) => raised.filter((one) => one !== two).map((one) => (
              <option key={`${two} ${one}`} value={`${two} ${one}`}>+2 {abilityName(two)}, +1 {abilityName(one)}</option>
            )))}
            <option value="even">+1 to {raised.map(abilityName).join(", ")}</option>
          </select>
        </label>}
        </>}
        <label>
          <span>Backstory</span>
          <textarea
            value={draft.backstory}
            maxLength={4000}
            onChange={(event) => setDraft({ ...draft, backstory: event.target.value })}
          />
        </label>
        {!cameFrom && <label>
          <span>Starting inventory · separate items with commas</span>
          <input
            placeholder={CLASS_KITS[draft.character_class]
              ? `Leave empty for the ${draft.character_class} kit: ${CLASS_KITS[draft.character_class]!.join(", ")}, and ${CLASS_PACKS[draft.character_class] ?? "an explorer's pack"}`
              : undefined}
            value={draft.inventory.join(", ")}
            onChange={(event) =>
              setDraft({
                ...draft,
                inventory: event.target.value.split(",").map((item) => item.trim())
              })
            }
          />
        </label>}
        {!cameFrom && draft.inventory.some(Boolean) && <div className="inventory-chips" aria-label="Inventory preview">
          {draft.inventory.filter(Boolean).map((item, index) => <span key={`${item}-${index}`}>{item}</span>)}
        </div>}
        {!editingId && <AbilityScores onChange={setScores} />}
        <p className="hint">Proficiencies, equipment and class actions are prepared automatically.</p>
      </div>

      <div className="hero-actions">
        {editingId && (
          <button type="button" className="secondary" onClick={reset} disabled={saving}>
            <X size={16} aria-hidden="true" /> Cancel
          </button>
        )}
        <button
          type="button"
          className="primary"
          onClick={save}
          disabled={!draft.name.trim() || saving || unfinished}
        >
          <Save size={16} aria-hidden="true" /> {editingId ? "Save Hero" : "Add Hero"}
        </button>
      </div></>}
      {confirmDeleteId !== null && (() => {
        const hero = heroes.find((item) => item.id === confirmDeleteId);
        return <Dialog titleId="delete-hero-title" onClose={() => setConfirmDeleteId(null)} className="confirm-dialog">
          <div className="modal-head"><div><span className="eyebrow">Remove from library</span><h2 id="delete-hero-title">Delete {hero?.name ?? "this hero"}?</h2></div>
            <button type="button" className="icon-button" onClick={() => setConfirmDeleteId(null)} aria-label="Cancel deletion"><X size={17} /></button></div>
          <p className="dialog-copy">Existing campaign characters are preserved, but this reusable hero cannot be selected for new adventures.</p>
          <div className="modal-actions"><button type="button" className="secondary" onClick={() => setConfirmDeleteId(null)}>Cancel</button>
            <button type="button" className="danger-button" onClick={async () => { try { await onDelete(confirmDeleteId); setConfirmDeleteId(null); } catch { /* Parent reports the error. */ } }}><Trash2 size={15} />Delete hero</button></div>
        </Dialog>;
      })()}
    </section>
  );
}
