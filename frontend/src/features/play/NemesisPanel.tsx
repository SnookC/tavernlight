import { Coins, Compass, DoorOpen, Ear, HandHeart, Swords } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import { MONSTER_ART } from "../../lib/tokenArt";
import type { Nemesis, NemesisMove } from "../../types";

const ENDED: Record<string, string> = { slain: "Dead, by your hand.", captured: "Behind bars.", truce: "You've made your peace." };

/** Somebody who got away, and what they've made of it since. */
export function NemesisPanel({ nemesis, disabled = false, onDo, onSay }: {
  nemesis: Nemesis; disabled?: boolean; onDo: (what: NemesisMove) => Promise<string>; onSay: (words: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const act = async (what: NemesisMove) => {
    setBusy(true); setError("");
    try { setNote(await onDo(what)); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const [icon, tint] = MONSTER_ART[nemesis.kind] ?? ["bandit", "#f38ba8"];
  const story = [...nemesis.story].reverse();
  return (
    <section className="rail-panel nemesis-panel" data-ended={nemesis.ended || undefined}>
      <PanelTitle id="nemesis" icon={<Swords size={16} aria-hidden="true" />}>{nemesis.ended ? "An old score" : "Somebody remembers you"}</PanelTitle>
      <div className="nemesis-face">
        <span className="nemesis-token" style={{ borderColor: tint }}><i style={{ background: tint, maskImage: `url(/icons/tokens/${icon}.svg)`, WebkitMaskImage: `url(/icons/tokens/${icon}.svg)` }} /></span>
        <div><strong>{nemesis.name}</strong><small>{nemesis.ended ? ENDED[nemesis.ended] : `${nemesis.first} ${nemesis.why}.`}</small></div>
      </div>
      {!nemesis.ended && (nemesis.learned.length > 0 || nemesis.men > 0) && <ul className="nemesis-learned" aria-label={`What ${nemesis.first} has learned`}>
        {nemesis.learned.map((one) => <li key={one}>{one}.</li>)}
        {nemesis.men > 0 && <li>Pays {["", "one hired hand", "two hired hands", "three hired hands"][nemesis.men]}.</li>}
      </ul>}
      {!nemesis.ended && <div className="job-actions">
        {nemesis.can_ask && <button type="button" className="secondary" disabled={disabled || busy} title="Investigation, Persuasion or Intimidation, DC 13, once a day" onClick={() => void act("ask")}><Ear size={14} aria-hidden="true" />Ask where {nemesis.first} is</button>}
        {nemesis.hideout && !nemesis.at_the_door && <button type="button" className="secondary" disabled={disabled} onClick={() => onSay(nemesis.say)}><Compass size={14} aria-hidden="true" />Go to {nemesis.hideout}</button>}
        {nemesis.at_the_door && <button type="button" className="primary" disabled={disabled || busy} onClick={() => void act("call_out")}><DoorOpen size={14} aria-hidden="true" />Call {nemesis.first} out</button>}
        {nemesis.at_the_door && nemesis.listens && <>
          <button type="button" className="secondary" disabled={disabled || busy} title="Persuasion, DC 12. The money's only taken if there's peace." onClick={() => void act("pay")}><Coins size={14} aria-hidden="true" />Offer {(nemesis.price ?? 0).toLocaleString("en-US")} gp for peace</button>
          <button type="button" className="secondary" disabled={disabled || busy} title="Persuasion, DC 18. Said badly, it's a fight." onClick={() => void act("sorry")}><HandHeart size={14} aria-hidden="true" />Say that you're sorry</button>
        </>}
      </div>}
      <p role="status" className="market-note">{note}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
      <ol className="nemesis-story" aria-label="What has passed between you">
        {story.map((one, index) => <li key={index}><small>Day {one.day}</small>{one.text}</li>)}
      </ol>
      {nemesis.settled.length > (nemesis.ended ? 1 : 0) && <p className="panel-help">Settled before: {nemesis.settled.filter((one) => !nemesis.ended || one.name !== nemesis.name).map((one) => one.name).join(", ")}.</p>}
    </section>
  );
}
