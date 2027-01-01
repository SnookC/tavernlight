import { Check, Crosshair, HelpCircle, PawPrint, Undo2, X } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Hunt, HuntChoice, HuntMove, HuntNotice, Hunting } from "../../types";
import { Told } from "../../components/Told";

const MATCH: Record<Hunt["match"], string> = { easy: "You've seen worse", fair: "A match for you", hard: "Worse than you are", beyond: "People don't come back from this one" };
const HOW: Record<string, string> = { smith: "made into something", sell: "sold to a collector", leave: "left where it lay" };
const up = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
const gold = (sum: number) => `${sum.toLocaleString("en-US")} gp`;

function useMove(onAct: (move: HuntMove) => Promise<string>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const act = async (move: HuntMove) => {
    setBusy(true); setError("");
    try { await onAct(move); return true; } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); return false; } finally { setBusy(false); }
  };
  return { busy, error, act };
}

/** What's known of it, and what it has over its kind. */
function Known({ hunt }: { hunt: Hunt }) {
  return (
    <ul className="hunt-known">
      <li data-known={hunt.rid ? "rid" : "edge"}>{hunt.rid ? <Check size={14} aria-hidden="true" /> : <X size={14} aria-hidden="true" />}<span>{hunt.rid ? <s>{hunt.edge}</s> : hunt.edge}{hunt.rid && " Not any more, now that you know what it minds."}</span></li>
      {hunt.known.map((one) => <li key={one.key} data-known={one.text ? "yes" : "no"}>{one.text ? <Check size={14} aria-hidden="true" /> : <HelpCircle size={14} aria-hidden="true" />}<span><b>{one.title}</b>{one.text ? `: ${one.text}.` : ": nobody's said yet"}</span></li>)}
    </ul>
  );
}

function Choices({ choices, disabled, onPick }: { choices: HuntChoice[]; disabled: boolean; onPick: (choice: HuntChoice) => void }) {
  return <div className="chase-moves">{choices.map((one) => (
    <button key={`${one.do}-${one.what}`} type="button" className="secondary" disabled={disabled || !one.can} onClick={() => onPick(one)}>
      <span>{one.label}</span>{one.how && <small>{one.how}</small>}{one.note && <small className="hunt-note">{one.note}</small>}
    </button>))}</div>;
}

function Notice({ notice, disabled, onTake }: { notice: HuntNotice; disabled: boolean; onTake: () => void }) {
  return (
    <article className="hunt-notice" data-match={notice.match}>
      <header><strong>{notice.name}</strong><span>{gold(notice.pay)}</span></header>
      <p>{notice.told}</p>
      <small>{up(notice.what)}, {notice.land}. {MATCH[notice.match]}.</small>
      <button type="button" className={notice.match === "fair" || notice.match === "easy" ? "primary" : "secondary"} disabled={disabled} onClick={onTake}>Take it down</button>
    </article>
  );
}

/** The board in the inn, and what's hanging on the wall at home. */
export function HuntPanel({ hunting, disabled = false, onAct, onGone }: {
  hunting: Hunting; disabled?: boolean; onAct: (move: HuntMove) => Promise<string>; onGone?: () => void;
}) {
  const { busy, error, act } = useMove(onAct);
  const { hunt, board, wall, why } = hunting;
  const [open, setOpen] = useState(false);
  const away = Boolean(hunt && hunt.stage !== "town");
  const days = Math.floor((hunting.rations ?? 99) / Math.max(1, hunting.mouths ?? 1));
  return (
    <section className="rail-panel hunt-panel">
      <PanelTitle id="hunts" icon={<PawPrint size={16} aria-hidden="true" />}>{hunt ? hunt.name : "Beasts with a name"}</PanelTitle>
      {hunt ? <>
        <p className="hunt-what">{up(hunt.what)}, {hunt.land}. {gold(hunt.pay)} for whoever brings it down. {MATCH[hunt.match]}.</p>
        <blockquote>{hunt.told}</blockquote>
        <Known hunt={hunt} />
        {hunt.stage === "town" && <>
          {hunt.choices.length > 0 && <p className="panel-help">Ask first, if you like: each thing can be tried once a day, and whatever you find out is good for something later.</p>}
          <Choices choices={hunt.choices} disabled={disabled || busy} onPick={(one) => void act({ do: one.do, what: one.what })} />
          {days < hunt.need + 2 && <small className="far-short">You have food for {days} {days === 1 ? "night" : "nights"} out there. Buy rations before you go, or go hungry.</small>}
          {hunt.log.length > 0 && <ol className="chase-log" aria-live="polite">{hunt.log.slice(-2).map((line) => <li key={line}><Told>{line}</Told></li>)}</ol>}
          <div className="job-actions">
            <button type="button" className="primary" disabled={disabled || busy || Boolean(why)} title={why || undefined} onClick={() => void act({ do: "set_out" }).then((gone) => { if (gone) onGone?.(); })}><PawPrint size={14} aria-hidden="true" />Go after it</button>
            <button type="button" className="link-button" disabled={disabled || busy} onClick={() => void act({ do: "give_up" })}>Pin it back on the board</button>
          </div>
        </>}
        {away && <p className="panel-help">You're out after it now. What to do next is on the main screen.</p>}
      </> : why ? <p>{why}</p> : <>
        <p>Notices, on the board by the door. Everything on it has been tried by somebody already.</p>
        <div className="hunt-board">{(open ? board : board.slice(0, 3)).map((one) => <Notice key={one.key} notice={one} disabled={disabled || busy} onTake={() => void act({ do: "take", what: one.key })} />)}</div>
        {board.length > 3 && !open && <button type="button" className="link-button" onClick={() => setOpen(true)}>And {board.length - 3} more, underneath</button>}
      </>}
      {wall.length > 0 && <div className="hunt-wall"><b>On your wall</b><ul>{wall.map((one) => <li key={one.name}><strong>{one.name}</strong><small>{up(one.trophy)}. Day {one.day}, after {one.days} {one.days === 1 ? "day" : "days"} out; {HOW[one.how] ?? one.how}.</small></li>)}</ul></div>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}

const TREES = [28, 92, 150, 214, 282, 338, 410, 468, 540, 602, 668, 742, 806, 868, 930, 982];

/** The country by night, the prints that lead through it, and how many eyes are open. */
export function TrailScene({ hunt }: { hunt: Hunt }) {
  const wood = ["forest", "swamp", "hills"].includes(hunt.ground);
  const at = 60 + 640 * (hunt.near / Math.max(1, hunt.need));
  const steps = Array.from({ length: 16 }, (_, index) => 90 + index * 42);
  const label = hunt.stage === "trail" ? `${hunt.near} of ${hunt.need} on its trail, and it ${hunt.wary === 0 ? "knows nothing" : hunt.wary < 3 ? "has noticed something" : "knows that it's hunted"}` : `Right behind ${hunt.name}`;
  return (
    <svg className="hunt-scene" viewBox="0 0 1000 200" preserveAspectRatio="xMidYMax slice" role="img" aria-label={label}>
      <defs><linearGradient id="hunt-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#161a2e" /><stop offset="1" stopColor="#33354f" /></linearGradient></defs>
      <rect width="1000" height="200" rx="12" fill="url(#hunt-sky)" />
      <circle cx="150" cy="84" r="18" fill="#f1e6c8" /><circle cx="158" cy="79" r="16" fill="#23263d" />
      <path d="M0 126Q140 84 290 116T590 100T860 108T1000 92V200H0z" fill="#252a42" />
      {wood ? TREES.map((x, index) => <path key={x} transform={`translate(${x} ${146 - index % 3 * 8}) scale(${.8 + index % 4 * .14})`} d="M0-72L16-38H8L24-8H5V14H-5V-8H-24L-8-38H-16z" fill={index % 2 ? "#141829" : "#191e33"} />)
        : TREES.filter((_, index) => index % 2 === 0).map((x, index) => <path key={x} transform={`translate(${x} 148) scale(${1 + index % 3 * .3})`} d="M-44 12Q-20-26 4-8T44 12z" fill={index % 2 ? "#141829" : "#191e33"} />)}
      <path d="M0 150Q250 138 500 152T1000 146V200H0z" fill="#0f1220" />
      {steps.map((x, index) => <g key={x} transform={`translate(${x} ${index % 2 ? 180 : 168}) rotate(90)`} fill={x < at ? "#f9c97c" : "#4a4f70"}><ellipse rx="5" ry="6.5" cy="3" /><circle cx="-6" cy="-5" r="2.4" /><circle cx="-2" cy="-8" r="2.4" /><circle cx="3" cy="-8" r="2.4" /><circle cx="7" cy="-4" r="2.4" /></g>)}
      <g transform={`translate(${at} 152)`} stroke="#f6ead0" strokeWidth="4" strokeLinecap="round" fill="none"><circle cy="-34" r="6" fill="#f6ead0" /><path d="M0-27V-9M0-9L-7 7M0-9L8 7M0-22L12-18M13-34Q24-18 13-2M13-34V-2" /></g>
      <g className="hunt-eyes">{[0, 1, 2, 3, 4].map((index) => <g key={index} transform={`translate(${[842, 902, 790, 950, 868][index]} ${[116, 92, 134, 128, 148][index]}) scale(${[1.5, 1, .9, 1.1, .8][index]})`} opacity={index === 0 ? (hunt.wary ? 1 : .25) : index < hunt.wary ? .95 : 0}>
        <path d="M-15 0Q-9-8-3 0Q-9 5-15 0zM3 0Q9-8 15 0Q9 5 3 0z" fill={hunt.wary >= 3 ? "#f38ba8" : "#f9e2af"} /><path d="M-9-4V3M9-4V3" stroke="#11111b" strokeWidth="2.4" strokeLinecap="round" />
      </g>)}</g>
    </svg>
  );
}

const TITLES: Record<Hunt["stage"], string> = { town: "", trail: "On the trail of", ground: "You've found", wounded: "It's hurt:", lair: "At the door of", won: "It's done:" };

/** Out after it: the trail, the ground, the blood on the leaves, and what comes after. */
export function HuntCard({ hunt, disabled = false, onAct }: { hunt: Hunt; disabled?: boolean; onAct: (move: HuntMove) => Promise<string> }) {
  const { busy, error, act } = useMove(onAct);
  const stop = disabled || busy;
  const mood = hunt.wary === 0 ? "It knows nothing of you" : hunt.wary < 3 ? "It has noticed something" : "It knows that it's hunted, and it may come to you";
  return (
    <section className="hunt-card" data-stage={hunt.stage} aria-label={`${TITLES[hunt.stage]} ${hunt.name}`}>
      <header><strong><PawPrint size={18} aria-hidden="true" />{TITLES[hunt.stage]} {hunt.name}</strong>
        {hunt.stage === "trail" && <span className="chase-gap">{hunt.near}/{hunt.need}<small>nearer</small></span>}
        {(hunt.stage === "wounded" || hunt.stage === "lair") && <span className="chase-gap">{hunt.left}%<small>of its strength</small></span>}</header>
      {hunt.stage !== "won" && <TrailScene hunt={hunt} />}
      <p className="chase-round">{hunt.days ? `Day ${hunt.days}` : "The first day"}, {hunt.land}{hunt.stage === "trail" || hunt.stage === "ground" ? ` · ${mood}` : ""}</p>
      {hunt.log.length > 0 && <ol className="chase-log" aria-live="polite">{hunt.log.slice(-3).map((line, index) => <li key={`${hunt.days}-${index}`}><Told>{line}</Told></li>)}</ol>}
      <details className="hunt-about"><summary>What you know of it</summary><Known hunt={hunt} /></details>
      {hunt.stage === "ground" && hunt.ready.length > 0 && <ul className="hunt-ready">{hunt.ready.map((one) => <li key={one.key} data-made={one.made || undefined}>{one.made ? <Check size={13} aria-hidden="true" /> : <X size={13} aria-hidden="true" />}{one.made ? one.text : "That didn't work"}</li>)}</ul>}
      {hunt.stage === "won" && <p className="voyage-told">There's only this left to settle: what becomes of it.</p>}
      <Choices choices={hunt.choices} disabled={stop} onPick={(one) => void act({ do: one.do, what: one.what })} />
      {(hunt.stage === "ground" || hunt.stage === "lair") && <button type="button" className="primary voyage-on" disabled={stop} onClick={() => void act({ do: "fight" })}><Crosshair size={15} aria-hidden="true" />{hunt.stage === "lair" ? "Go in" : "Now"}</button>}
      {hunt.stage !== "won" && <button type="button" className="link-button journey-home" disabled={stop} onClick={() => void act({ do: "give_up" })}><Undo2 size={13} aria-hidden="true" /> Give it up, and go home</button>}
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
