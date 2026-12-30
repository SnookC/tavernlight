import { Gem } from "lucide-react";
import { useState } from "react";
import type { Fortune, RichPerson, Venture } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

const gold = (amount: number) => `${amount.toLocaleString("en-US")} gp`;
const CHANCES: Record<string, string> = {
  Safe: "Small and steady: a tenth more, seldom a loss.",
  "A fair risk": "A fifth more is usual. One in four comes back smaller.",
  "A wild gamble": "Lost or halved four times in ten, doubled one in four, and once in a while four times as much.",
  "Your own boats": "A fifth more is usual, and nobody else takes a share. One trip in twenty is lost."
};

/** The stakes on offer: round sums up to what the hero has and is trusted with. */
export function stakes(purse: number, most: number): number[] {
  const top = Math.min(purse, most);
  const sums = [10, 25, 50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 3000, 5000, 7500, 10000, 15000, 20000, 30000, 40000, 60000, 100000];
  return sums.filter((sum) => sum <= top);
}

/** Where the hero stands among the rich, and money put to work in somebody's plan. */
export function FortunePanel({ fortune, purse, disabled = false, onStake, onPayBack }: {
  fortune: Fortune;
  /** Gold in the hero's own purse. */
  purse: number;
  disabled?: boolean;
  onStake: (venture: string, gold: number) => Promise<string>;
  onPayBack?: (debt: number) => Promise<string>;
}) {
  const [sums, setSums] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const { ventures } = fortune;
  const put = (key: string, sum: number) => act(() => onStake(key, sum));
  const act = async (what: () => Promise<string>) => {
    setBusy(true);
    setError("");
    try { setNote(await what()); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const rung = (one: RichPerson) => <li key={one.name}><span>{one.name.charAt(0).toUpperCase() + one.name.slice(1)}<small>{one.who}</small></span><b>{gold(one.worth)}</b></li>;
  const plan = (one: Venture, most: number, verb: string) => {
    const choices = stakes(purse, most);
    const sum = sums[one.key] ?? choices[Math.max(0, choices.length - 2)] ?? 0;
    return <li key={one.key}>
      <strong>{one.title}</strong>
      <p>“{one.pitch}”</p>
      <small>{one.who}, {one.role}. {one.risk}, {one.weeks} {one.weeks === 1 ? "week" : "weeks"}. {CHANCES[one.risk]}</small>
      {choices.length > 0 ? <span className="job-actions">
        <select aria-label={`Gold for ${one.title}`} value={sum} disabled={disabled || busy}
          onChange={(event) => setSums({ ...sums, [one.key]: Number(event.target.value) })}>
          {choices.map((choice) => <option key={choice} value={choice}>{gold(choice)}</option>)}
        </select>
        <button type="button" className="secondary" disabled={disabled || busy} aria-label={`${verb}: ${gold(sum)}, ${one.title}`}
          onClick={() => void put(one.key, sum)}>{verb}</button>
      </span> : <small>You need 10 gp to join.</small>}
    </li>;
  };
  return (
    <section className="rail-panel fortune-panel">
      <PanelTitle id="fortune" icon={<Gem size={16} aria-hidden="true" />}>Fortune</PanelTitle>
      <ol className="fortune-ladder" aria-label="The rich, and you">
        {[...fortune.above].reverse().map(rung)}
        <li className="you"><span>You<small>{fortune.rank === 1 ? "The richest in history" : `Number ${fortune.rank} on the list`}</small></span><b>{gold(fortune.worth)}</b></li>
        {fortune.below.map(rung)}
      </ol>
      <p className="panel-help">Coin, gems, trade goods, businesses, what lies in your bastion and money at work all count.{fortune.debt ? ` You owe ${gold(fortune.debt)}, and that's taken off.` : ""}</p>
      {fortune.debts && fortune.debts.length > 0 && <ul className="job-list" aria-label="What you owe">
        {fortune.debts.map((one) => <li key={one.id} className={one.late ? "taken late" : "taken"}>
          <strong>You owe {one.who} {gold(one.back)}</strong>
          <small>{one.what ? `Paid up front for ${one.what}: that will do as well. ` : ""}{one.late ? "You're late. " : ""}They come for it on day {one.due}.</small>
          {onPayBack && <button type="button" className="secondary" disabled={disabled || busy || !one.can} aria-label={`Pay ${one.who} back`}
            onClick={() => void act(() => onPayBack(one.id))}>Pay it back</button>}
        </li>)}
      </ul>}
      {ventures.running.length > 0 && <ul className="job-list" aria-label="Money at work">
        {ventures.running.map((one) => <li key={one.title} className="taken"><strong>{one.title}</strong>
          <small>{gold(one.stake)} with {one.who}. News around day {one.due}.</small></li>)}
      </ul>}
      {ventures.in_town && !ventures.full && <>
        <p className="panel-help">People with a plan and no money:</p>
        <ul className="job-list" aria-label="Ventures">
          {ventures.offers.map((one) => plan(one, ventures.most, "Put it in"))}
        </ul>
      </>}
      {ventures.in_town && ventures.cargo && ventures.cargo.length > 0 && <>
        <p className="panel-help">Cargo on your own boats:</p>
        <ul className="job-list" aria-label="Your own cargo">
          {ventures.cargo.map((one) => plan(one, one.most, "Load it"))}
        </ul>
      </>}
      {ventures.full && <p className="panel-help">Two of other people's ventures at a time. Others will come up when one is back.</p>}
      <p className="market-note" role="status">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
    </section>
  );
}
