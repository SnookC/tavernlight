import { BarChart3 } from "lucide-react";
import type { Tally } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

const ROWS: { key: keyof Tally; label: string; unit?: string }[] = [
  { key: "moves", label: "Moves made" },
  { key: "fights_won", label: "Fights won" },
  { key: "fights_fled", label: "Fights fled" },
  { key: "foes_defeated", label: "Foes defeated" },
  { key: "natural_20s", label: "Natural 20s" },
  { key: "natural_1s", label: "Natural 1s" },
  { key: "gold_found", label: "Coin found", unit: "gp" },
  { key: "fortune", label: "Your fortune", unit: "gp" }
];

/** The adventure in numbers. */
export function TallyPanel({ tally }: { tally?: Tally }) {
  if (!tally || tally.moves === 0) return null;
  return (
    <section className="rail-panel tally-panel">
      <PanelTitle id="tally" icon={<BarChart3 size={16} aria-hidden="true" />}>Adventure so far</PanelTitle>
      <dl>
        {ROWS.filter((row) => tally[row.key] !== undefined).map((row) => (
          <div key={row.key}>
            <dt>{row.label}</dt>
            <dd>{row.unit ? `${tally[row.key]?.toLocaleString("en-US")} ${row.unit}` : tally[row.key]}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
