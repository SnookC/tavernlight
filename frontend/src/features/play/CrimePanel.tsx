import { Eye, Hand, KeyRound, Moon, Scale } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Crime, CrimeMove, Heist } from "../../types";
import { Told } from "../../components/Told";

const gp = (value: number) => `${Math.round(value).toLocaleString("en-US")} gp`;

function useMoves(onAct: (move: CrimeMove) => Promise<string>) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const act = async (move: CrimeMove) => {
    setBusy(true); setError("");
    try { setNote(await onAct(move)); return true; } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); return false; } finally { setBusy(false); }
  };
  return { busy, note, error, act };
}

/** By day: whose house, what's known of it, and how hard the town is looking. */
export function CrimePanel({ crime, disabled = false, onAct, onWait, onInside }: {
  crime: Crime; disabled?: boolean; onAct: (move: CrimeMove) => Promise<string>; onWait?: () => Promise<string>; onInside?: () => void;
}) {
  const { busy, note, error, act } = useMoves(onAct);
  if (crime.job) return null;
  const off = disabled || busy;
  return (
    <section className="rail-panel crime-panel">
      <PanelTitle id="crime" icon={<KeyRound size={16} aria-hidden="true" />}>The other trade</PanelTitle>
      <p>{crime.word.charAt(0).toUpperCase() + crime.word.slice(1)}.</p>
      <span className="bond-bar crime-heat" role="img" aria-label={`Heat ${crime.heat} of 10`} title="How hard this town is looking. It goes down by one a week."><i style={{ width: `${crime.heat * 10}%` }} /></span>
      <ul className="job-list">
        {crime.marks.map((mark) => (
          <li key={mark.key}><strong>{mark.name}</strong>
            <p>{mark.owner.charAt(0).toUpperCase() + mark.owner.slice(1)}. {mark.look}</p>
            <p><small>Worth about {gp(mark.worth)}.{mark.known.length ? ` You know of ${mark.known.join("; ")}.` : ""}</small></p>
            <span className="job-actions">
              {mark.can_case && <button type="button" className="secondary" disabled={off} title="Investigation, Perception or Insight, DC 12, once a day. What you know of is 2 easier" onClick={() => void act({ do: "case", what: mark.key })}><Eye size={14} aria-hidden="true" />Look it over</button>}
              {crime.late && <button type="button" className="primary" disabled={off} onClick={() => void act({ do: "in", what: mark.key }).then((done) => { if (done) onInside?.(); })}><Moon size={14} aria-hidden="true" />Go in</button>}
            </span></li>
        ))}
        {crime.hot.length > 0 && <li><strong>In the sack</strong><p>{crime.hot.join(", ")}.</p><span className="job-actions"><button type="button" className="secondary" disabled={off} onClick={() => void act({ do: "fence" })}>Sell it, no questions, for {gp(crime.hot_worth)}</button></span></li>}
        {crime.asked && <li className="taken"><strong>A chalk mark on the door</strong><p>The Quiet Table has an empty chair. It pays better for what's in the sack, and knows of better houses.</p><span className="job-actions"><button type="button" className="secondary" disabled={off} onClick={() => void act({ do: "table" })}>Sit down, for {gp(crime.dues)}</button></span></li>}
      </ul>
      <div className="job-actions">
        {crime.pocket && <button type="button" className="secondary" disabled={off} title="Sleight of Hand, DC 13, once a day" onClick={() => void act({ do: "crowd" })}><Hand size={14} aria-hidden="true" />Work the crowd</button>}
        {!crime.late && onWait && <button type="button" className="secondary" disabled={off} onClick={() => void onWait()}><Moon size={14} aria-hidden="true" />Wait for the dark</button>}
      </div>
      <p role="status" className="market-note">{note}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}

/** In somebody else's house, with the watch in the street, or in front of a judge. */
export function HeistCard({ heist, disabled = false, onAct }: { heist: Heist; disabled?: boolean; onAct: (move: CrimeMove) => Promise<string> }) {
  const { busy, note, error, act } = useMoves(onAct);
  const off = disabled || busy;
  const move = (what: CrimeMove, label: string, how = "") => <button key={label} type="button" className="secondary" disabled={off} onClick={() => void act(what)}><span>{label}</span>{how && <small>{how}</small>}</button>;
  const court = heist.stage === "court";
  return (
    <section className="heist-card" data-stage={heist.stage} aria-label={court ? "Before the judge" : heist.house}>
      <header><strong>{court ? <Scale size={18} aria-hidden="true" /> : <KeyRound size={18} aria-hidden="true" />}{court ? "Before the judge" : heist.stage === "seen" ? "They've seen you!" : `${heist.house}: ${heist.zone.toLowerCase()}`}</strong>
        {!court && <span className="heist-alarm" role="img" aria-label={`Alarm ${heist.alarm} of ${heist.most}`}>{Array.from({ length: heist.most }, (_, index) => <i key={index} data-on={index < heist.alarm || undefined} />)}</span>}</header>
      {heist.stage === "in" && <ol className="heist-steps" aria-label={`Step ${heist.step} of ${heist.steps}`}>{Array.from({ length: heist.steps }, (_, index) => <li key={index} data-done={index + 1 < heist.step || undefined} data-here={index + 1 === heist.step || undefined} />)}</ol>}
      {heist.log.length > 0 && <ol className="chase-log" aria-live="polite">{heist.log.slice(-2).map((line, index) => <li key={`${heist.step}-${index}`}><Told>{line}</Told></li>)}</ol>}
      {heist.sack.length > 0 && <p className="chase-round">In the sack: {heist.sack.join(", ")}.</p>}
      {heist.stage === "in" && <><p className="voyage-told"><Told>{heist.told}</Told></p>
        <div className="chase-moves">{heist.ways.map((way, index) => move({ do: "try", way: index }, way.label, way.how))}{move({ do: "leave" }, "Slip out", heist.sack.length ? "with what you have" : "with nothing, and no harm done")}</div></>}
      {heist.stage === "seen" && <><p className="voyage-told">Lamps, shouting, and boots in the street. There's a moment left to decide something.</p>
        <div className="chase-moves">{move({ do: "run" }, "Run", "and keep what's in the sack, if you get away")}{move({ do: "fight" }, "Fight the watch", "the town won't forget it soon")}{move({ do: "yield" }, "Hold out both hands", "you lose the sack, and see a judge")}</div></>}
      {court && <><p className="voyage-told">“{gp(heist.fine ?? 0)},” says the judge, “or {heist.days} days.”</p>
        <div className="chase-moves">{heist.can_pay && move({ do: "pay" }, `Pay ${gp(heist.fine ?? 0)}`)}{move({ do: "serve" }, `Serve ${heist.days} days`)}{!heist.talked && move({ do: "talk" }, "Say something in your own defense", "Persuasion, DC 15: half of it")}{!heist.tried && move({ do: "slip" }, "Be gone in the morning", "Sleight of Hand, DC 16; or twice the fine and twice the days")}</div></>}
      <p role="status" className="market-note">{court ? note : ""}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
