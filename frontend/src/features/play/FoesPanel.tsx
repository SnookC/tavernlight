import { Skull } from "lucide-react";
import type { FoeFaced } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

/** The party's own monster notes: what they've fought and what beating it twice taught them. */
export function FoesPanel({ foes, atLarge = [] }: { foes?: FoeFaced[]; atLarge?: string[] }) {
  if ((!foes || foes.length === 0) && atLarge.length === 0) return null;
  return (
    <section className="rail-panel foes-panel">
      <PanelTitle id="foes" icon={<Skull size={16} aria-hidden="true" />}>Foes faced</PanelTitle>
      {atLarge.length > 0 && <div className="foes-at-large">
        <strong>Still at large</strong>
        <ul aria-label="Foes still at large">{atLarge.map((line) => <li key={line}>{line}</li>)}</ul>
      </div>}
      <ul>
        {(foes ?? []).map((foe) => {
          const parts = [`Met ${foe.met}`, `beaten ${foe.defeated}`];
          if (foe.fled) parts.push(`fled ${foe.fled}`);
          if (foe.surrendered) parts.push(`surrendered ${foe.surrendered}`);
          return (
            <li key={foe.name}>
              <strong>{foe.name}</strong>
              <small>{parts.join(" · ")}</small>
              <p>{foe.known || "Beat two to learn more."}</p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
