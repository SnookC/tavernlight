import { Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { CHANGELOG, unseen } from "../lib/changelog";
import { Dialog } from "./Dialog";

const SEEN_KEY = "tavernlight.seenVersion";
// Players from before this window existed last saw 0.2.0, the version on most PCs at the time.
const BEFORE_WHATS_NEW = "0.2.0";
const FIRST_SHOWN = 8;

/** Shown once after an update: what changed since the version you last saw. */
export function WhatsNew({ hasCampaigns, onOpenChange }: {
  hasCampaigns: boolean | undefined;
  onOpenChange?: (open: boolean) => void;
}) {
  const current = CHANGELOG[0]?.version ?? "";
  const [entries, setEntries] = useState<ReturnType<typeof unseen>>([]);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    if (hasCampaigns === undefined) return; // wait until we know whether this is a new player
    let seen: string | null = null;
    try {
      seen = window.localStorage.getItem(SEEN_KEY);
    } catch {
      return;
    }
    if (seen === null && !hasCampaigns) {
      try { window.localStorage.setItem(SEEN_KEY, current); } catch { /* storage unavailable */ }
      return;
    }
    setEntries(unseen(seen ?? BEFORE_WHATS_NEW));
  }, [current, hasCampaigns]);

  const open = entries.length > 0;
  useEffect(() => { onOpenChange?.(open); }, [open, onOpenChange]);

  if (!open) return null;
  const close = () => {
    try { window.localStorage.setItem(SEEN_KEY, current); } catch { /* storage unavailable */ }
    setEntries([]);
  };
  return (
    <Dialog titleId="whats-new-title" onClose={close} className="whats-new">
      <header className="whats-new-head">
        <Sparkles size={20} aria-hidden="true" />
        <h2 id="whats-new-title">What's new in Tavernlight</h2>
      </header>
      {entries.length > FIRST_SHOWN && <p className="whats-new-count">{entries.length} updates since you last played</p>}
      <div className="whats-new-list">
        {(showAll ? entries : entries.slice(0, FIRST_SHOWN)).map((entry) => (
          <section key={entry.version}>
            <h3>{entry.title} <small>{entry.version}</small></h3>
            <ul>{entry.items.map((item) => <li key={item}>{item}</li>)}</ul>
          </section>
        ))}
        {!showAll && entries.length > FIRST_SHOWN && (
          <section className="whats-new-older">
            <h3>Also new</h3>
            <p>{entries.slice(FIRST_SHOWN).map((entry) => entry.title).join(" · ")}</p>
            <button type="button" className="secondary whats-new-more" onClick={() => setShowAll(true)}>
              Show {entries.length - FIRST_SHOWN} older updates
            </button>
          </section>
        )}
      </div>
      <button type="button" className="whats-new-close" onClick={close} data-dialog-initial-focus>Got it</button>
    </Dialog>
  );
}
