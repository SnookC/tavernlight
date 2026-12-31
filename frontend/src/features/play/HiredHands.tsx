import { UserPlus } from "lucide-react";
import { useState } from "react";
import type { JobsView } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

const gold = (value: number) => value.toLocaleString("en-US");

/** Company for coin: who looks for work in this town, and who works for you already. */
export function HiredHands({ jobs, disabled = false, onHire, onLetGo }: {
  jobs: JobsView;
  disabled?: boolean;
  onHire: (key: string) => Promise<string>;
  onLetGo: (id: number) => Promise<string>;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const hands = jobs.hands ?? [];
  const hired = jobs.hired ?? [];
  if (hands.length === 0 && hired.length === 0) return null;
  const act = async (what: () => Promise<string>) => {
    setBusy(true);
    setError("");
    try { setNote(await what()); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <section className="rail-panel jobs-panel">
      <PanelTitle id="hands" icon={<UserPlus size={16} aria-hidden="true" />}>Hired hands</PanelTitle>
      {hired.length > 0 && <ul className="job-list" aria-label="Who works for you">
        {hired.map((one) => <li key={one.id} className="taken">
          <strong>{one.name}</strong> <b>{gold(one.wage)} gp a day</b>
          <span className="job-actions">
            <button type="button" className="link-button" disabled={disabled || busy} aria-label={`Let ${one.name} go`}
              onClick={() => void act(() => onLetGo(one.id))}>Let them go</button>
          </span>
        </li>)}
      </ul>}
      {hands.length > 0 && <p className="panel-help">{jobs.party_full ? "Your party is as big as it gets. Let somebody go to make room."
        : "They fight at your side and draw their wage every morning. If your purse is empty, they go."}</p>}
      {!jobs.party_full && <ul className="job-list" aria-label="Who is looking for work">
        {hands.map((one) => <li key={one.key}>
          <strong>{one.name}</strong> <b>{gold(one.wage)} gp a day</b>
          <p>“{one.says}”</p>
          <small>{one.ancestry} {one.character_class}, {one.role}. {one.quirk.charAt(0).toUpperCase() + one.quirk.slice(1)}.</small>
          <span className="job-actions">
            <button type="button" className="secondary" disabled={disabled || busy} aria-label={`Hire ${one.name}`}
              onClick={() => void act(() => onHire(one.key))}>Hire</button>
          </span>
        </li>)}
      </ul>}
      <p className="market-note" role="status">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
    </section>
  );
}
