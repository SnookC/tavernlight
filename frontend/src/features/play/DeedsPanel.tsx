import { Award } from "lucide-react";
import type { Deed } from "../../types";

/** Renown the party has earned, and the deeds still out there. */
export function DeedsPanel({ deeds }: { deeds?: Deed[] }) {
  if (!deeds || deeds.length === 0) return null;
  const earned = deeds.filter((deed) => deed.earned);
  const left = deeds.filter((deed) => !deed.earned);
  return (
    <section className="rail-panel deeds-panel">
      <div className="panel-title">
        <Award size={16} aria-hidden="true" />
        <strong>Deeds</strong>
        <span className="deeds-count">{earned.length} of {deeds.length}</span>
      </div>
      {earned.length ? (
        <ul aria-label="Deeds earned">
          {earned.map((deed) => (
            <li key={deed.id} title={deed.how}><Award size={13} aria-hidden="true" />{deed.title}</li>
          ))}
        </ul>
      ) : (
        <p className="muted">No deeds yet. Word of the party will spread as it does great things.</p>
      )}
      {left.length ? (
        <details>
          <summary>Deeds still to earn</summary>
          <ul className="deeds-left">
            {left.map((deed) => (
              <li key={deed.id}><strong>{deed.title}</strong>: {deed.how}</li>
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  );
}
