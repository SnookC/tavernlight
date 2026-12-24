import { useState } from "react";
import { Sparkles, X } from "lucide-react";
import { Dialog } from "../../components/Dialog";
import type { MagicAtWork, StorySpell } from "../../types";

export type Caster = { id: number; name: string; hero: boolean; spells: StorySpell[] };
export type CastRequest = { spell: string; target_id?: number; ritual?: boolean; choice?: string };

const LONG_LIST = 10;

/** What a move says when a spell is cast in the story. The space at the end is for the player's own words. */
export function castingMove(caster: Caster, spell: StorySpell, ritual: boolean): string {
  return `${caster.hero ? "I cast" : `${caster.name} casts`} ${spell.name}${ritual ? " as a ritual" : ""} `;
}

/** Magic outside a fight: some spells the game carries out at once, the rest go into your next move. */
export function MagicDialog({ casters, friends, atWork, onCast, onSay, onLetGo, onClose }: {
  casters: Caster[];
  friends: { id: number; name: string }[];
  atWork: MagicAtWork[];
  onCast: (casterId: number, request: CastRequest) => Promise<string>;
  onSay: (move: string) => void;
  onLetGo: (casterId: number, spell: string) => Promise<void>;
  onClose: () => void;
}) {
  const [casterId, setCasterId] = useState(casters.find((one) => one.hero)?.id ?? casters[0]?.id ?? 0);
  const [wanted, setWanted] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const caster = casters.find((one) => one.id === casterId) ?? casters[0];
  const needle = wanted.trim().toLowerCase();
  const shown = (caster?.spells ?? []).filter((spell) => !needle || `${spell.name} ${spell.text}`.toLowerCase().includes(needle));
  const doing = async (work: () => Promise<string | void>) => {
    setBusy(true);
    setError("");
    try { setNote((await work()) ?? ""); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); } finally { setBusy(false); }
  };
  return (
    <Dialog titleId="magic-title" onClose={onClose} className="confirm-dialog market-dialog magic-dialog">
      <div className="modal-head"><div><span className="eyebrow">Outside a fight</span>
        <h2 id="magic-title"><Sparkles size={18} aria-hidden="true" /> Magic</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close the Magic list"><X size={17} /></button></div>
      {atWork.length > 0 && (
        <ul className="magic-at-work" aria-label="Magic at work">
          {atWork.map((one) => (
            <li key={`${one.caster_id} ${one.key}`}><span><strong>{one.name}</strong> <small>{one.caster}{one.on ? `, ${one.on}` : ""}, {one.ends}{one.held ? ", held" : ""}</small></span>
              <button type="button" className="link-button" disabled={busy} aria-label={`End ${one.name}`}
                onClick={() => void doing(() => onLetGo(Number(one.caster_id), one.key))}>End it</button></li>
          ))}
        </ul>
      )}
      <div className="market-controls">
        {casters.length > 1 && <label className="rest-dice-field"><span>Caster</span>
          <select value={caster?.id} onChange={(event) => { setCasterId(Number(event.target.value)); setWanted(""); }}>
            {casters.map((one) => <option key={one.id} value={one.id}>{one.name}</option>)}
          </select></label>}
        {(caster?.spells.length ?? 0) > LONG_LIST && <input type="search" aria-label="Narrow the list" placeholder="Narrow the list"
          value={wanted} onChange={(event) => setWanted(event.target.value)} />}
      </div>
      <ul className="market-list magic-list" aria-label={`${caster?.name}'s spells`} tabIndex={0}>
        {caster && shown.map((spell) => (
          <SpellRow key={`${caster.id} ${spell.key}`} caster={caster} spell={spell} friends={friends} busy={busy}
            onCast={(request) => void doing(() => onCast(caster.id, request))} onSay={onSay} />
        ))}
        {shown.length === 0 && <li><span>Nothing by that name.</span></li>}
      </ul>
      <p role="status" className="market-note">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" className="secondary" onClick={onClose}>Done</button></div>
    </Dialog>
  );
}

function SpellRow({ caster, spell, friends, busy, onCast, onSay }: {
  caster: Caster;
  spell: StorySpell;
  friends: { id: number; name: string }[];
  busy: boolean;
  onCast: (request: CastRequest) => void;
  onSay: (move: string) => void;
}) {
  const [target, setTarget] = useState(caster.id);
  const [choice, setChoice] = useState(spell.choices[0] ?? "");
  const cast = (ritual: boolean) => spell.now
    ? onCast({ spell: spell.key, ...(spell.who === "ally" ? { target_id: target } : {}), ...(ritual ? { ritual } : {}), ...(choice ? { choice } : {}) })
    : onSay(castingMove(caster, spell, ritual));
  return (
    <li>
      <span><strong>{spell.name}</strong> <small>{spell.level ? `Level ${spell.level}` : "Cantrip"}{spell.tags.length > 0 ? ` · ${spell.tags.join(" · ")}` : ""}</small>
        <small className="magic-text">{spell.text}</small>
        {spell.now && (spell.who === "ally" || spell.choices.length > 0) && <span className="magic-choices">
          {spell.who === "ally" && friends.length > 1 && <label><span>On</span>
            <select value={target} aria-label={`${spell.name}: on whom`} onChange={(event) => setTarget(Number(event.target.value))}>
              {friends.map((one) => <option key={one.id} value={one.id}>{one.name}</option>)}
            </select></label>}
          {spell.choices.length > 0 && <label><span>Ability</span>
            <select value={choice} aria-label={`${spell.name}: which ability`} onChange={(event) => setChoice(event.target.value)}>
              {spell.choices.map((one) => <option key={one} value={one}>{one[0]!.toUpperCase() + one.slice(1)}</option>)}
            </select></label>}
        </span>}
      </span>
      <span className="magic-buttons">
        {spell.cost !== "Ritual only" && <button type="button" className="secondary" disabled={busy || !spell.ready} aria-label={`Cast ${spell.name}`}
          onClick={() => cast(false)}>Cast{spell.now ? "" : "..."} {spell.level > 0 && <small>{spell.cost}</small>}</button>}
        {spell.ritual && <button type="button" className="secondary" disabled={busy} aria-label={`Cast ${spell.name} as a ritual`}
          title="No spell slot, but it takes ten minutes longer" onClick={() => cast(true)}>Ritual{spell.now ? "" : "..."} <small>No slot</small></button>}
      </span>
    </li>
  );
}
