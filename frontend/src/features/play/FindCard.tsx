import { Gem } from "lucide-react";
import { useEffect, useState } from "react";
import type { Find } from "../../types";

/** Treasure the hero has found and not taken yet: one thing at a time, or all of it. */
export function FindCard({ find, disabled = false, onTake }: {
  find: Find | null;
  disabled?: boolean;
  onTake: (items: string[] | null) => Promise<string>;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const lying = (find?.items ?? []).map((one) => one.item).join("|");
  useEffect(() => { setError(""); }, [lying]);
  const act = async (items: string[] | null) => {
    setBusy(true);
    setError("");
    try { setNote(await onTake(items)); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const items = find?.items ?? [];
  if (items.length === 0 && !note && !error) return null;
  return (
    <section className="offers-card find-card" aria-label="Treasure found here">
      {items.length > 0 && <><h3><Gem size={15} aria-hidden="true" /> Here for the taking</h3>
      <ul>
        {items.map((one) => <li key={one.item}>
          <span><b>{one.name}</b>{one.note && <small> {one.note}</small>}</span>
          <button type="button" className="secondary" disabled={disabled || busy} aria-label={`Take ${one.name}`}
            onClick={() => void act([one.item])}>Take</button>
        </li>)}
      </ul>
      {items.length > 1 && <button type="button" className="secondary" disabled={disabled || busy} onClick={() => void act(null)}>Take it all</button>}</>}
      <p role="status" className="market-note">{note}</p>
      {error && <p role="alert" className="error-text">{error}</p>}
    </section>
  );
}
