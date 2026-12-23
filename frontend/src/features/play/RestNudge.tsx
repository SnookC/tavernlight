import { BedDouble, Hourglass } from "lucide-react";
import { useState } from "react";

const REST = /\b(?:short|long) rest\b|\b(?:take|have|get) (?:a |some )?(?:short |long |quick )?rest\b|\b(?:i|we) (?:sit and )?rest\b|\bmake camp\b|\bcamp for the night\b|\bsleep (?:for|until|through)\b|\bcatch (?:my|our) breath\b/i;

/** True when a typed move asks to rest, which the story alone can't do for hit points. */
export function wantsRest(move: string): boolean {
  return REST.test(move);
}

/** Typing "I take a short rest" only tells the story; this offers the real rest beside it. */
export function RestNudge({ move, disabled = false, onRest }: {
  move: string;
  disabled?: boolean;
  onRest: (kind: "short" | "long", hitDice?: number) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  if (!wantsRest(move)) return null;
  const rest = async (kind: "short" | "long") => {
    setBusy(true);
    try { await onRest(kind, kind === "short" ? 1 : undefined); } finally { setBusy(false); }
  };
  return (
    <div className="rest-nudge" role="note">
      <span>Hit points come back only with a rest, not by telling the story. Rest now?</span>
      <button type="button" className="secondary" disabled={disabled || busy} onClick={() => void rest("short")}>
        <Hourglass size={14} aria-hidden="true" />Short rest (1 hour)
      </button>
      <button type="button" className="secondary" disabled={disabled || busy} onClick={() => void rest("long")}>
        <BedDouble size={14} aria-hidden="true" />Long rest (the night)
      </button>
    </div>
  );
}
