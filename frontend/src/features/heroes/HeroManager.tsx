import { CLASS_KITS } from "../../lib/classKits";
import { ClassIcon } from "../../components/ClassIcon";
import { Edit3, Plus, Save, Shield, Trash2, UserPlus, X } from "lucide-react";
import { useState } from "react";
import { Dialog } from "../../components/Dialog";
import type { Hero, HeroPayload } from "../../types";
import { AbilityScores, type Scores } from "./AbilityScores";
import { suggestName } from "../../lib/heroNames";

const EMPTY_HERO: HeroPayload = {
  name: "",
  ancestry: "Human",
  character_class: "Fighter",
  backstory: "",
  inventory: []
};

// Mirrors the game's backgrounds: who the hero was before, and the two skills it brings.
const BACKGROUNDS: { key: string; name: string; skills: [string, string]; summary: string }[] = [
  { key: "acolyte", name: "Acolyte", skills: ["Insight", "Religion"], summary: "Raised in a temple." },
  { key: "criminal", name: "Criminal", skills: ["Deception", "Stealth"], summary: "Knows the underworld." },
  { key: "folk_hero", name: "Folk Hero", skills: ["Animal Handling", "Survival"], summary: "Common folk remember you." },
  { key: "noble", name: "Noble", skills: ["History", "Persuasion"], summary: "Born to a family of rank." },
  { key: "sage", name: "Sage", skills: ["Arcana", "History"], summary: "Years among books." },
  { key: "soldier", name: "Soldier", skills: ["Athletics", "Intimidation"], summary: "Served in a company." },
  { key: "outlander", name: "Outlander", skills: ["Athletics", "Survival"], summary: "Grew up in the wilds." },
  { key: "charlatan", name: "Charlatan", skills: ["Deception", "Sleight of Hand"], summary: "A con artist with a false name." },
  { key: "entertainer", name: "Entertainer", skills: ["Acrobatics", "Performance"], summary: "A performer at home on a stage." },
  { key: "guild_artisan", name: "Guild Artisan", skills: ["Insight", "Persuasion"], summary: "A member of a trade guild." }
];

function backgroundOf(resourcesJson: string): string {
  try { return String((JSON.parse(resourcesJson || "{}") as { background?: string }).background ?? ""); } catch { return ""; }
}

function parseInventory(value: string): string[] {
  try {
    const parsed: unknown = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

const ANCESTRY_NOTES: Record<string, string> = {
  Human: "+1 to every ability. Adaptable and everywhere.",
  Elf: "+2 Dexterity, +1 Intelligence. Sees in the dark.",
  Dwarf: "+2 Constitution, +1 Wisdom. Sturdy and slower; half damage from poison; sees in the dark.",
  Halfling: "+2 Dexterity, +1 Charisma. Small and nimble; Lucky: a natural 1 on your d20 is rolled again.",
  "Half-Elf": "+2 Charisma, +1 Dexterity and Constitution. Sees in the dark.",
  "Half-Orc": "+2 Strength, +1 Constitution. Sees in the dark; Relentless Endurance: once a long rest, stay up on 1 HP instead of dropping.",
  Gnome: "+2 Intelligence, +1 Constitution. Small and clever, sees in the dark.",
  Tiefling: "+2 Charisma, +1 Intelligence. Infernal blood: half damage from fire; sees in the dark.",
  Dragonborn: "+2 Strength, +1 Charisma. Breath Weapon in fights: 1d10 at every foe, a few times a long rest."
};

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
    if (!draft.name.trim() || saving || (!editingId && scores === "incomplete")) return;
    const payload: HeroPayload = {
      ...draft,
      ...(!editingId && scores && scores !== "incomplete" ? scores : {}),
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

  return (
    <section className="panel hero-manager">
      <div className="panel-title">
        <UserPlus size={16} aria-hidden="true" />
        <span>Hero Library</span>
        <button type="button" className="icon-button hero-add" onClick={() => setShowForm(true)}
          aria-label="Create hero"><Plus size={15} /></button>
      </div>
      <div className="hero-list">
        {heroes.length === 0 && <p className="empty-note">No reusable heroes yet. Create one to begin an adventure.</p>}
        {heroes.map((hero) => (
          <article className="hero-row" key={hero.id}>
            <ClassIcon characterClass={hero.character_class} />
            <div>
              <strong>{hero.name}</strong>
              <small>
                {hero.ancestry} {hero.character_class}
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
        <div className="hero-form-grid">
          <label>
            <span>Ancestry</span>
            <select
              value={draft.ancestry}
              onChange={(event) => setDraft({ ...draft, ancestry: event.target.value })}
            >
              {Object.keys(ANCESTRY_NOTES).map((value) => <option key={value}>{value}</option>)}
            </select>
            <small className="pick-note" id="ancestry-note">{ANCESTRY_NOTES[draft.ancestry]}</small>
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
        <label>
          <span>Background</span>
          <select value={draft.background ?? ""} aria-describedby="background-note"
            onChange={(event) => setDraft({ ...draft, background: event.target.value || undefined })}>
            <option value="">None</option>
            {BACKGROUNDS.map((item) => <option key={item.key} value={item.key}>{item.name}</option>)}
          </select>
          {(() => {
            const chosen = BACKGROUNDS.find((item) => item.key === draft.background);
            return chosen ? (
              <small className="pick-note" id="background-note">{chosen.summary} Skilled in {chosen.skills[0]} and {chosen.skills[1]}.</small>
            ) : null;
          })()}
        </label>
        <label>
          <span>Backstory</span>
          <textarea
            value={draft.backstory}
            maxLength={4000}
            onChange={(event) => setDraft({ ...draft, backstory: event.target.value })}
          />
        </label>
        <label>
          <span>Starting inventory · separate items with commas</span>
          <input
            placeholder={CLASS_KITS[draft.character_class]
              ? `Leave empty for the ${draft.character_class} kit: ${CLASS_KITS[draft.character_class]!.join(", ")}, rations (3)`
              : undefined}
            value={draft.inventory.join(", ")}
            onChange={(event) =>
              setDraft({
                ...draft,
                inventory: event.target.value.split(",").map((item) => item.trim())
              })
            }
          />
        </label>
        {draft.inventory.some(Boolean) && <div className="inventory-chips" aria-label="Inventory preview">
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
          disabled={!draft.name.trim() || saving || (!editingId && scores === "incomplete")}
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
