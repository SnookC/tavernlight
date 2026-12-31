import { Compass, HeartHandshake } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Bond } from "../../types";

/** You're there, together, and there are three ways to go about it. One try. */
export function BondMoment({ bond, disabled = false, onGo }: { bond: Bond; disabled?: boolean; onGo: (who: number, way: number) => Promise<string> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const go = async (way: number) => {
    setBusy(true); setError("");
    try { await onGo(bond.id, way); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <div className="bond-moment" role="group" aria-label={bond.title}>
      <strong><HeartHandshake size={16} aria-hidden="true" />{bond.title}</strong>
      <p>{bond.there}</p>
      {bond.ways.map((way, index) => <button key={way.label} type="button" className="secondary" disabled={disabled || busy} onClick={() => void go(index)}><span>{way.label}</span><small>{way.how}</small></button>)}
      {error && <p role="alert" className="error-text">{error}</p>}
    </div>
  );
}

/** The people who come along: how loyal they are, what they've told by the fire, and what they've asked for. */
export function BondsPanel({ bonds, disabled = false, onGo, onSay }: {
  bonds: Bond[]; disabled?: boolean; onGo: (who: number, way: number) => Promise<string>; onSay: (words: string) => void;
}) {
  if (!bonds.length) return null;
  return (
    <section className="rail-panel bonds-panel">
      <PanelTitle id="bonds" icon={<HeartHandshake size={16} aria-hidden="true" />}>The people with you</PanelTitle>
      {bonds.map((bond) => (
        <article key={bond.id} className="bond" data-ended={bond.ended || undefined}>
          <header>
            <div><strong>{bond.name}</strong><small>{bond.name.split(" ")[0]} {bond.mood}.</small></div>
            <span className="bond-loyalty" title="Loyalty: at most the highest Charisma in the party. At nothing, they go.">{bond.loyalty}<small>of {bond.most}</small></span>
          </header>
          <span className="bond-bar" role="img" aria-label={`Loyalty ${bond.loyalty} of ${bond.most}`}><i style={{ width: `${Math.round(100 * bond.loyalty / Math.max(1, bond.most))}%` }} /></span>
          {bond.place && !bond.here && <div className="job-actions">
            <button type="button" className="secondary" disabled={disabled} onClick={() => onSay(bond.say)}><Compass size={14} aria-hidden="true" />Go with {bond.name.split(" ")[0]} to {bond.place}</button>
          </div>}
          {bond.here && <BondMoment bond={bond} disabled={disabled} onGo={onGo} />}
          {bond.story.length > 0 && <details open={!bond.ended}>
            <summary>{bond.title || "Something they don't talk about"}</summary>
            <ol className="bond-story">
              {[...bond.story].reverse().map((part, index) => <li key={index} data-said={part.said || undefined}><small>Day {part.day}</small>{part.said ? `“${part.text}”` : part.text}</li>)}
            </ol>
          </details>}
        </article>
      ))}
    </section>
  );
}
