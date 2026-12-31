import { MessageCircle, Sparkles } from "lucide-react";
import { type FormEvent, useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { Spirit } from "../../types";

/** A weapon with a mind of its own: what it wants, what it makes of you, and what it says when you ask. */
export function SpiritPanel({ spirit, disabled = false, onTalk }: {
  spirit: Spirit; disabled?: boolean; onTalk: (words: string) => Promise<string>;
}) {
  const [words, setWords] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const say = async (event: FormEvent) => {
    event.preventDefault();
    const text = words.trim();
    if (!text || busy) return;
    setBusy(true); setError("");
    try { await onTalk(text); setWords(""); } catch (reason: unknown) { setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <section className="rail-panel spirit-panel" data-sulks={spirit.sulks || undefined}>
      <PanelTitle id="spirit" icon={<Sparkles size={16} aria-hidden="true" />}>{spirit.name}</PanelTitle>
      <p className="spirit-what"><strong>{spirit.plus ? `+${spirit.plus} ${spirit.weapon}` : `A plain ${spirit.weapon}, while it sulks`}</strong><small>It {spirit.voice}. It {spirit.wants}. {spirit.sulks ? "Do something that it likes, and all is forgiven." : `It's ${spirit.mood}.`}</small></p>
      {spirit.next > 0 && !spirit.sulks && <span className="bond-bar" role="img" aria-label={`Trust ${spirit.points} of ${spirit.next}`} title="When it trusts you enough, and you're strong enough, its magic grows"><i style={{ width: `${Math.min(100, Math.round(100 * spirit.points / spirit.next))}%` }} /></span>}
      <details className="spirit-ways">
        <summary>What pleases it, and what crosses it</summary>
        <ul>{spirit.likes.map((one) => <li key={one}>{one}</li>)}{spirit.hates.map((one) => <li key={one} data-crosses="true">{one}</li>)}</ul>
      </details>
      {spirit.talk.length > 0 && <ul className="spirit-talk" aria-label={`What you and ${spirit.name} have said`}>
        {spirit.talk.map((one, index) => <li key={index}><small>{one.you}</small><p>“{one.it}”</p></li>)}
      </ul>}
      <form onSubmit={(event) => void say(event)}>
        <input aria-label={`Say something to ${spirit.name}`} placeholder={`Say something to ${spirit.name}`} maxLength={300} value={words} disabled={disabled || busy} onChange={(event) => setWords(event.target.value)} />
        <button type="submit" className="secondary" disabled={disabled || busy || !words.trim()}><MessageCircle size={14} aria-hidden="true" />{busy ? "It thinks..." : "Say it"}</button>
      </form>
      {error && <p role="alert" className="error-text">{error}</p>}
      {spirit.story.length > 0 && <ol className="nemesis-story" aria-label={`What ${spirit.name} makes of you`}>
        {[...spirit.story].reverse().map((one, index) => <li key={index}><small>Day {one.day}</small>{one.text}</li>)}
      </ol>}
    </section>
  );
}
