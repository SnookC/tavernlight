import { Building2, Footprints, PenLine } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { PanelTitle, showPanel } from "../../components/PanelTitle";
import { HIGH, layTown, WIDE, type Spot } from "../../lib/town";
import type { TownPlace, TownSheet } from "../../types";

const ink = { stroke: "#4c341a", strokeWidth: 3, strokeLinejoin: "round", strokeLinecap: "round" } as const;
const ROOFS = ["#b8664a", "#a8553a", "#c07c50", "#94604a"];
const wall = "#f4ead2";

/** What stands for what, drawn small, with its feet at 0,0. */
const SIGNS: Record<string, React.ReactNode> = {
  inn: <g {...ink}><path d="M-22 0V-28H22V0z" fill="#ecd3a0" /><path d="M-27-28L-15-48H15L27-28z" fill="#8c5a2b" /><path d="M22-24H35M31-24V-13" fill="none" /><rect x="25" y="-14" width="12" height="10" fill="#d9a441" /><path d="M-5 0V-13H6V0" fill="#6b4423" /></g>,
  market: <g {...ink}><path d="M-34 0V-16H-4V0zM6 4V-12H36V4z" fill={wall} /><path d="M-38-16L-32-30H-6L0-16z" fill="#8c2f1b" /><path d="M2-12L8-26H34L40-12z" fill="#3f6b57" /><path d="M-24-30L-26-16M-14-30L-12-16M16-26L14-12M26-26L28-12" stroke={wall} /></g>,
  arms: <g {...ink}><path d="M-22 0V-24H22V0z" fill="#b9a37d" /><path d="M-27-24L0-42 27-24z" fill="#5d5348" /><path d="M10-36V-52H18V-31" fill="#8a7a66" /><path d="M-12-6H8L12-12H-10z" fill="#4c341a" /></g>,
  potions: <g {...ink}><path d="M-18 0V-30H18V0z" fill={wall} /><path d="M-23-30L0-48 23-30z" fill="#6b7f4a" /><path d="M-5-24H5M-3-24V-18L-9-7H9L3-18V-24" fill="#8fb35a" /></g>,
  magic: <g {...ink}><path d="M-14 0L-11-36H11L14 0z" fill="#8b82b8" /><path d="M-17-36L4-66 17-36z" fill="#4b3f7a" /><circle cy="-22" r="5" fill="#f2d56b" /></g>,
  temple: <g {...ink}><path d="M-26 0V-24H26V0z" fill="#fbf7ec" /><path d="M-31-24L0-44 31-24z" fill="#9aa7b0" /><path d="M-17 0V-24M-6 0V-24M6 0V-24M17 0V-24M0-44V-50" /><circle cy="-57" r="7" fill="#f2d56b" /></g>,
  hall: <g {...ink}><path d="M-28 0V-24H28V0z" fill="#ecd3a0" /><path d="M-32-24L-22-36H22L32-24z" fill="#a8502f" /><path d="M-8-36V-54H8V-36z" fill={wall} /><path d="M-11-54L0-68 11-54z" fill="#a8502f" /><circle cy="-45" r="4" fill="#fff" strokeWidth="2" /></g>,
  watch: <g {...ink}><path d="M-15 0V-36H15V0z" fill="#9aa7b0" /><path d="M-19-36V-48H-10V-43H-4V-48H4V-43H10V-48H19V-36z" fill="#8492a0" /><path d="M-6-10V-22M0-10V-22M6-10V-22" /></g>,
  library: <g {...ink}><path d="M-24 0V-26H24V0z" fill="#ecd3a0" /><path d="M-28-26L0-42 28-26z" fill="#5a6b8c" /><path d="M-15-4V-20M-8-4V-20M0-4V-20M8-4V-20M15-4V-20" /></g>,
  bank: <g {...ink}><path d="M-24 0V-28H24V0z" fill="#dcd6c8" /><path d="M-28-28H28V-35H-28z" fill="#9aa7b0" /><circle cy="-14" r="8" fill="#d9a441" /><path d="M0-18V-10" /></g>,
  theater: <g {...ink}><path d="M-26 0V-24Q0-46 26-24V0z" fill="#8c2f1b" /><path d="M-15 0V-17Q0-27 15-17V0" fill={wall} /><path d="M0-35V-50L12-45 0-41" fill="#d9a441" /></g>,
  pit: <g {...ink}><ellipse cy="-9" rx="28" ry="13" fill="#b9a37d" /><ellipse cy="-9" rx="17" ry="7" fill="#8c5a2b" /><path d="M-28-9V-20M28-9V-20M0-22V-31M-28-20Q0-38 28-20" fill="none" /></g>,
  stables: <g {...ink}><path d="M-28 0V-20H28V0z" fill="#c99a5f" /><path d="M-32-20L-20-34H20L32-20z" fill="#8c5a2b" /><path d="M-14 0V-13H-2V0M6 0V-13H18V0M-14-13L-2 0M6-13L18 0" fill="none" /></g>,
  harbor: <g {...ink}><path d="M-34 4H34M-22 4V16M0 4V16M22 4V16" strokeWidth="5" stroke="#8c5a2b" /><path d="M-14 0Q0 10 16 0L12-6H-10z" fill="#8c5a2b" /><path d="M1-6V-42L20-12zM-3-36V-12H-15z" fill="#fbf7ec" /></g>,
  yard: <g {...ink}><path d="M-22 0V-14Q-15-24-8-14V0zM4 0V-18Q11-28 18-18V0z" fill="#b6bcc0" /><path d="M28 0V-12M28-12Q16-28 28-48Q40-28 28-12" fill="#50683f" /></g>,
  home: <g {...ink}><path d="M-24 0V-26H24V0z" fill="#f7dfae" /><path d="M-29-26L0-50 29-26z" fill="#a8502f" /><path d="M-6 0V-14H6V0" fill="#6b4423" /><path d="M0-50V-68L18-62 0-56" fill="#d9a441" /></g>,
  lair: <g {...ink}><path d="M-20 0V-26H20V0z" fill="#5d5348" /><path d="M-25-26L4-44 25-26z" fill="#33291f" /><path d="M-10-16L-4-12M10-16L4-12M-7-6Q0-10 7-6" stroke="#e06a4c" fill="none" /></g>,
  gone: <g {...ink}><path d="M-12 0V-28Q0-42 12-28V0z" fill="#6d5bb5" /><circle cx="6" cy="-13" r="2.5" fill="#f2d56b" stroke="none" /><path d="M-20-36L-16-32M20-36L16-32M0-50V-44" /></g>,
  door: <g {...ink}><path d="M-15 0V-22H15V0z" fill={wall} /><path d="M-19-22L0-38 19-22z" fill="#c07c50" /><path d="M-4 0V-11H5V0" fill="#8c5a2b" /></g>,
  outside: <g {...ink}><path d="M-12 0V-18H12V0z" fill={wall} /><path d="M-16-18L0-32 16-18z" fill="#94743f" /><path d="M20 0V-9M20-9Q12-18 20-30Q28-18 20-9" fill="#6f8a4a" /></g>,
};
const drawn = (kind: string) => SIGNS[kind] ?? SIGNS.door;
const percent = (at: Spot) => ({ left: `${(at.x / WIDE) * 100}%`, top: `${((at.y - 20) / HIGH) * 100}%` });

/** What's worth knowing at a glance, in a few words. */
function stateOf(place: TownPlace): string {
  return [place.here && "you're here", place.trouble && "trouble", place.shut ? "shut for the night" : place.busy && "busy now", place.mine && "yours"].filter(Boolean).join(", ");
}

function Streets({ town }: { town: TownSheet }) {
  const plan = useMemo(() => layTown(town), [town]);
  const night = town.hour === "night", dusk = town.hour === "evening" || town.hour === "dawn";
  return (
    <svg viewBox={`0 0 ${WIDE} ${HIGH}`} aria-hidden="true" focusable="false">
      <rect width={WIDE} height={HIGH} fill="#d8cf9f" />
      {town.water === "sea" && <><path d="M0 612Q140 590 300 618T620 622 1000 594V760H0z" fill="#8fb4c4" /><path d="M0 612Q140 590 300 618T620 622 1000 594" fill="none" stroke="#f4ead2" strokeWidth="8" />
        {[[120, 680], [300, 708], [700, 690], [880, 716], [820, 650]].map(([x, y]) => <path key={x} d={`M${x} ${y}q10-8 20 0t20 0`} fill="none" stroke="#f4ead2" strokeWidth="4" strokeLinecap="round" />)}</>}
      {town.water === "river" && <><path d="M0 622Q200 590 420 640T1000 610" fill="none" stroke="#4c341a" strokeWidth="50" opacity=".25" /><path d="M0 622Q200 590 420 640T1000 610" fill="none" stroke="#8fb4c4" strokeWidth="44" /></>}
      {plan.roads.map((road) => <path key={road} d={road} fill="none" stroke="#efe4c2" strokeWidth="19" strokeLinecap="round" />)}
      {plan.trees.map((tree, index) => <g key={index} transform={`translate(${tree.x} ${tree.y})`}><path d="M0 0V-7" stroke="#6b4a28" strokeWidth="3" /><ellipse cy="-15" rx="9" ry="11" fill={index % 3 ? "#86a05a" : "#748f4c"} /></g>)}
      <path d={`M${plan.wall.map((one) => `${one.x.toFixed(1)} ${one.y.toFixed(1)}`).join("L")}z`} fill="#e6dbb4" stroke={town.size === "village" ? "#8fa05f" : "#6f6250"} strokeWidth={town.size === "village" ? 7 : 11} strokeLinejoin="round" strokeDasharray={town.size === "village" ? "14 9" : undefined} />
      {plan.roads.map((road) => <path key={`in ${road}`} d={road} fill="none" stroke="#f2e8c8" strokeWidth="17" strokeLinecap="round" />)}
      {town.water === "river" && <g {...ink}><path d="M425 606Q432 642 414 676M453 606Q458 642 442 676" fill="none" strokeWidth="6" stroke="#8c7a5e" /></g>}
      <ellipse cx="500" cy="352" rx="60" ry="42" fill="#f2e8c8" />
      {town.size !== "village" && plan.wall.filter((_, index) => index % 3 === 1).map((one) => <circle key={`${one.x}`} cx={one.x} cy={one.y} r="11" fill="#9d8f78" stroke="#4c341a" strokeWidth="3" />)}
      {town.size !== "village" && plan.gates.map((gate) => <g key={`${gate.x} ${gate.y}`} transform={`translate(${gate.x} ${gate.y})`} {...ink}><path d="M-15 12V-16H15V12z" fill="#9d8f78" /><path d="M-7 12V-2Q0-10 7-2V12" fill="#4c341a" /></g>)}
      {plan.houses.map((house, index) => <g key={index} transform={`translate(${house.x.toFixed(1)} ${house.y.toFixed(1)}) rotate(${house.turn.toFixed(1)})`} stroke="#7a5b38" strokeWidth="1.6" strokeLinejoin="round">
        <rect x={-house.wide / 2} y="-9" width={house.wide} height="10" fill="#f0e4c6" /><path d={`M${-house.wide / 2 - 2}-9L${-house.wide / 4}-18H${house.wide / 4}L${house.wide / 2 + 2}-9z`} fill={ROOFS[house.tone]} />
      </g>)}
      {(night || dusk) && <rect width={WIDE} height={HIGH} fill={night ? "#16204a" : "#d2691e"} opacity={night ? 0.5 : 0.14} />}
      {night && plan.houses.filter((house) => house.lit).map((house, index) => <circle key={index} cx={house.x} cy={house.y - 4} r="3.2" fill="#ffd978" />)}
      {town.places.map((place) => {
        const at = plan.at.get(place.key);
        return at && <g key={place.key} transform={`translate(${at.x} ${at.y})`} opacity={place.shut ? 0.72 : 1}>
          {(place.busy || place.here) && <ellipse cy="-14" rx="44" ry="34" fill={place.here ? "#f2d56b" : "#ffe9a8"} opacity={place.here ? 0.75 : night ? 0.5 : 0.55} />}
          {drawn(place.kind)}
          {place.trouble && <g transform="translate(26 -44)"><circle r="12" fill="#c0392b" stroke="#fff" strokeWidth="2.5" /><path d="M0-6V1M0 5V5.5" stroke="#fff" strokeWidth="3.5" strokeLinecap="round" /></g>}
          {place.here && <g transform="translate(0 -74)"><path d="M0 16L-10-2A11 11 0 1 1 10-2z" fill="#8c2f1b" stroke="#fff" strokeWidth="2.5" /><circle cy="-6" r="4" fill="#fff" /></g>}
        </g>;
      })}
    </svg>
  );
}

/** What there is to say about one place, and the way to it. */
function Place({ place, disabled, has, onSay }: { place: TownPlace; disabled: boolean; has: boolean; onSay: (words: string) => void }) {
  const state = stateOf(place);
  return (
    <article className="town-place" aria-live="polite">
      <header><strong>{place.name}</strong>{state && <small data-bad={place.trouble ? true : undefined}>{state}</small>}</header>
      {place.what && <p>{place.what}</p>}
      {place.keeper && <small>{place.keeper}.</small>}
      {place.trouble && <small className="town-trouble">{place.trouble.charAt(0).toUpperCase() + place.trouble.slice(1)}.</small>}
      {place.notes.map((note) => <small key={note}>{note}</small>)}
      <div className="job-actions">
        {place.say && !place.here && <button type="button" className="primary" disabled={disabled} onClick={() => onSay(place.say)}><Footprints size={14} aria-hidden="true" />Go there</button>}
        {place.panel && has && <button type="button" className="link-button" onClick={() => showPanel(place.panel)}>{place.opens}</button>}
      </div>
    </article>
  );
}

/** The town on one sheet: everything the story has named in it, and what a town has anyway. */
export function TownPanel({ town, disabled = false, onSay, onName }: {
  town: TownSheet; disabled?: boolean; onSay: (words: string) => void; onName?: (name: string) => Promise<string>;
}) {
  const [picked, setPicked] = useState("");
  const [name, setName] = useState<string | null>(null);
  const [panels, setPanels] = useState<string[]>([]);
  const places = town.places;
  const plan = useMemo(() => layTown(town), [town]);
  const shown = places.find((one) => one.key === picked) ?? places.find((one) => one.here) ?? places.find((one) => one.trouble) ?? places[0];
  useEffect(() => setPanels([...document.querySelectorAll<HTMLElement>("[data-panel]")].map((one) => one.dataset.panel ?? "")), [shown?.key, places.length]);
  if (!shown) return null;
  return (
    <section className="rail-panel town-panel">
      <PanelTitle id="town" icon={<Building2 size={16} aria-hidden="true" />}>{town.name || `The ${town.size}`}</PanelTitle>
      <div className="town-sheet" data-hour={town.hour}>
        <Streets town={town} />
        {places.map((place) => {
          const at = plan.at.get(place.key), state = stateOf(place);
          return at && <button key={place.key} type="button" className="town-spot" style={percent(at)} title={place.name} aria-pressed={place.key === shown.key}
            aria-label={state ? `${place.name}: ${state}` : place.name} onClick={() => setPicked(place.key)} />;
        })}
      </div>
      <Place key={shown.key} place={shown} disabled={disabled} has={panels.includes(shown.panel)} onSay={onSay} />
      {!town.in_town && <p className="panel-help">You're out of town just now. Go there takes you back.</p>}
      <details className="town-list"><summary>All {places.length} by name</summary>
        <ul>{places.map((place) => <li key={place.key}><button type="button" className="chip-button" aria-pressed={place.key === shown.key} data-new={place.new || undefined} onClick={() => setPicked(place.key)}>{place.name}{place.trouble ? " (trouble)" : ""}</button></li>)}</ul></details>
      {onName && (name === null
        ? <button type="button" className="link-button" onClick={() => setName(town.name)}><PenLine size={13} aria-hidden="true" /> {town.name ? "Call it something else" : `Name this ${town.size}`}</button>
        : <form className="town-name" onSubmit={(event) => { event.preventDefault(); void onName(name.trim()).then(() => setName(null), () => undefined); }}>
          <input aria-label={`What this ${town.size} is called`} value={name} maxLength={40} autoFocus onChange={(event) => setName(event.target.value)} />
          <button type="submit" className="secondary" disabled={name.trim() === town.name}>That's its name</button></form>)}
    </section>
  );
}
