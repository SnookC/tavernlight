import { useState } from "react";
import { X } from "lucide-react";
import { Dialog } from "../../components/Dialog";
import type { BenchApi } from "../../types";
import { Workbench } from "./Workbench";

export type DowntimeActivity = "work" | "brew" | "carouse" | "research" | "wait";

const ACTIVITIES: { id: DowntimeActivity; label: string; blurb: (days: number) => string }[] = [
  { id: "work", label: "Work a trade", blurb: (days) => `Earn coin with your best skill: from a few silver to about ${4 * days} gp.` },
  { id: "brew", label: "Brew potions", blurb: (days) => `One healing potion a day, for ${25 * days} gp of herbs. A Medicine check decides if the batch comes out whole.` },
  { id: "carouse", label: "Carouse", blurb: (days) => `${5 * days} gp on good company. A fine showing can make friends and lift your spirits (Inspiration).` },
  { id: "research", label: "Research", blurb: () => "Ask around and dig through records. Each extra day helps, and a good find gives the GM a true lead to share." },
  { id: "wait", label: "Let the days go by", blurb: (days) => `${days === 1 ? "A quiet day" : `${days} quiet days`}, for wounds to heal, ventures to come home and businesses to pay.` }
];
/** Work and waiting can take a month; the rest is a week's fun at most. */
const spans = (activity: DowntimeActivity) => activity === "work" || activity === "wait" ? [1, 2, 3, 4, 5, 6, 7, 14, 21, 28] : [1, 2, 3, 4, 5, 6, 7];

type Choice = DowntimeActivity | "craft" | "learn";
const BENCH: { id: "craft" | "learn"; label: string }[] = [
  { id: "craft", label: "Make something" }, { id: "learn", label: "Learn a trade" }
];

/** Days in town between adventures. The party sleeps each night and ends them fully rested. */
export function DowntimeDialog({ bench, onSpend, onClose }: {
  bench?: BenchApi;
  onSpend: (activity: DowntimeActivity, days: number, topic: string) => void;
  onClose: () => void;
}) {
  const [activity, setActivity] = useState<Choice>("work");
  const [days, setDays] = useState(1);
  const [topic, setTopic] = useState("");
  const chosen = ACTIVITIES.find((entry) => entry.id === activity);
  const ready = activity !== "research" || topic.trim().length > 0;
  return (
    <Dialog titleId="downtime-title" onClose={onClose} className="confirm-dialog">
      <div className="modal-head"><div><span className="eyebrow">Between adventures</span>
        <h2 id="downtime-title">Downtime</h2></div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Cancel downtime"><X size={17} /></button></div>
      <fieldset className="downtime-activities">
        <legend>How do you spend the days?</legend>
        {ACTIVITIES.map((entry) => (
          <label key={entry.id}>
            <input type="radio" name="downtime-activity" value={entry.id} checked={activity === entry.id}
              onChange={() => { setActivity(entry.id); setDays((chosenDays) => Math.min(chosenDays, spans(entry.id).at(-1)!)); }} />
            <span>{entry.label}</span>
          </label>
        ))}
        {bench && BENCH.map((entry) => (
          <label key={entry.id}>
            <input type="radio" name="downtime-activity" value={entry.id} checked={activity === entry.id} onChange={() => setActivity(entry.id)} />
            <span>{entry.label}</span>
          </label>
        ))}
      </fieldset>
      {bench && !chosen && <Workbench api={bench} learning={activity === "learn"} key={activity}
        onGo={(request) => { onClose(); void bench.work(request); }} />}
      {chosen && <><p className="dialog-copy">{chosen.blurb(days)}</p>
      <label className="rest-dice-field"><span>Days</span>
        <select value={days} onChange={(event) => setDays(Number(event.target.value))}>
          {spans(chosen.id).map((value) => <option key={value} value={value}>{value}</option>)}
        </select></label>
      {activity === "research" && <label className="rest-dice-field"><span>What to research</span>
        <input type="text" maxLength={120} value={topic} onChange={(event) => setTopic(event.target.value)}
          placeholder="The Shattered Gate, a noble family, an old ruin..." /></label>}</>}
      <p className="dialog-copy">The party sleeps each night and ends the downtime fully rested.</p>
      <div className="modal-actions"><button type="button" className="secondary" onClick={onClose}>Cancel</button>
        {chosen && <button type="button" className="primary inline-primary" disabled={!ready}
          onClick={() => onSpend(chosen.id, days, topic.trim())}>Spend the days</button>}</div>
    </Dialog>
  );
}
