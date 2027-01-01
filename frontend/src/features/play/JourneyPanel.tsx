import { Footprints, Mountain, Undo2 } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Journey, JourneyMove } from "../../types";
import { LandMap, RoadStrip } from "./LandMap";
import { Told } from "../../components/Told";

const up = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

function useMove(onAct: (move: JourneyMove) => Promise<string>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const act = async (move: JourneyMove) => {
    setBusy(true); setError("");
    try { await onAct(move); return true; } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); return false; } finally { setBusy(false); }
  };
  return { busy, error, act };
}

/** Twelve places that are worth the walk, and what it takes to get there. */
export function JourneyPanel({ journey, disabled = false, onAct, onGone }: {
  journey: Journey; disabled?: boolean; onAct: (move: JourneyMove) => Promise<string>; onGone?: () => void;
}) {
  const [picked, setPicked] = useState("");
  const { busy, error, act } = useMove(onAct);
  if (journey.trip || journey.at || (!journey.places.length && !journey.why)) return null;
  const place = journey.places.find((one) => one.key === picked);
  const short = place ? Number(place.about.match(/\d+/)?.[0] ?? 1) * journey.mouths * 2 - journey.rations : 0;
  return (
    <section className="rail-panel journey-panel">
      <PanelTitle id="journeys" icon={<Mountain size={16} aria-hidden="true" />}>Far places</PanelTitle>
      {journey.places.length === 0 ? <p>{journey.why}</p> : <>
        <p>Twelve places, days from anywhere. Each asks something of whoever comes, and gives something that can't be bought.</p>
        <LandMap places={journey.places} picked={picked} onPick={setPicked} />
        {place ? <article className="far-card">
          <strong>{up(place.name)}</strong>
          <small>{up(place.land)} · {place.miles} miles, {place.about} each way{place.won ? " · it has given you what it gives" : place.been ? " · you've been there" : ""}</small>
          <p>“{place.talk}”</p>
          {short > 0 && <small className="far-short">You have food for {journey.rations} {journey.rations === 1 ? "meal" : "meals"}: there and back you'd need about {short} more, or somebody who can forage.</small>}
          <div className="job-actions"><button type="button" className="primary" disabled={disabled || busy} onClick={() => void act({ do: "set_out", what: place.key }).then((gone) => { if (gone) onGone?.(); })}><Footprints size={14} aria-hidden="true" />Set out</button></div>
        </article> : <small className="panel-help">Pick a place on the map to hear what's said about it.</small>}
      </>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}

/** On the road: the day, the pace, and whatever is standing in it. */
export function RoadCard({ journey, disabled = false, onAct }: { journey: Journey; disabled?: boolean; onAct: (move: JourneyMove) => Promise<string> }) {
  const { busy, error, act } = useMove(onAct);
  const { trip, at } = journey;
  if (at) return (
    <section className="journey-card" aria-label={up(at.name)}>
      <header><strong><Mountain size={18} aria-hidden="true" />{up(at.name)}</strong></header>
      <p className="voyage-told"><Told>{at.look}</Told></p>
      {at.open ? <div className="chase-moves">{at.rites.map((rite, index) => <button key={rite.label} type="button" className="secondary" disabled={disabled || busy || !rite.can} onClick={() => void act({ do: "ask", way: index })}><span>{rite.label}</span><small>{rite.how}</small></button>)}</div>
        : <p className="chase-round">{at.won ? "It has given you what it gives." : "Not again so soon. It will still be here in a month."}</p>}
      <button type="button" className={at.open ? "link-button journey-home" : "primary voyage-on"} disabled={disabled || busy} onClick={() => void act({ do: "back" })}>{at.open ? "Go home without asking" : "Turn for home"}</button>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
  if (!trip) return null;
  return (
    <section className="journey-card" aria-label={trip.back ? "On the way home" : `On the road to ${trip.name}`}>
      <header><strong><Footprints size={18} aria-hidden="true" />{trip.event ? trip.event.title : trip.back ? "The way home" : `To ${trip.name}`}</strong>
        <span className="chase-gap">{trip.left}<small>miles to go</small></span></header>
      <RoadStrip land={trip.land} share={1 - trip.left / Math.max(1, trip.miles)} back={trip.back} />
      <p className="chase-round">{trip.days ? `Day ${trip.days}` : "Not a step yet"} · {trip.land} · food for {Math.floor(journey.rations / Math.max(1, journey.mouths))} {Math.floor(journey.rations / Math.max(1, journey.mouths)) === 1 ? "day" : "days"}{trip.guide ? " · with a guide" : trip.back ? "" : ` · finding the way: Survival, DC ${trip.way}`}</p>
      {trip.log.length > 0 && <ol className="chase-log" aria-live="polite">{trip.log.slice(-3).map((line, index) => <li key={`${trip.days}-${index}`}><Told>{line}</Told></li>)}</ol>}
      {trip.event ? <>
        <p className="voyage-told"><Told>{trip.event.told}</Told></p>
        <div className="chase-moves">{trip.event.choices.map((choice, index) => <button key={choice.label} type="button" className="secondary" disabled={disabled || busy} onClick={() => void act({ do: "choose", way: index })}><span><Told>{choice.label}</Told></span>{choice.how && <small>{choice.how}</small>}</button>)}</div>
      </> : <>
        <div className="chase-moves pace-moves">{trip.paces.map((pace) => <button key={pace.key} type="button" className={pace.key === "normal" && pace.can || pace.key === "slow" && !trip.paces[1]!.can ? "primary" : "secondary"} disabled={disabled || busy || !pace.can} title={pace.can ? undefined : `Nobody goes this fast ${trip.land}`} onClick={() => void act({ do: "on", what: pace.key })}><span>{pace.name}, {pace.miles} miles</span><small>{pace.can ? pace.note : `Not ${trip.land}`}</small></button>)}</div>
        {!trip.back && <button type="button" className="link-button journey-home" disabled={disabled || busy} onClick={() => void act({ do: "back" })}><Undo2 size={13} aria-hidden="true" /> Turn back</button>}
      </>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
