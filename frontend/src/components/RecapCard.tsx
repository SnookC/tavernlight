import { ScrollText, X } from "lucide-react";
import { useEffect, useState } from "react";
import { postJson } from "../lib/api";

// One request per campaign while the app is open; the server keeps the recap for the session.
const recaps = new Map<number, Promise<string | null>>();

export function resetRecapsForTests() {
  recaps.clear();
}

function loadRecap(campaignId: number): Promise<string | null> {
  let pending = recaps.get(campaignId);
  if (!pending) {
    pending = postJson<{ recap: string | null }>(`/campaigns/${campaignId}/recap`)
      .then((result) => result.recap)
      .catch(() => null);
    recaps.set(campaignId, pending);
  }
  return pending;
}

/** "Previously on..." when you come back to a campaign after a break. */
export function RecapCard({ campaignId, title }: { campaignId: number; title: string }) {
  const [recap, setRecap] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState(false);
  useEffect(() => {
    let live = true;
    setRecap(null);
    setDismissed(false);
    void loadRecap(campaignId).then((text) => { if (live) setRecap(text); });
    return () => { live = false; };
  }, [campaignId]);
  if (!recap || dismissed) return null;
  return (
    <aside className="recap-card" aria-label="Story so far">
      <ScrollText size={18} aria-hidden="true" />
      <div>
        <span className="eyebrow">Previously on {title}</span>
        <p>{recap}</p>
      </div>
      <button type="button" className="icon-button" aria-label="Dismiss recap" onClick={() => setDismissed(true)}>
        <X size={15} aria-hidden="true" />
      </button>
    </aside>
  );
}
