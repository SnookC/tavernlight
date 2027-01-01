import { Check, DoorClosed, DoorOpen, PenLine, Undo2 } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Elsewhere, WorldMove, WorldVisit } from "../../types";
import { WorldSky } from "./WorldSky";
import { Told } from "../../components/Told";

const WON: Record<string, string> = { charm: "a charm", magic: "something useful", blessing: "a blessing", shop: "some shopping" };
const up = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

function useMove(onAct: (move: WorldMove) => Promise<string>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const act = async (move: WorldMove) => {
    setBusy(true); setError("");
    try { await onAct(move); return true; } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); return false; } finally { setBusy(false); }
  };
  return { busy, error, act };
}

/** The door that wasn't there on Tuesday, and where the others have led. */
export function DoorPanel({ worlds, disabled = false, onAct, onGone }: { worlds: Elsewhere; disabled?: boolean; onAct: (move: WorldMove) => Promise<string>; onGone?: () => void }) {
  const { busy, error, act } = useMove(onAct);
  if (worlds.visit) return null;
  return (
    <section className="rail-panel world-panel">
      <PanelTitle id="worlds" icon={<DoorClosed size={16} aria-hidden="true" />}>Doors</PanelTitle>
      {worlds.doors.map((door) => (
        <article key={door.key} className="world-door">
          <WorldSky sky={door.sky} label={up(door.name)} small />
          <strong>{up(door.name)}</strong>
          <p>{door.door}</p>
          <small>{door.law}{door.been ? " You've been there." : ""}</small>
          <button type="button" className="primary" disabled={disabled || busy} onClick={() => void act({ do: "enter", what: door.key }).then((gone) => { if (gone) onGone?.(); })}><DoorOpen size={14} aria-hidden="true" />Go through</button>
        </article>))}
      {worlds.doors.length === 1 && <p className="panel-help">It will be there for {worlds.left} more {worlds.left === 1 ? "day" : "days"}. After that there's another one, somewhere else.</p>}
      {worlds.doors.length === 0 && <p className="panel-help">{worlds.why || "There's only a wall there now. In a few days there'll be another door, somewhere else."}</p>}
      {worlds.been.length > 0 && <div className="hunt-wall"><b>Where you've been: {worlds.been.length} of {worlds.all}</b><ul>{worlds.been.map((one) => <li key={one.key}><strong>{up(one.name)}</strong><small>{one.times === 1 ? "Once" : `${one.times} times`}{one.won.length ? `. Brought home: ${[...new Set(one.won)].map((won) => WON[won] ?? won).join(", ")}` : ". Nothing brought home yet"}.</small></li>)}</ul></div>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}

function Thread({ strands, marks }: { strands: number; marks: number }) {
  return (
    <p className="world-thread" aria-label={`${strands} of 3 strands of the thread home are left, and you have ${marks} ${marks === 1 ? "mark" : "marks"}`}>
      <span aria-hidden="true">{[0, 1, 2].map((index) => <i key={index} data-gone={index >= strands || undefined} />)}</span>
      <span aria-hidden="true">{marks === 0 ? "No marks yet" : Array.from({ length: marks }, (_, index) => <b key={index}>✦</b>)}</span>
    </p>
  );
}

/** In another world: who's there, what can be done about it, and what the law says. */
export function WorldCard({ visit, disabled = false, onAct }: { visit: WorldVisit; disabled?: boolean; onAct: (move: WorldMove) => Promise<string> }) {
  const { busy, error, act } = useMove(onAct);
  const [signing, setSigning] = useState(false);
  const stop = disabled || busy;
  const pick = (index: number, canSign: boolean) => void act(visit.stage === "heart" ? { do: "ask", way: index } : visit.stage === "shop" ? { do: "buy", way: index } : { do: "choose", way: index, ...(signing && canSign ? { sign: true } : {}) }).then(() => setSigning(false));
  return (
    <section className="world-card" data-sky={visit.sky} aria-label={up(visit.name)}>
      <WorldSky sky={visit.sky} label={up(visit.name)} />
      <header><strong>{visit.title}</strong><small>{up(visit.name)}{visit.stage === "scene" ? ` · ${visit.at + 1} of ${visit.of}` : ""}</small></header>
      <Thread strands={visit.strands} marks={visit.marks} />
      <p className="voyage-told"><Told>{visit.told}</Told></p>
      <p className="chase-round">{visit.law}{visit.heavy ? " It has got into you: the next roll has disadvantage." : ""}{visit.signed ? ` You've signed for ${visit.signed} so far.` : ""}</p>
      {visit.ways.length > 0 && <div className="chase-moves">{visit.ways.map((way, index) => (
        <button key={way.label} type="button" className="secondary" disabled={stop || !way.can} onClick={() => pick(index, way.sign)}><span><Told>{way.label}</Told></span><small>{signing && way.sign ? <><PenLine size={12} aria-hidden="true" /> Signed for</> : way.how}</small></button>))}</div>}
      {visit.sign && visit.stage === "scene" && <button type="button" className="link-button" aria-pressed={signing} disabled={stop} onClick={() => setSigning(!signing)}>{signing ? <><Check size={13} aria-hidden="true" /> The pen's in your hand. Put it down</> : <><PenLine size={13} aria-hidden="true" /> Sign for it instead of rolling</>}</button>}
      {visit.log.length > 0 && <ol className="chase-log" aria-live="polite">{visit.log.slice(-2).map((line, index) => <li key={`${visit.at}-${index}`}><Told>{line}</Told></li>)}</ol>}
      <button type="button" className={visit.stage === "lost" || visit.stage === "shop" ? "primary voyage-on" : "link-button journey-home"} disabled={stop} onClick={() => void act({ do: "leave" })}><Undo2 size={13} aria-hidden="true" /> {visit.stage === "lost" ? "Out" : visit.stage === "shop" ? "That's all, thank you" : "Follow the thread home"}</button>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
