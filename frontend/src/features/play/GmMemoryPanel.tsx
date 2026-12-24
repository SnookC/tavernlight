import { useState } from "react";
import { Brain, Pin, PinOff, X } from "lucide-react";
import { PanelTitle } from "../../components/PanelTitle";

/** The facts the GM keeps between turns. Local models sometimes get one wrong: strike it out,
 * or remind the GM of something it should know. */
export function GmMemoryPanel({ facts, pinned = [], onEdit }: {
  facts: string[];
  pinned?: string[];
  onEdit?: (change: { add?: string; remove?: string; pin?: string; unpin?: string }) => Promise<void>;
}) {
  const isPinned = (fact: string) => pinned.some((pin) => pin.toLowerCase() === fact.toLowerCase());
  const [reminder, setReminder] = useState("");
  const [saving, setSaving] = useState(false);
  if (!onEdit) return null;
  const change = async (edit: { add?: string; remove?: string; pin?: string; unpin?: string }) => {
    setSaving(true);
    try { await onEdit(edit); } finally { setSaving(false); }
  };
  const remember = async () => {
    const text = reminder.trim();
    if (!text) return;
    await change({ add: text });
    setReminder("");
  };
  return (
    <section className="rail-panel gm-memory-panel">
      <PanelTitle id="memory" folded icon={<Brain size={16} aria-hidden="true" />}>What the GM remembers</PanelTitle>
      <small>The facts the GM keeps in mind every turn. Strike out anything it got wrong, and pin up to five that must never be forgotten.</small>
      {facts.length === 0
        ? <p className="muted">Nothing yet. Facts build up as you play.</p>
        : <ul aria-label="What the GM remembers">
          {facts.map((fact) => (
            <li key={fact} className={isPinned(fact) ? "pinned" : undefined}><span>{fact}</span>
              <button type="button" className="icon-button" disabled={saving}
                aria-label={`${isPinned(fact) ? "Unpin" : "Pin"}: ${fact}`}
                onClick={() => void change(isPinned(fact) ? { unpin: fact } : { pin: fact })}>
                {isPinned(fact) ? <PinOff size={14} /> : <Pin size={14} />}</button>
              <button type="button" className="icon-button" disabled={saving} aria-label={`Forget: ${fact}`}
                onClick={() => void change({ remove: fact })}><X size={14} /></button></li>
          ))}
        </ul>}
      <input aria-label="Remind the GM" value={reminder} maxLength={160} placeholder="e.g. The iron door needs a brass key"
        onChange={(event) => setReminder(event.target.value)}
        onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); void remember(); } }} />
      <button type="button" disabled={!reminder.trim() || saving} onClick={() => void remember()}>Remember</button>
    </section>
  );
}
