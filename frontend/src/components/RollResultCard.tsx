import { Dice5 } from "lucide-react";
import { rollHeadline } from "../lib/dice";
import type { RollResult } from "../types";

/** The last roll, shown big above the scene until the player's next move. */
export function RollResultCard({ roll }: { roll: RollResult }) {
  const headline = rollHeadline(roll);
  return (
    <section className={`roll-result-card ${headline.tone}`} aria-label="Roll result">
      <div className="roll-result-die" aria-hidden="true"><Dice5 size={18} /><strong>{roll.total}</strong></div>
      <div className="roll-result-copy">
        <strong>{headline.title}</strong>
        {roll.reason && <span>{roll.reason}</span>}
        <small>{headline.math}</small>
      </div>
    </section>
  );
}
