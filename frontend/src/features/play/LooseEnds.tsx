import { ListChecks } from "lucide-react";
import type { CampaignDetail } from "../../types";
import { PanelTitle, showPanel } from "../../components/PanelTitle";
import { thePlace } from "../../lib/town";

export type LooseEnd = {
  key: string;
  what: string;
  /** The move that takes it up, or the Journal panel where it's dealt with. */
  move?: string;
  panel?: string;
  action: string;
};

const gold = (amount: number) => `${amount.toLocaleString("en-US")} gp`;
const MOST = 6;

/** What the hero has started and not finished, the most pressing first. */
export function looseEnds(detail: CampaignDetail): LooseEnd[] {
  const ends: LooseEnd[] = [];
  const { jobs, fortune } = detail;
  for (const job of jobs?.owed ?? []) ends.push({
    key: `owed:${job.title}`, what: `${job.who} owes you ${gold(job.pay)}. The job is done.`, action: "Collect it",
    move: `I go to ${job.who}, tell them the job is done, and ask for my pay.`
  });
  for (const one of fortune?.holdings?.owned ?? []) if (one.trouble) ends.push({
    key: `trouble:${one.key}`, what: `Trouble at ${one.title}: ${one.trouble}.`, action: "See to it", panel: "business"
  });
  if (detail.bastion?.asks) ends.push({ key: "bastion", what: `${detail.bastion.name ?? "Your bastion"} needs a word from you.`, action: "Look in", panel: "bastion" });
  const taken = new Set((jobs?.taken ?? []).map((job) => job.title));
  for (const job of jobs?.taken ?? []) ends.push({
    key: `job:${job.title}`, what: job.has ? `You have the ${job.has}. ${job.who} pays ${gold(job.pay)} for it.` : `${job.title}, for ${job.who}. ${gold(job.pay)} when it's done.`,
    action: job.has ? "Bring it back" : "Set out",
    move: job.has ? `I go back to ${job.who} and bring them the ${job.has}.` : `I set out for ${thePlace(job.spot)} to do the job for ${job.who}.`
  });
  const seen = new Set<string>();
  for (const quest of detail.quests) {
    if (quest.status !== "active" || taken.has(quest.title)) continue;
    const mystery = detail.mysteries?.find((one) => one.title === quest.title);
    if (!mystery) continue; // plain quests are listed in full just below, under World
    const same = mystery.clues.join("|");
    if (same && seen.has(same)) continue; // two quests about one ghost
    if (same) seen.add(same);
    ends.push({
      key: `quest:${quest.id}`, action: "Take it up", move: `I work on the quest: ${quest.title}.`,
      what: mystery.left === 0 ? `${quest.title}: you know enough to settle it.`
        : `${quest.title}: ${mystery.left} ${mystery.left === 1 ? "clue" : "clues"} to find.`
    });
  }
  if (fortune?.letter) ends.push({ key: "letter", what: `A letter from ${fortune.letter.name} is waiting above your move.`, action: "" });
  if (detail.bastion?.at_home && (detail.bastion.idle ?? 0) > 0) ends.push({
    key: "idle", what: `${detail.bastion.idle === 1 ? "A room" : `${detail.bastion.idle} rooms`} at ${detail.bastion.name ?? "home"} with nothing to do.`, action: "Give orders", panel: "bastion"
  });
  const buy = (fortune?.holdings?.for_sale ?? []).filter((one) => one.can).at(-1);
  if (buy) ends.push({ key: "buy", what: `You could buy ${buy.title} for ${gold(buy.price)}.`, action: "Have a look", panel: "business" });
  return ends;
}

/** At the top of the Journal: where things stand, for whoever comes back after a week. */
export function LooseEnds({ detail, disabled = false, onMove }: {
  detail: CampaignDetail;
  disabled?: boolean;
  onMove: (move: string) => void;
}) {
  const ends = looseEnds(detail);
  if (ends.length === 0) return null;
  const shown = ends.slice(0, MOST);
  return (
    <section className="rail-panel loose-ends">
      <PanelTitle id="ends" icon={<ListChecks size={16} aria-hidden="true" />}>Loose ends</PanelTitle>
      <ul aria-label="Loose ends">
        {shown.map((end) => <li key={end.key}>
          <span>{end.what}</span>
          {end.move ? <button type="button" className="link-button" disabled={disabled} aria-label={`${end.action}: ${end.what}`} onClick={() => onMove(end.move!)}>{end.action}</button>
            : end.panel ? <button type="button" className="link-button" aria-label={`${end.action}: ${end.what}`} onClick={() => showPanel(end.panel!)}>{end.action}</button> : null}
        </li>)}
      </ul>
      {ends.length > MOST && <small>And {ends.length - MOST} more, further down.</small>}
    </section>
  );
}
