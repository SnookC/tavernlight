import { useEffect, useState } from "react";
import { errorMessage } from "../lib/api";

export interface ReviveOption { fallen_id: number; name: string; caster_id: number; caster: string; cost: string }

/** Right after a death, a cleric of level 5 (or paladin of 9) can call the fallen back. */
export function ReviveOffer({ load, onRevive }: {
  load: () => Promise<ReviveOption[]>;
  onRevive: (fallenId: number, casterId: number) => Promise<string>;
}) {
  const [options, setOptions] = useState<ReviveOption[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    load().then((items) => { if (live) setOptions(items); }).catch(() => { if (live) setOptions([]); });
    return () => { live = false; };
  }, [load]);
  if (!options.length && !message) return null;
  return (
    <div className="revive-offer">
      {options.map((option) => (
        <div key={option.fallen_id}>
          <button type="button" className="primary inline-primary" disabled={busy}
            aria-label={`${option.caster} casts Revivify on ${option.name}`}
            onClick={async () => {
              setBusy(true);
              try { setMessage(await onRevive(option.fallen_id, option.caster_id)); setOptions([]); }
              catch (error) { setMessage(errorMessage(error)); }
              finally { setBusy(false); }
            }}>
            Revivify {option.name}
          </button>
          <small>{option.caster} can call {option.name} back, for {option.cost}. Only until the story moves on.</small>
        </div>
      ))}
      {message && <p role="status">{message}</p>}
    </div>
  );
}
