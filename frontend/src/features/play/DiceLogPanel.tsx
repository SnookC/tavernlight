import { Dices } from "lucide-react";
import type { DiceLog, DiceLogRoll } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

function sign(value: number): string {
  return value >= 0 ? `+ ${value}` : `− ${Math.abs(value)}`;
}

function resultText(roll: DiceLogRoll): string {
  const against = roll.dc ? ` vs DC ${roll.dc}` : "";
  if (roll.outcome === "success") return `${roll.total}${against} · success`;
  if (roll.outcome === "failure") return `${roll.total}${against} · failure`;
  return `${roll.total}`;
}

/** Every roll laid open, newest first, with how the d20s have averaged so far. */
export function DiceLogPanel({ log }: { log?: DiceLog }) {
  if (!log || log.rolls.length === 0) return null;
  return (
    <section className="rail-panel dice-log-panel">
      <PanelTitle id="dice" folded icon={<Dices size={16} aria-hidden="true" />}>Dice log</PanelTitle>
      {log.d20_average !== null && (
        <p className="dice-fair">
          Your d20s average {log.d20_average.toFixed(1)} over {log.d20_count} roll{log.d20_count === 1 ? "" : "s"} (a fair die averages 10.5).
        </p>
      )}
      <ol aria-label="Recent rolls" tabIndex={0}>
        {log.rolls.map((roll) => (
          <li key={roll.id}>
            <span>{roll.what}</span>
            <span className="dice-result" data-outcome={roll.outcome}>{resultText(roll)}</span>
            <small>
              {roll.formula}: rolled {roll.faces.join(", ") || "—"}
              {roll.modifier ? ` ${sign(roll.modifier)}` : ""}
              {roll.natural === 20 && <span className="nat"> · natural 20</span>}
              {roll.natural === 1 && <span className="nat"> · natural 1</span>}
            </small>
          </li>
        ))}
      </ol>
    </section>
  );
}
