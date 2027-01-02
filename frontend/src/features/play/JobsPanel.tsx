import { Coins } from "lucide-react";
import { useState } from "react";
import type { JobsView } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";
import { thePlace } from "../../lib/town";

/** Work for hire, in town: who wants what done, what it pays, and the jobs in hand. */
export function JobsPanel({ jobs, disabled = false, onTake, onHaggle, onMove }: {
  jobs: JobsView;
  disabled?: boolean;
  onTake: (key: string) => Promise<string>;
  onHaggle: (key: string) => Promise<string>;
  /** Fills in the player's next move. */
  onMove: (move: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const act = async (what: (key: string) => Promise<string>, key: string) => {
    setBusy(true);
    setError("");
    try { setNote(await what(key)); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  return (
    <section className="rail-panel jobs-panel">
      <PanelTitle id="work" icon={<Coins size={16} aria-hidden="true" />}>Work</PanelTitle>
      {jobs.taken.length > 0 && <ul className="job-list" aria-label="Jobs you've taken">
        {jobs.taken.map((job) => <li key={job.title} className="taken">
          <strong>{job.title}</strong>
          <small>{job.who} pays {job.pay.toLocaleString("en-US")} gp. {job.has ? `You have the ${job.has}.` : `${job.spot.charAt(0).toUpperCase() + job.spot.slice(1)}.`}</small>
          <span className="job-actions">
            {job.has ? <button type="button" className="link-button" disabled={disabled} aria-label={`Bring it back: ${job.title}`}
              onClick={() => onMove(`I go back to ${job.who} and bring them the ${job.has}.`)}>Bring it to {job.who}</button>
            : <button type="button" className="link-button" disabled={disabled} aria-label={`Set out: ${job.title}`}
              onClick={() => onMove(`I set out for ${thePlace(job.spot)} to do the job for ${job.who}.`)}>Set out</button>}
            <button type="button" className="link-button" disabled={disabled} aria-label={`Report back: ${job.title}`}
              onClick={() => onMove(`I go back to ${job.who} and report on the job: ${job.title}.`)}>Report back</button>
          </span>
        </li>)}
      </ul>}
      {(jobs.owed ?? []).length > 0 && <ul className="job-list" aria-label="Jobs to be paid for">
        {(jobs.owed ?? []).map((job) => <li key={job.title} className="taken">
          <strong>{job.title}</strong> <b>{job.pay.toLocaleString("en-US")} gp</b>
          <small>Done! {job.who} will pay when you tell them.</small>
          <span className="job-actions">
            <button type="button" className="link-button" disabled={disabled} aria-label={`Collect the pay: ${job.title}`}
              onClick={() => onMove(`I go to ${job.who}, tell them the job is done, and ask for my pay.`)}>Collect your pay</button>
          </span>
        </li>)}
      </ul>}
      <p className="panel-help">{!jobs.in_town ? "There's no work out here. Look for some in town."
        : jobs.full ? "Two jobs at a time is plenty. Others will come up."
          : "Honest coin, more or less. There are new jobs every few days, and the pay grows with your name."}</p>
      {jobs.in_town && !jobs.full && <ul className="job-list" aria-label="Jobs on offer">
        {jobs.offers.map((job) => <li key={job.key}>
          <strong>{job.title}</strong> <b>{job.pay.toLocaleString("en-US")} gp</b>
          <p>“{job.pitch}”</p>
          <small>{job.who}, {job.role}. {job.risk}.</small>
          <span className="job-actions">
            <button type="button" className="secondary" disabled={disabled || busy} aria-label={`Take it: ${job.title}`}
              onClick={() => void act(onTake, job.key)}>Take it</button>
            {!job.haggled && <button type="button" className="link-button" disabled={disabled || busy} aria-label={`Ask for more: ${job.title}`}
              title="A Persuasion check, once for each job" onClick={() => void act(onHaggle, job.key)}>Ask for more</button>}
          </span>
        </li>)}
      </ul>}
      <p className="market-note" role="status">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
    </section>
  );
}
