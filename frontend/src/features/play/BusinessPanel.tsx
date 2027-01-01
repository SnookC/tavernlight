import { Store } from "lucide-react";
import { useState } from "react";
import type { Holdings } from "../../types";
import { PanelTitle } from "../../components/PanelTitle";

export type BusinessAct = "buy" | "sell" | "mend" | "visit" | "rename";
const gold = (amount: number) => `${amount.toLocaleString("en-US")} gp`;

/** What the hero owns that earns by itself, and what else is for sale in town. */
export function BusinessPanel({ holdings, disabled = false, onAct }: {
  holdings: Holdings;
  disabled?: boolean;
  onAct: (what: BusinessAct, holding: string, name?: string) => Promise<string>;
}) {
  const [busy, setBusy] = useState(false);
  const [selling, setSelling] = useState("");
  const [naming, setNaming] = useState<{ key: string; name: string } | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const act = async (what: BusinessAct, key: string, name?: string) => {
    setBusy(true);
    setError("");
    setSelling("");
    try { setNote(await (name === undefined ? onAct(what, key) : onAct(what, key, name))); setNaming(null); } catch (reason: unknown) { setNote(""); setError(String((reason as Error)?.message ?? reason)); }
    setBusy(false);
  };
  const off = disabled || busy;
  const { owned, for_sale: sale } = holdings;
  const bad = owned.filter((one) => one.trouble); // what needs looking at comes first
  return (
    <section className="rail-panel business-panel">
      <PanelTitle id="business" icon={<Store size={16} aria-hidden="true" />}>Businesses</PanelTitle>
      {owned.length > 0 && <>
        <p className="panel-help">In an ordinary week they bring in {gold(holdings.weekly)}. A d20 for each says what kind of week it was.</p>
        {bad.length > 1 && <p className="business-all">There's trouble at {bad.length} of them. <button type="button" className="secondary" disabled={off} onClick={() => void act("mend", "")}>See to all of it for {gold(bad.reduce((sum, one) => sum + one.mend, 0))}</button></p>}
        <ul className="job-list" aria-label="Businesses you own">
          {[...bad, ...owned.filter((one) => !one.trouble)].map((one) => <li key={one.key} className={one.trouble ? "taken trouble" : "taken"}>
            <strong>{one.title}</strong> <b>{gold(one.weekly)} a week</b>
            {one.trouble ? <p>Trouble: {one.trouble}. Nothing comes in until it's settled.</p> : <small>{one.who} runs it. Worth {gold(one.price)}.</small>}
            <span className="job-actions">
              {one.trouble && <>
                <button type="button" className="secondary" disabled={off} aria-label={`See to it yourself: ${one.title}`}
                  title="It becomes a job: find out what's behind it" onClick={() => void act("visit", one.key)}>See to it yourself</button>
                <button type="button" className="link-button" disabled={off} aria-label={`Send ${gold(one.mend)}: ${one.title}`}
                  onClick={() => void act("mend", one.key)}>Send {gold(one.mend)}</button>
              </>}
              {selling === one.key
                ? <><button type="button" className="link-button" disabled={off} aria-label={`Yes, sell for ${gold(one.sells_for)}: ${one.title}`} onClick={() => void act("sell", one.key)}>Yes, sell for {gold(one.sells_for)}</button>
                  <button type="button" className="link-button" onClick={() => setSelling("")}>Keep it</button></>
                : <button type="button" className="link-button" disabled={off} aria-label={`Sell: ${one.title}`} onClick={() => setSelling(one.key)}>Sell</button>}
              {naming?.key !== one.key && <button type="button" className="link-button" disabled={off} aria-label={`Rename: ${one.title}`}
                onClick={() => setNaming({ key: one.key, name: one.title })}>Rename</button>}
            </span>
            {naming?.key === one.key && <form className="job-actions" onSubmit={(event) => { event.preventDefault(); void act("rename", one.key, naming.name.trim()); }}>
              <input aria-label={`New name for ${one.title}`} value={naming.name} maxLength={48} autoFocus onChange={(event) => setNaming({ key: one.key, name: event.target.value })} />
              <button type="submit" className="secondary" disabled={off || naming.name.trim().length < 3 || naming.name.trim() === one.title}>Hang up the sign</button>
              <button type="button" className="link-button" onClick={() => setNaming(null)}>Leave it</button>
            </form>}
          </li>)}
        </ul>
      </>}
      {sale.length > 0 ? <>
        <p className="panel-help">For sale. Each earns about a twentieth of its price every week, for as long as you own it.</p>
        <ul className="job-list" aria-label="Businesses for sale">
          {sale.map((one) => <li key={one.key}>
            <strong>{one.title}</strong> <b>{gold(one.price)}</b>
            <p>“{one.pitch}”</p>
            <small>{one.who}, {one.role}. About {gold(one.weekly)} a week.</small>
            <span className="job-actions">
              {one.can ? <button type="button" className="secondary" disabled={off} aria-label={`Buy it: ${one.title}, ${gold(one.price)}`}
                onClick={() => void act("buy", one.key)}>Buy it</button> : <small>Something to save up for</small>}
            </span>
          </li>)}
        </ul>
      </> : owned.length === 0 && <p className="panel-help">In town there are businesses for sale, from a fruit stall up.</p>}
      <p className="market-note" role="status">{note}</p>
      {error && <p className="error-text" role="alert">{error}</p>}
    </section>
  );
}
