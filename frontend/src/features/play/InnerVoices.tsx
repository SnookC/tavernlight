import { Brain, Star } from "lucide-react";
import { useState } from "react";
import { PanelTitle } from "../../components/PanelTitle";
import type { InnerVoices } from "../../types";

/** What one of the hero's own voices has just said, under the scene that it's about. */
export function InnerWhisper({ now, busy, onAnswer }: {
  now: InnerVoices["now"]; busy: boolean; onAnswer: (giveIn: boolean) => Promise<void>;
}) {
  if (!now) return null;
  return <aside className={`inner-whisper inner-${now.voice}`} aria-label={`${now.name}, in your head`}>
    <p><strong>{now.name}</strong> <q>{now.line}</q></p>
    <div>
      <button type="button" className="secondary" disabled={busy} onClick={() => void onAnswer(true)}>{now.move}
        {now.earns && <small><Star size={13} aria-hidden="true" /> Inspiration</small>}</button>
      <button type="button" className="link-button" disabled={busy} onClick={() => void onAnswer(false)}>Not now</button>
    </div>
  </aside>;
}

/** Who's in there. Two at most. */
export function InnerVoicesPanel({ inner, hero, onChoose }: {
  inner: InnerVoices; hero: string; onChoose?: (voices: string[]) => Promise<void>;
}) {
  const [saving, setSaving] = useState(false);
  if (!onChoose || !inner.all?.length) return null;
  async function change(key: string, on: boolean) {
    setSaving(true);
    try { await onChoose!(on ? [...inner.mine, key] : inner.mine.filter((one) => one !== key)); } finally { setSaving(false); }
  }
  const full = inner.mine.length >= inner.most;
  return <section className="rail-panel inner-panel">
    <PanelTitle id="inner" icon={<Brain size={16} aria-hidden="true" />}>The voices in {hero || "your hero"}&rsquo;s head</PanelTitle>
    <p className="hint">Pick one or two. Now and then, one of them has something to say about a scene, and a move ready. Giving in earns Inspiration, once a day.</p>
    <ul>{inner.all.map((one) => {
      const on = inner.mine.includes(one.key);
      return <li key={one.key}><label className={full && !on ? "full" : undefined}>
        <input type="checkbox" checked={on} disabled={saving || (full && !on)} onChange={(event) => void change(one.key, event.target.checked)} />
        <span><strong>{one.name}</strong><small>{one.told}</small></span></label></li>;
    })}</ul>
  </section>;
}
