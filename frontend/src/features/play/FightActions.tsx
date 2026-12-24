import { useEffect, useRef, useState } from "react";
import type { CombatActionOption, Encounter } from "../../types";
import { TryAnything } from "./TryAnything";

const MOVES = new Set(["move_lane", "cunning_action", "step_of_the_wind"]);
const SPELL_TAB = "tavernlight.spellTab";
type Lane = "front" | "back";
type Act = (encounterId: number, actionId: string, targetId: number | null, destinationLane?: Lane | null, slotLevel?: number | null, also?: string | null, words?: string) => Promise<void>;

function readTab(): string {
  try { return localStorage.getItem(SPELL_TAB) ?? "all"; } catch { return "all"; }
}

/** What the hero can do this turn: their own attacks and features first, then their path's moves,
 *  spells by level, and what anyone can do last. A spellcaster's spells come first. */
export function FightActions({ encounter, disabled, targetId, allyTargetId, heroLane, pathName = "Your path", waiting = false, onAct }: {
  encounter: Encounter;
  disabled: boolean;
  targetId: number | null;
  allyTargetId: number | null;
  heroLane?: string;
  /** What the hero's path is called: "Battle Master". */
  pathName?: string;
  waiting?: boolean;
  onAct: Act;
}) {
  const [destinationLane, setDestinationLane] = useState<Lane>("front");
  const [slotChoice, setSlotChoice] = useState<Record<string, number>>({});
  const [alsoChoice, setAlsoChoice] = useState<Record<string, string>>({});
  const [tab, setTabState] = useState(readTab);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  useEffect(() => { setDestinationLane(heroLane === "front" ? "back" : "front"); }, [encounter.id, encounter.round_number, heroLane]);
  useEffect(() => {
    // Number keys 1-9 pick fight actions, unless you are typing somewhere.
    const pick = (event: globalThis.KeyboardEvent) => {
      if (event.ctrlKey || event.metaKey || event.altKey || !/^[1-9]$/.test(event.key)) return;
      const place = event.target;
      if (place instanceof Element && place.closest("input, textarea, select, [contenteditable=true]")) return;
      const button = buttons.current[Number(event.key) - 1];
      if (button && !button.disabled) { event.preventDefault(); button.click(); }
    };
    window.addEventListener("keydown", pick);
    return () => window.removeEventListener("keydown", pick);
  }, []);
  const setTab = (value: string) => {
    setTabState(value);
    try { localStorage.setItem(SPELL_TAB, value); } catch { /* it lasts until the page closes */ }
  };
  const spells = encounter.legal_actions.filter((action) => action.group === "spells");
  const moves = encounter.legal_actions.filter((action) => action.group === "path");
  const tactics = encounter.legal_actions.filter((action) => action.group === "tactics" && action.id !== "improvise");
  const others = encounter.legal_actions.filter((action) => !action.group && action.id !== "improvise");
  const anything = encounter.legal_actions.some((action) => action.id === "improvise");
  const going = spells.filter((action) => action.id.startsWith("again_"));
  const fresh = spells.filter((action) => !action.id.startsWith("again_"));
  const levels = [...new Set(fresh.map((action) => action.spell_level ?? 0))].sort((a, b) => a - b);
  const open = levels.some((level) => String(level) === tab) ? tab : "all";
  const shown = [...going, ...fresh.filter((action) => open === "all" || String(action.spell_level ?? 0) === open)];
  const casterFirst = fresh.some((action) => action.spell_level === 0);
  // Keys follow what's on the screen from the top.
  const ordered = casterFirst ? [...shown, ...moves, ...others, ...tactics] : [...others, ...moves, ...shown, ...tactics];
  buttons.current = [];
  const control = (action: CombatActionOption) => {
    const index = ordered.indexOf(action);
    const isMove = MOVES.has(action.id);
    const target = action.target_type === "ally" ? allyTargetId : action.requires_target ? targetId : null;
    const targetName = encounter.combatants.find((combatant) => combatant.id === target)?.name;
    const slots = action.slot_levels && action.slot_levels.length > 1 ? action.slot_levels : null;
    const pairs = action.also ?? [];
    const also = pairs.some((one) => one.id === alsoChoice[action.id]) ? alsoChoice[action.id]! : "";
    const wrongTarget = Boolean(action.only_targets && target !== null && !action.only_targets.includes(target));
    const edge = (target !== null ? action.edges?.[String(target)] : undefined) ?? action.edge;
    return <div className={`combat-action-control${isMove || slots || pairs.length ? " movement" : ""}`} key={action.id}>
      {isMove && <label className="lane-choice"><span>Destination</span><select value={destinationLane}
        disabled={disabled} onChange={(event) => setDestinationLane(event.target.value as Lane)}
        aria-label={`${action.label} destination`}>
        <option value="front">Front lane</option><option value="back">Back lane</option>
      </select></label>}
      {slots && <label className="lane-choice"><span>{action.group === "spells" ? "Cast at" : "Slot"}</span><select
        value={slotChoice[action.id] ?? slots[0]} disabled={disabled}
        onChange={(event) => setSlotChoice((current) => ({ ...current, [action.id]: Number(event.target.value) }))}
        aria-label={`${action.label} slot level`}>
        {slots.map((level) => <option key={level} value={level}>Level {level}</option>)}
      </select></label>}
      {pairs.length > 0 && <label className="lane-choice"><span>And also</span><select value={also} disabled={disabled}
        onChange={(event) => setAlsoChoice((current) => ({ ...current, [action.id]: event.target.value }))}
        aria-label={`${action.label}: a second effect`}>
        <option value="">Nothing more</option>
        {pairs.map((one) => <option key={one.id} value={one.id}>{one.label}</option>)}
      </select></label>}
      <button type="button" ref={(element) => { if (element) buttons.current[index] = element; }}
        aria-keyshortcuts={index < 9 ? String(index + 1) : undefined}
        disabled={disabled || wrongTarget || (action.requires_target && !target)}
        title={`${action.description}${action.resource ? ` · ${action.resource}` : ""}`}
        onClick={() => void onAct(encounter.id, action.id, target, isMove ? destinationLane : null,
          slots ? (slotChoice[action.id] ?? null) : null, ...(also ? [also] : []))}>
        <strong>{index < 9 && <kbd className="action-key" aria-hidden="true">{index + 1}</kbd>}{action.label}</strong>
        <small>{action.description}{action.resource ? ` · ${action.resource}` : ""}</small>
        {edge && <small className="action-edge" data-good={edge.startsWith("Advantage:") ? "yes" : undefined}>{edge}</small>}
        {targetName && (wrongTarget
          ? <small className="action-target">Won't work on {targetName}: pick another foe</small>
          : <small className="action-target">Target: {targetName}</small>)}
      </button>
    </div>;
  };
  const spellPart = spells.length > 0 && (
    <div className="spell-actions" role="group" aria-label="Spells" key="spells">
      <div className="spell-tabs">
        <strong>Spells</strong>
        {levels.length > 1 && [["all", "All"], ...levels.map((level) => [String(level), level ? `Level ${level}` : "Cantrips"])].map(([value, label]) => (
          <button type="button" key={value} aria-pressed={open === value} onClick={() => setTab(value!)}>{label}</button>
        ))}
      </div>
      <div className="action-row">{shown.map(control)}</div>
    </div>
  );
  const otherPart = others.length > 0 && <div className="action-row" key="others">{others.map(control)}</div>;
  const named = (key: string, title: string, actions: CombatActionOption[]) => actions.length > 0 && (
    <div className="spell-actions" role="group" aria-label={title} key={key}>
      <div className="spell-tabs"><strong>{title}</strong></div>
      <div className="action-row">{actions.map(control)}</div>
    </div>
  );
  const pathPart = named("path", pathName, moves);
  const tacticsPart = named("tactics", "Anyone can", tactics);
  return (
    <div className="combat-actions">
      {anything && <TryAnything encounter={encounter} disabled={disabled} targetId={targetId}
        onTry={(id, target, words) => onAct(id, "improvise", target, null, null, null, words)} />}
      {casterFirst ? [spellPart, pathPart, otherPart, tacticsPart] : [otherPart, pathPart, spellPart, tacticsPart]}
      {encounter.legal_actions.length === 0 && waiting && <span className="hint">The party is resolving its turn.</span>}
    </div>
  );
}
