import { useEffect, useState } from "react";
import type { HeroPath, PathChoiceGroup } from "../../types";
import type { PathOption } from "./SubclassChoice";

const LONG_LIST = 12;

/** Tick an option: it takes a place, or pushes out the one that has been there longest and may go. */
export function togglePick(chosen: string[], key: string, count: number, fixed: string[]): string[] {
  if (chosen.includes(key)) return fixed.includes(key) || count === 1 ? chosen : chosen.filter((one) => one !== key);
  if (chosen.length < count) return [...chosen, key];
  const out = [...chosen].reverse().find((one) => !fixed.includes(one));
  return out ? [...chosen.filter((one) => one !== out), key] : chosen;
}

/** The hero's path or class: what it gives, what's left of it today, what it leaves to choose, what's to come. */
export function PathCard({ name, card, of = "path", inFight, mine, onChoose, onAct }: {
  name: string;
  card: HeroPath;
  of?: "path" | "class" | "folk" | "feat";
  inFight: boolean;
  mine: boolean;
  onChoose?: (choice: string, picks: string[]) => Promise<void>;
  onAct?: (act: string) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const reached = card.features.filter((feature) => feature.reached);
  const later = card.features.filter((feature) => !feature.reached);
  const acts = card.acts ?? [];
  const shapes = acts.filter((act) => act.group === "shape");
  const button = (act: { key: string; label: string; note: string }) => (
    <button key={act.key} type="button" className="secondary" disabled={busy}
      onClick={async () => { setBusy(true); try { await onAct?.(act.key); } finally { setBusy(false); } }}>
      <strong>{act.label}</strong> <small>{act.note}</small>
    </button>
  );
  return (
    <details className="path-card"><summary>{card.name}</summary>
      {(card.pools.length > 0 || (card.notes ?? []).length > 0) && (
        <ul className="path-pools" aria-label={of === "feat" ? `What ${name}'s feats have left` : `What ${name}'s ${of} has left`}>
          {card.pools.map((pool) => <li key={pool.name}><strong>{pool.left}</strong> of {pool.most} {pool.name}</li>)}
          {(card.notes ?? []).map((note) => <li key={note}>{note}</li>)}
        </ul>
      )}
      {mine && onAct && !inFight && acts.length > shapes.length && (
        <div className="class-acts" role="group" aria-label={`Trades ${name} can make`}>
          {acts.filter((act) => act.group !== "shape").map(button)}
        </div>
      )}
      {mine && onAct && !inFight && shapes.length > 0 && (
        <details className="class-shapes"><summary>Take a beast's shape</summary>
          <div className="class-acts" role="group" aria-label={`Shapes ${name} can take`}>{shapes.map(button)}</div>
        </details>
      )}
      {mine && onChoose && card.choices.map((group) => (
        <PickGroup key={group.key} name={name} group={group} inFight={inFight} onChoose={(picks) => onChoose(group.key, picks)} />
      ))}
      <ul className="path-features" aria-label={of === "feat" ? `${name}'s feats` : `${name}'s ${of} features`}>
        {reached.map((feature) => <li key={`${feature.level} ${feature.name}`}><strong>{feature.name}</strong> <small>{feature.text}</small></li>)}
      </ul>
      {later.length > 0 && (
        <details className="path-later"><summary>Still to come</summary>
          <ul className="path-features">
            {later.map((feature) => <li key={`${feature.level} ${feature.name}`}><strong>Level {feature.level}: {feature.name}</strong> <small>{feature.text}</small></li>)}
          </ul>
        </details>
      )}
    </details>
  );
}

function PickGroup({ name, group, inFight, onChoose }: {
  name: string;
  group: PathChoiceGroup;
  inFight: boolean;
  onChoose: (picks: string[]) => Promise<void>;
}) {
  const [chosen, setChosen] = useState(group.chosen);
  const [busy, setBusy] = useState(false);
  const [wanted, setWanted] = useState("");
  const long = group.options.length > LONG_LIST;
  const needle = wanted.trim().toLowerCase();
  const kept = long && needle
    ? group.options.filter((option) => chosen.includes(option.key) || `${option.name} ${option.text}`.toLowerCase().includes(needle))
    : group.options;
  const shown = long
    ? [...kept].sort((a, b) => Number(group.chosen.includes(b.key)) - Number(group.chosen.includes(a.key)))
    : kept;
  useEffect(() => setChosen(group.chosen), [group]);
  const one = group.count === 1;
  const changed = [...chosen].sort().join() !== [...group.chosen].sort().join();
  return (
    <fieldset className="path-choice" disabled={inFight || busy}>
      <legend>{group.label}{one ? "" : `: ${chosen.length} of ${group.count}`}</legend>
      <small>{inFight ? "You can change this between fights." : group.note}</small>
      {long && <input type="search" aria-label="Narrow the list" placeholder="Narrow the list" value={wanted} onChange={(event) => setWanted(event.target.value)} />}
      <div className={long ? "path-options long" : "path-options"} tabIndex={long ? 0 : undefined}>
        {shown.map((option) => (
          <label key={option.key}>
            <input type={one ? "radio" : "checkbox"} name={`${name}-${group.key}`} checked={chosen.includes(option.key)}
              onChange={() => setChosen((current) => togglePick(current, option.key, group.count, group.fixed))} />
            <span><strong>{option.name}</strong> <small>{option.text}</small></span>
          </label>
        ))}
      </div>
      {changed && (
        <button type="button" className="secondary" disabled={chosen.length === 0}
          onClick={async () => { setBusy(true); try { await onChoose(chosen); } finally { setBusy(false); } }}>
          Keep {one ? "this" : "these"}
        </button>
      )}
    </fieldset>
  );
}

/** Before level 3: a look at the paths a hero will choose from. */
export function PathsAhead({ options }: { options: PathOption[] }) {
  return (
    <details className="path-card"><summary>Paths at level 3</summary>
      <ul className="path-features">
        {options.map((option) => <li key={option.key}><strong>{option.name}</strong> <small>{option.summary}</small></li>)}
      </ul>
    </details>
  );
}
