import { Compass, Sailboat } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Ship, ShipMove, ShipYard } from "../../types";
import { SeaChart } from "./SeaChart";
import { ShipDialog, YardDialog } from "./ShipDialog";
import { Told } from "../../components/Told";

const up = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** The hero's ship, wherever she lies; or, in a harbour, the ones that are for sale. */
export function ShipPanel({ ship, disabled = false, onAct, onSay }: {
  ship: Ship | ShipYard; disabled?: boolean; onAct: (move: ShipMove) => Promise<string>; onSay: (words: string) => void;
}) {
  const [open, setOpen] = useState(false);
  if (!ship.owned) return (
    <section className="rail-panel ship-panel">
      <PanelTitle id="ship" icon={<Sailboat size={16} aria-hidden="true" />}>A ship of your own</PanelTitle>
      <p>{ship.for_sale.length ? "There are ships for sale along the quay, from a keelboat for 3,000 gp upwards." : "You could afford one. Ships are sold in harbours, and from there you'd sail with your own cargo from port to port."}</p>
      <div className="job-actions">{ship.for_sale.length
        ? <button type="button" className="secondary" disabled={disabled} onClick={() => setOpen(true)}><Sailboat size={14} aria-hidden="true" />Look at the ships</button>
        : <button type="button" className="secondary" disabled={disabled} onClick={() => onSay(ship.say)}><Compass size={14} aria-hidden="true" />Go to the harbour</button>}</div>
      {open && ship.for_sale.length > 0 && <YardDialog yard={ship} onAct={onAct} onClose={() => setOpen(false)} />}
    </section>
  );
  return (
    <section className="rail-panel ship-panel">
      <PanelTitle id="ship" icon={<Sailboat size={16} aria-hidden="true" />}>{up(ship.name)}</PanelTitle>
      <p>{up(ship.hull)}. {ship.voyage ? `At sea, ${ship.voyage.left} miles from ${ship.voyage.to_name}.` : `She lies at ${ship.place}.`} The crew {ship.mood}.</p>
      <span className="bond-bar" role="img" aria-label={`Hull ${ship.hp} of ${ship.max_hp}`} title={`Hull ${ship.hp} of ${ship.max_hp}`}><i style={{ width: `${Math.round(100 * ship.hp / Math.max(1, ship.max_hp))}%` }} /></span>
      <small className="panel-help">Hull {ship.hp} of {ship.max_hp} · {ship.load.toLocaleString("en-US")} of {ship.tons.toLocaleString("en-US")} tons in the hold</small>
      {!ship.voyage && <div className="job-actions">{ship.here
        ? <button type="button" className="primary" disabled={disabled} onClick={() => setOpen(true)}><Sailboat size={14} aria-hidden="true" />Go aboard</button>
        : <button type="button" className="secondary" disabled={disabled} onClick={() => onSay(ship.say)}><Compass size={14} aria-hidden="true" />Go to her</button>}</div>}
      {open && ship.here && <ShipDialog ship={ship} onAct={onAct} onClose={() => setOpen(false)} />}
    </section>
  );
}

/** At sea: how far, what has happened, and what the captain says to it. */
export function VoyageCard({ ship, disabled = false, onAct }: { ship: Ship; disabled?: boolean; onAct: (move: ShipMove) => Promise<string> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const voyage = ship.voyage;
  if (!voyage) return null;
  const act = async (move: ShipMove) => {
    setBusy(true); setError("");
    try { await onAct(move); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <section className="voyage-card" aria-label={`${up(ship.name)}, at sea`}>
      <header><strong><Sailboat size={18} aria-hidden="true" />{voyage.event ? voyage.event.title : `${voyage.from_name} to ${voyage.to_name}`}</strong>
        <span className="chase-gap">{voyage.left}<small>miles to go</small></span></header>
      <SeaChart ship={ship} />
      <p className="chase-round">Day {voyage.days} · hull {ship.hp} of {ship.max_hp} · the crew {ship.mood}</p>
      {voyage.log.length > 0 && <ol className="chase-log" aria-live="polite">{voyage.log.slice(-3).map((line, index) => <li key={`${voyage.days}-${index}`}><Told>{line}</Told></li>)}</ol>}
      {voyage.event ? <>
        <p className="voyage-told"><Told>{voyage.event.told}</Told></p>
        <div className="chase-moves">{voyage.event.choices.map((choice, index) => <button key={choice.label} type="button" className="secondary" disabled={disabled || busy} onClick={() => void act({ do: "choose", way: index })}><span><Told>{choice.label}</Told></span>{choice.how && <small>{choice.how}</small>}</button>)}</div>
      </> : <button type="button" className="primary voyage-on" disabled={disabled || busy} onClick={() => void act({ do: "on" })}>{busy ? "Under way..." : voyage.days ? "Sail on" : "Cast off"}</button>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
