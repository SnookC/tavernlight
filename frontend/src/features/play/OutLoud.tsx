import { Ear, LoaderCircle, Mic, MicOff, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { HearingControls } from "../../hooks/useHearing";
import { understand } from "../../lib/hearing";

const BEFORE = 1100; // ms between the last word of the Game Master and the microphone
const ROLL = 1500;
const PATIENCE = 3; // times that nobody says anything

/** One move into the microphone, for whoever would rather not type it. It lands in the box, to look over first. */
export function MicButton({ hearing, disabled, onHeard }: { hearing: HearingControls; disabled: boolean; onHeard: (words: string) => void }) {
  const on = hearing.listening !== "off";
  const label = hearing.listening === "writing" ? "Writing it down" : on ? "I've finished" : "Say your move";
  return <button type="button" className={`mic-button ${hearing.listening}`} disabled={disabled || hearing.listening === "writing"} aria-label={label} title={label}
    ref={(node) => { if (node && !disabled) hearing.meter.current = node; }}
    onClick={() => { if (on) hearing.finish(); else void hearing.listen().then((words) => { if (words) onHeard(words); }).catch(() => undefined); }}>
    {hearing.listening === "writing" ? <LoaderCircle size={18} className="spin" aria-hidden="true" /> : on ? <Square size={16} aria-hidden="true" /> : <Mic size={18} aria-hidden="true" />}</button>;
}

/** A whole evening without typing: the Game Master speaks, then it listens, and what's said is the move. */
export function OutLoud({ hearing, speaking, free, fight = false, who = "", choices, roll, onMove, onAgain, onRetell, onBack, onYield, onRoll, onHush }: {
  hearing: HearingControls;
  speaking: boolean;
  free: boolean; // it's the player's turn, and there's nothing else going on
  fight?: boolean; // it's a fight, and the words are about that
  who?: string; // whose turn it is, when the player plays more than one of them
  choices: string[];
  roll: string; // what's to be rolled, or nothing
  onMove: (words: string) => void;
  onAgain: () => void;
  onRetell?: () => void;
  onBack?: () => void;
  onYield?: () => void; // to the voice in the hero's head
  onRoll: () => void;
  onHush: () => void; // the Game Master may stop talking
}) {
  const [resting, setResting] = useState(false);
  const [heard, setHeard] = useState("");
  const silent = useRef(0);
  const now = useRef({ choices, onMove, onAgain, onRetell, onBack, onYield });
  now.current = { choices, onMove, onAgain, onRetell, onBack, onYield };
  const { listen, finish, listening } = hearing;
  const can = hearing.status?.state === "ready";

  useEffect(() => { if (speaking) finish(false); }, [speaking, finish]); // it would only hear itself
  useEffect(() => {
    if (!roll || speaking) return;
    const timer = window.setTimeout(onRoll, ROLL);
    return () => window.clearTimeout(timer);
  }, [roll, speaking, onRoll]);
  useEffect(() => {
    if (resting || speaking || !free || !can || roll || listening !== "off") return;
    const timer = window.setTimeout(() => void listen().then((words) => {
      const said = understand(words, now.current.choices);
      setHeard(words);
      if (said.kind === "nothing") { silent.current += 1; if (silent.current >= PATIENCE) setResting(true); return; }
      silent.current = 0;
      if (said.kind === "move") now.current.onMove(said.text);
      else if (said.kind === "again") now.current.onAgain();
      else if (said.kind === "retell") now.current.onRetell?.();
      else if (said.kind === "back") now.current.onBack?.();
      else if (said.kind === "yield") now.current.onYield?.();
      else if (said.kind === "rest") setResting(true);
    }).catch(() => setResting(true)), BEFORE);
    return () => window.clearTimeout(timer);
  }, [resting, speaking, free, can, roll, listening, listen]);

  const told = !can ? hearing.status?.state === "downloading" ? `Learning to listen: ${Math.round((hearing.status.progress ?? 0) * 100)}%` : "It can't hear you yet"
    : speaking ? "The Game Master is speaking" : roll ? `${roll}. The dice are rolling…` : listening === "speaking" ? "I'm listening…" : listening === "writing" ? "Writing it down…"
    : resting ? "Not listening" : listening === "waiting" ? fight ? `${who ? `${who}'s` : "Your"} turn. What do you do?` : "What do you do?" : free ? "One moment…" : "The Game Master is thinking…";
  return <section className={`out-loud ${speaking ? "speaking" : listening}`} aria-label="Out loud">
    <span className="out-loud-ear" ref={(node) => { if (node) hearing.meter.current = node; }} aria-hidden="true">{resting || !can ? <MicOff size={24} /> : <Ear size={24} />}</span>
    <div><p role="status"><strong>{told}</strong></p>
      {heard ? <p className="hint">You said: “{heard}”</p> : <p className="hint">{fight ? "“I attack the second goblin.” “Fire Bolt at the big one.” “I hide.” Or anything else that you think of."
        : "Say your move, or “the second one”. “Say that again”, “take that back” and “stop listening” work too."}</p>}</div>
    <div className="out-loud-buttons">
      {!can ? <button type="button" className="primary" disabled={hearing.status?.state === "downloading" || hearing.status?.state === "installing"} onClick={() => void hearing.ready()}><Mic size={16} aria-hidden="true" /> Teach it to listen</button>
        : speaking ? <button type="button" className="secondary" onClick={onHush}>I know, I know</button>
        : resting ? <button type="button" className="primary" onClick={() => { silent.current = 0; setResting(false); }}><Mic size={16} aria-hidden="true" /> Listen again</button>
        : <>{listening === "speaking" && <button type="button" className="secondary" onClick={() => finish()}>That&rsquo;s it</button>}
          <button type="button" className="secondary" onClick={() => { finish(false); setResting(true); }}><MicOff size={16} aria-hidden="true" /> Stop listening</button></>}
    </div>
    {can && choices.length > 0 && !roll && <ol className={fight ? "out-loud-ideas plain" : "out-loud-ideas"} aria-label={fight ? "What you can do" : "Some ideas"}>{choices.map((one) => <li key={one}>{one}</li>)}</ol>}
  </section>;
}
