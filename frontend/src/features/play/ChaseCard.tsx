import { Footprints } from "lucide-react";
import { useState } from "react";
import { tokenArt } from "../../lib/tokenArt";
import type { Chase } from "../../types";
import { Told } from "../../components/Told";

function Runner({ icon, tint, at, name }: { icon: string; tint: string; at: number; name: string }) {
  const url = `url(/icons/tokens/${icon}.svg)`;
  return (
    <span className="chase-runner" style={{ left: `${at}%`, borderColor: tint }} title={name}>
      <i style={{ background: tint, maskImage: url, WebkitMaskImage: url }} />
    </span>
  );
}

/** Somebody runs, and somebody runs after them. The track shows how far apart they are, in feet. */
export function ChaseCard({ chase, disabled = false, onMove }: {
  chase: Chase; disabled?: boolean; onMove: (move: string, who: number) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const go = async (move: string, who: number) => {
    setBusy(true); setError("");
    try { await onMove(move, who); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const hunter = chase.mode === "hunter";
  const [icon, tint] = tokenArt(chase.key, undefined);
  const [own, colour] = tokenArt(undefined, chase.klass);
  // The one behind stands at 6%, the one in front as far off as they are.
  const lead = 6 + 82 * Math.min(1, chase.gap / chase.far);
  const Who = chase.who.charAt(0).toUpperCase() + chase.who.slice(1);
  const title = chase.stage === "offer" ? `${Who} is getting away` : hunter ? `After ${chase.who}!` : `${Who} is after you!`;
  const offer = chase.stage === "offer";
  return (
    <section className="chase-card" aria-label={title} data-mode={chase.mode}>
      <header>
        <strong><Footprints size={18} aria-hidden="true" />{title}</strong>
        <span className="chase-gap">{chase.gap}<small>feet {hunter ? "to go" : "ahead"}</small></span>
      </header>
      <div className="chase-track" role="img" aria-label={hunter ? `${Who} is ${chase.gap} feet ahead of you; at ${chase.far} they're gone` : `You're ${chase.gap} feet ahead of ${chase.who}; at ${chase.far} you're safe`}>
        <Runner icon={hunter ? own : icon} tint={hunter ? colour : tint} at={6} name={hunter ? chase.hero : chase.who} />
        <Runner icon={hunter ? icon : own} tint={hunter ? tint : colour} at={lead} name={hunter ? chase.who : chase.hero} />
        <small className="chase-end">{hunter ? "out of sight" : "safe"}</small>
      </div>
      {!offer && <p className="chase-round">Round {chase.round} of {chase.rounds}{chase.hp < chase.max_hp && chase.hp > 0 ? ` · ${Who} is hurt` : ""}</p>}
      {chase.log.length > 0 && <ol className="chase-log" aria-live="polite">{chase.log.slice(-4).map((line, index) => <li key={`${chase.round}-${index}`}><Told>{line}</Told></li>)}</ol>}
      {chase.hurdle && <p className="chase-hurdle">{chase.hurdle}.</p>}
      <div className="chase-moves">
        {chase.choices.map((choice) => (
          <button key={`${choice.do}-${choice.who}`} type="button" className={choice.do === "stop" || choice.do === "stand" ? "secondary quiet" : "secondary"}
            disabled={disabled || busy} onClick={() => void go(choice.do, choice.who)}>
            <span><Told>{choice.label}</Told></span>{choice.how && <small>{choice.how}</small>}
          </button>
        ))}
      </div>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
