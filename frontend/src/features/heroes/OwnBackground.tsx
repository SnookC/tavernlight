import type { OwnPast } from "../../types";
import { ORIGIN_FEATS, SKILLS, TOOLS } from "../../lib/folk";

const ABILITIES = ["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"];
const named = (key: string) => key[0]!.toUpperCase() + key.slice(1);

export const EMPTY_PAST: OwnPast = { name: "", abilities: [], skills: [], feat: "alert", tool: "" };

/** What is still missing, in plain words, or "" when the background is whole. */
export function missing(past: OwnPast): string {
  if (!past.name.trim()) return "Give your background a name.";
  if (past.abilities.length !== 3) return `Choose ${3 - past.abilities.length} more ${past.abilities.length === 2 ? "ability" : "abilities"}.`;
  if (past.skills.length !== 2) return `Choose ${2 - past.skills.length} more ${past.skills.length === 1 ? "skill" : "skills"}.`;
  return "";
}

/** A background of the player's own: by the 2024 rules three abilities, two skills, an origin feat and a tool. */
export function OwnBackground({ past, onChange }: { past: OwnPast; onChange: (past: OwnPast) => void }) {
  const feat = ORIGIN_FEATS.find((one) => one.key === past.feat);
  const tool = TOOLS.find((one) => one.key === past.tool);
  const toggle = (list: string[], key: string) => list.includes(key) ? list.filter((one) => one !== key) : [...list, key];
  const left = missing(past);
  return (
    <fieldset className="own-background">
      <legend>Your own background</legend>
      <label>
        <span>What were you before?</span>
        <input value={past.name} maxLength={40} placeholder="Lighthouse keeper, gravedigger, failed prophet…"
          onChange={(event) => onChange({ ...past, name: event.target.value })} />
      </label>
      <div role="group" aria-label="Three abilities it trained">
        <span>Three abilities it trained</span>
        <div className="own-picks">
          {ABILITIES.map((key) => {
            const on = past.abilities.includes(key);
            return <label key={key}><input type="checkbox" checked={on} disabled={!on && past.abilities.length >= 3}
              onChange={() => onChange({ ...past, abilities: toggle(past.abilities, key) })} /> {named(key)}</label>;
          })}
        </div>
      </div>
      <div role="group" aria-label="Two skills it taught you">
        <span>Two skills it taught you</span>
        <div className="own-picks">
          {SKILLS.map((name) => {
            const on = past.skills.includes(name);
            return <label key={name}><input type="checkbox" checked={on} disabled={!on && past.skills.length >= 2}
              onChange={() => onChange({ ...past, skills: toggle(past.skills, name) })} /> {name}</label>;
          })}
        </div>
      </div>
      <label>
        <span>Origin feat</span>
        <select value={past.feat} aria-describedby="own-feat-note" onChange={(event) => onChange({ ...past, feat: event.target.value })}>
          {ORIGIN_FEATS.map((one) => <option key={one.key} value={one.key}>{one.name}</option>)}
        </select>
        <small className="pick-note" id="own-feat-note">{feat?.text}</small>
      </label>
      <label>
        <span>A tool you know</span>
        <select value={past.tool} onChange={(event) => onChange({ ...past, tool: event.target.value })}>
          <option value="">None</option>
          {TOOLS.map((one) => <option key={one.key} value={one.key}>{one.name}</option>)}
        </select>
        {tool && <small className="pick-note">For {tool.text}.</small>}
      </label>
      {left && <small className="hint" role="status">{left}</small>}
    </fieldset>
  );
}
