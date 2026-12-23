import { useState } from "react";
import { Brain, X } from "lucide-react";

/** The facts the GM keeps between turns. Local models sometimes get one wrong: strike it out,
 * or remind the GM of something it should know. */
export function GmMemoryPanel({ facts, onEdit }: {
  facts: string[];
  onEdit?: (change: { add?: string; remove?: string }) => Promise<void>;
}) {
  const [reminder, setReminder] = useState("");
  const [saving, setSaving] = useState(false);
  if (!onEdit) return null;
  const change = async (edit: { add?: string; remove?: string }) => {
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
      <div className="panel-title"><Brain size={16} aria-hidden="true" /><strong>What the GM remembers</strong></div>
      <small>The facts the GM keeps in mind every turn. Strike out anything it got wrong.</small>
      {facts.length === 0
        ? <p className="muted">Nothing yet. Facts build up as you play.</p>
        : <ul aria-label="What the GM remembers">
          {facts.map((fact) => (
            <li key={fact}><span>{fact}</span>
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
