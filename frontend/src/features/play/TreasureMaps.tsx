import { Compass, Map as MapIcon, Shovel, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Dialog } from "../../components/Dialog";
import { PanelTitle } from "../../components/PanelTitle";
import type { Chart } from "../../types";

const S = 56;
const INK = "#4a2f1b";

/** Each landmark as an old hand would have drawn it, around the middle of its square. */
const DRAWN: Record<string, ReactNode> = {
  oak: <><path d="M0 18V-2M0 6L-9-4M0 4L9-7" /><circle cx="-10" cy="-9" r="7" /><circle cx="9" cy="-12" r="8" /></>,
  well: <><ellipse cx="0" cy="8" rx="12" ry="6" /><path d="M-12 8v7a12 6 0 0 0 24 0V8M-9 4V-12M9 4V-12M-13-10L0-19 13-10z" /></>,
  rock: <path d="M-17 13L-11-5 1-12 13-6 18 13zM-11-5L-3 3 1-12M-3 3L-1 13" />,
  mill: <><path d="M-9 16L-6-6H6L9 16zM-6-6L0-12 6-6" /><path d="M0-7L-15-18M0-7L14-19M0-7L-13 6" /></>,
  pond: <><ellipse cx="0" cy="3" rx="19" ry="11" /><path d="M-10 1q4-3 8 0t8 0M-4 7q4-3 8 0t6 0" /></>,
  hill: <path d="M-20 14Q-6-20 7 14M-2 0Q9-13 20 14M-9 5l3 4M-4 3l3 4" />,
  stones: <path d="M-16 15V-8h8V15M8 15V-8h8V15M-18-8V-14H18v6zM-3 15V2h6v13" />,
  cross: <path d="M0 17V-18M-10-9H10M-8 17H8" />,
  cabin: <path d="M-14 15V-1L0-13 14-1M14 5v10M-14 15H14M-4 15V5h8v10M-9 2l3-3M6-14q4-4 0-8" />,
  bridge: <path d="M-20 10Q0-14 20 10M-20 16Q0-6 20 16M-10 5v7M0 1v8M10 5v7M-18 20q5-3 9 0t9 0 9 0 9 0" />,
  grave: <><path d="M-9 14V-5a9 9 0 0 1 18 0v19zM-14 14H14M0-7V4M-4-3H4" /></>,
  tower: <path d="M-10 16V-9l4 4 4-7 4 8 4-3 4 25zM-3 16v-7h5v7M-6-1v4M4 1v4" />
};

function MapDialog({ chart, disabled, onDig, onClose }: {
  chart: Chart; disabled: boolean; onDig: (x: number, y: number) => Promise<string>; onClose: () => void;
}) {
  const [at, setAt] = useState<[number, number] | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const wide = chart.size * S;
  const taken = new Map(chart.marks.map((one) => [`${one.x},${one.y}`, one.name]));
  const holes = new Set(chart.dug.map(([x, y]) => `${x},${y}`));
  const spot = (x: number, y: number) => `${"ABCDEFGHIJ"[x]}${y + 1}`;
  const dig = async () => {
    if (!at) return;
    setBusy(true); setError("");
    try { setNote(await onDig(...at)); setAt(null); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <Dialog titleId="chart-title" onClose={onClose} className="confirm-dialog chart-dialog">
      <div className="modal-head"><div><span className="eyebrow">A treasure map</span><h2 id="chart-title">{chart.place.charAt(0).toUpperCase() + chart.place.slice(1)}</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={18} aria-hidden="true" /></button></div>
      <p className="dialog-copy">North is at the top. One square fits everything that's written in the margin. {chart.here
        ? chart.left ? `You're there, with time for ${chart.left} ${chart.left === 1 ? "hole" : "holes"} today. Pick a square.` : "Three holes are a day's work. Go on tomorrow."
        : "Work out which, then go there and dig."}</p>
      <div className="chart-page">
        <svg viewBox={`-24 -24 ${wide + 32} ${wide + 32}`} role="group" aria-label={`Map of ${chart.place}`}>
          <defs><radialGradient id="old-paper" cx=".5" cy=".45" r=".75"><stop offset="0" stopColor="#ecd7a8" /><stop offset=".7" stopColor="#dcbf86" /><stop offset="1" stopColor="#a67c46" /></radialGradient></defs>
          <path fill="url(#old-paper)" stroke="#7a5630" strokeWidth="2" d={`M-22-20Q${wide * 0.3}-25 ${wide * 0.55}-19T${wide + 6}-21Q${wide + 9} ${wide * 0.4} ${wide + 4} ${wide * 0.7}T${wide + 6} ${wide + 6}Q${wide * 0.6} ${wide + 2} ${wide * 0.3} ${wide + 7}T-21 ${wide + 5}Q-17 ${wide * 0.6}-23 ${wide * 0.35}T-22-20z`} />
          {Array.from({ length: chart.size }, (_, index) => <g key={index} fill={INK} fontSize="13" textAnchor="middle" opacity=".7">
            <text x={index * S + S / 2} y="-6">{"ABCDEFGHIJ"[index]}</text><text x="-11" y={index * S + S / 2 + 5}>{index + 1}</text></g>)}
          {Array.from({ length: chart.size * chart.size }, (_, index) => {
            const x = index % chart.size, y = Math.floor(index / chart.size), key = `${x},${y}`;
            const mark = taken.get(key), hole = holes.has(key), here = at?.[0] === x && at?.[1] === y;
            const free = !mark && !hole;
            const pick = () => { if (free) setAt([x, y]); };
            return <rect key={key} x={x * S} y={y * S} width={S} height={S} fill={here ? "rgba(168,57,40,.28)" : "transparent"} stroke={INK} strokeOpacity=".22"
              className="chart-square" role={free ? "button" : "img"} tabIndex={free ? 0 : undefined} aria-pressed={free ? here : undefined}
              aria-label={`${spot(x, y)}${mark ? `: ${mark}` : hole ? ": a hole you've dug" : ""}`} onClick={pick}
              onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); pick(); } }}><title>{`${spot(x, y)}${mark ? `: ${mark}` : ""}`}</title></rect>;
          })}
          {chart.marks.map((one) => <g key={one.kind} className="chart-mark" transform={`translate(${one.x * S + S / 2} ${one.y * S + S / 2})`} fill="none" stroke={INK} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round">{DRAWN[one.kind]}</g>)}
          {chart.dug.map(([x, y]) => <g key={`${x}${y}`} className="chart-mark" transform={`translate(${x * S + S / 2} ${y * S + S / 2})`}><ellipse cx="0" cy="4" rx="13" ry="7" fill="#5a3a20" opacity=".75" /><path d="M9-3q7 1 9 7h-9z" fill="#8a6238" /></g>)}
          {at && <path className="chart-mark" d={`M${at[0] * S + 14} ${at[1] * S + 14}l28 28m0-28l-28 28`} stroke="#a33828" strokeWidth="5" strokeLinecap="round" />}
        </svg>
        <div className="chart-margin">
          <h3>In the margin</h3>
          <ul>{chart.clues.map((clue) => <li key={clue}>{clue}</li>)}</ul>
          <h3>Drawn on it</h3>
          <p>{chart.marks.map((one) => `${one.name} (${spot(one.x, one.y)})`).join(", ")}.</p>
        </div>
      </div>
      <p role="status" className="puzzle-said">{note}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
      <div className="modal-actions">
        <button type="button" className="secondary" onClick={onClose}>Roll it up</button>
        <button type="button" className="primary inline-primary" disabled={disabled || busy || !chart.here || !chart.left || !at} onClick={() => void dig()}><Shovel size={16} aria-hidden="true" />{at ? `Dig at ${spot(...at)}` : "Dig"}</button>
      </div>
    </Dialog>
  );
}

/** Old maps in the pack: where they lead, and how to read them. */
export function TreasureMaps({ charts, disabled = false, onDig, onSay }: {
  charts: Chart[]; disabled?: boolean; onDig: (map: string, x: number, y: number) => Promise<string>; onSay: (words: string) => void;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const [found, setFound] = useState("");
  const chart = charts.find((one) => one.item === open);
  if (!charts.length && !found) return null;
  return (
    <section className="rail-panel treasure-maps">
      <PanelTitle id="charts" icon={<MapIcon size={16} aria-hidden="true" />}>Treasure maps</PanelTitle>
      <ul className="job-list">
        {charts.map((one) => <li key={one.item} className={one.here ? "taken" : ""}>
          <strong>{one.place.charAt(0).toUpperCase() + one.place.slice(1)}</strong>
          <small>{one.here ? "You're there." : "Somewhere on it, something is buried."}{one.dug.length > 0 ? ` ${one.dug.length} ${one.dug.length === 1 ? "hole" : "holes"} so far.` : ""}</small>
          <span className="job-actions">
            <button type="button" className="secondary" aria-label={`Read the map of ${one.place}`} onClick={() => { setFound(""); setOpen(one.item); }}><MapIcon size={14} aria-hidden="true" />Read it</button>
            {!one.here && <button type="button" className="secondary" disabled={disabled} aria-label={`Go to ${one.place}`} onClick={() => onSay(one.say)}><Compass size={14} aria-hidden="true" />Go there</button>}
          </span></li>)}
      </ul>
      <p role="status" className="market-note">{found}</p>
      {chart && <MapDialog chart={chart} disabled={disabled} onClose={() => setOpen(null)}
        onDig={async (x, y) => { const said = await onDig(chart.item, x, y); if (/chest/.test(said)) { setOpen(null); setFound(said); } return said; }} />}
    </section>
  );
}
