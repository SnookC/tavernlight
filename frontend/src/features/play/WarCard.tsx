import { Flag, Mail, Shield, Swords } from "lucide-react";
import { useState } from "react";
import { Told } from "../../components/Told";
import type { Realm, RealmMove, War } from "../../types";
import { BattleField } from "./BattleField";

const count = (sum: number) => sum.toLocaleString("en-US");

function Line({ war }: { war: War }) {
  const where = ((war.line + war.rout) / (2 * war.rout)) * 100;
  const mark = (at: number) => `${((at + war.rout) / (2 * war.rout)) * 100}%`;
  return (
    <div className="war-gauge">
      <span>Theirs</span>
      <div role="meter" aria-label="How the line stands" aria-valuemin={-war.rout} aria-valuemax={war.rout} aria-valuenow={war.line} aria-valuetext={war.line > 0 ? `${war.line} ahead` : war.line < 0 ? `${-war.line} behind` : "even"}>
        <i className="lost" style={{ width: mark(-war.won) }} /><i className="won" style={{ left: mark(war.won) }} /><b style={{ left: `${where}%` }} />
      </div>
      <span>Yours</span>
    </div>
  );
}

function Numbers({ war }: { war: War }) {
  const ours = war.heart >= 8 ? "would follow you anywhere" : war.heart >= 5 ? "are all right" : war.heart >= 3 ? "would rather be at home" : "are looking at the trees";
  const theirs = war.theirs === null ? "" : war.theirs >= 7 ? "in high spirits" : war.theirs >= 4 ? "doing what they're told" : "about to remember something at home";
  return (
    <p className="war-numbers">
      <span><Shield size={14} aria-hidden="true" /><b>{count(war.men)}</b> of yours, who {ours}{war.craft > 0 && ", and know left from right"}</span>
      <span style={{ "--foe": war.color } as React.CSSProperties}><Flag size={14} aria-hidden="true" /><b>{war.foes}</b> of theirs{theirs && `, ${theirs}`}</span>
    </p>
  );
}

/** A war, from the letter to going home. One card at a time, and whoever's reading decides. */
export function WarCard({ realm, disabled = false, onAct }: { realm: Realm; disabled?: boolean; onAct: (move: RealmMove) => Promise<string> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [early, setEarly] = useState(false);
  const war = realm.war;
  if (!war) return null;
  const stop = disabled || busy || war.fight;
  const act = async (what: string, way = 0) => {
    setBusy(true); setError(""); setEarly(false);
    try { await onAct({ do: "war", what, way }); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); } finally { setBusy(false); }
  };
  const ways = (what: string) => <div className="chase-moves">{war.ways.map((way, index) => (
    <button key={way.label} type="button" className="secondary" disabled={stop || !way.can} title={way.can ? undefined : way.why || "Not any more"} onClick={() => void act(what, index)}><span><Told>{way.label}</Told></span>{(way.how || !way.can) && <small>{way.can ? way.how : way.why || way.how}</small>}</button>))}</div>;
  const last = war.log.at(-1);
  const begun = war.stage === "field" && war.round > 0;
  return (
    <section className="war-card" data-stage={war.stage} aria-label={war.title}>
      <header>
        <small>{realm.name} · {war.stage === "letter" ? "a letter" : war.stage === "ready" ? `${war.weeks} ${war.weeks === 1 ? "week" : "weeks"} left` : begun ? `moment ${war.round} of ${war.rounds}` : war.stage === "over" ? "it's over" : "they're here"}</small>
        <strong>{war.stage === "letter" && <Mail size={17} aria-hidden="true" />}{war.title}</strong>
      </header>
      {war.stage !== "letter" && war.result !== "duel" && <BattleField war={war} season={realm.season} country={realm.country} title={`On ${war.short}'s flag: ${war.arms}.`} />}
      {war.stage === "letter" ? <blockquote className="war-letter" style={{ "--foe": war.color } as React.CSSProperties}><p>{war.told}</p><cite>{war.foe}</cite><i className="war-seal" aria-hidden="true" /></blockquote>
        : (begun || war.stage === "over") && <Line war={war} />}
      {(war.stage === "ready" || war.stage === "field") && <Numbers war={war} />}
      {begun && last && war.round > 1 && <p className="war-last"><Told>{last}</Told></p>}
      {war.stage !== "letter" && war.told && <p className="voyage-told"><Told>{war.told}</Told></p>}
      {war.fight && <p className="panel-help">It has come to blows. What comes of it goes by who wins.</p>}
      {war.stage === "letter" && ways("reply")}
      {begun && ways("act")}
      {war.stage === "ready" && <>
        <p className="panel-help">{war.mine ? `You've written to ${war.foe}, about ${war.why}.` : `It's about ${war.why}.`} There's time for one thing a week, and each of them takes the week.</p>
        <ul className="war-measures">{war.measures.map((one) => (
          <li key={one.key} data-done={one.done || undefined}>
            <div><strong>{one.name}{one.times > 0 && <small> · done{one.times > 1 ? " twice" : ""}</small>}</strong><small>{one.does}.{one.how && ` ${one.how}.`}</small></div>
            {!one.done && <button type="button" className="secondary" disabled={stop || !one.can} title={one.can ? undefined : one.why} aria-label={`${one.name}: takes a week`} onClick={() => void act(`prepare:${one.key}`)}>{one.can ? "A week" : one.why || "Too late"}</button>}
          </li>))}</ul>
        {early ? <p className="war-early">Without the rest of the weeks? <button type="button" className="secondary" disabled={stop} onClick={() => void act("field")}>Yes, now</button> <button type="button" className="link-button" onClick={() => setEarly(false)}>No</button></p>
          : <button type="button" className="link-button" disabled={stop} onClick={() => setEarly(true)}>March out today</button>}
      </>}
      {war.stage === "field" && !begun && <button type="button" className="primary" disabled={stop} onClick={() => void act("field")}><Swords size={16} aria-hidden="true" />Take the field</button>}
      {war.stage === "over" && <button type="button" className="primary" disabled={stop} onClick={() => void act("home")}>Go home, and count</button>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
