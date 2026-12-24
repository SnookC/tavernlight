import { useEffect, useMemo, useState } from "react";
import type { Bench, BenchApi, BenchRequest } from "../../types";

const days = (count: number) => count === 1 ? "a day" : `${count} days`;
const gold = (count: number) => `${count} gp`;

/** What the party can make with its own hands, what is still on the bench, and lessons in a new trade. */
export function Workbench({ api, learning, onGo }: {
  api: BenchApi;
  /** Lessons rather than work. */
  learning: boolean;
  onGo: (request: BenchRequest) => void;
}) {
  const [bench, setBench] = useState<Bench | null>(null);
  const [error, setError] = useState("");
  const [item, setItem] = useState("");
  const [count, setCount] = useState(1);
  const [trade, setTrade] = useState("");
  const [weeks, setWeeks] = useState(1);
  useEffect(() => {
    let here = true;
    api.load().then((found) => { if (here) setBench(found); })
      .catch(() => { if (here) setError("Couldn't look at the workbench. Close this and try again."); });
    return () => { here = false; };
  }, [api]);
  const chosen = useMemo(() => bench?.can_make.find((one) => one.item === item) ?? bench?.can_make[0], [bench, item]);
  if (error) return <p className="dialog-copy" role="alert">{error}</p>;
  if (!bench) return <p className="dialog-copy">Looking at the workbench…</p>;

  if (learning) {
    const going = bench.learning;
    const lesson = going ? bench.lessons.find((one) => one.trade === going.trade) : bench.lessons.find((one) => one.trade === trade) ?? bench.lessons[0];
    if (!lesson) return <p className="dialog-copy">There's no trade left to learn.</p>;
    const left = going ? going.left : lesson.weeks;
    const most = Math.min(4, left);
    const taken = Math.min(weeks, most);
    return (<>
      <p className="dialog-copy">{bench.trades.length ? `You know: ${bench.trades.join(", ")}.` : "You know no trade yet."} A new one takes {left} {left === 1 ? "week" : "weeks"}{going ? " more" : ""}, at {gold(bench.a_week)} a week.</p>
      {going ? <p className="dialog-copy">You're learning: <strong>{going.name}</strong>.</p>
        : <label className="rest-dice-field wide-pick"><span>Trade</span>
          <select value={lesson.trade} onChange={(event) => setTrade(event.target.value)}>
            {bench.lessons.map((one) => <option key={one.trade} value={one.trade}>{one.name}: {one.does}</option>)}
          </select></label>}
      <label className="rest-dice-field"><span>Weeks</span>
        <select value={taken} onChange={(event) => setWeeks(Number(event.target.value))}>
          {Array.from({ length: most }, (_, index) => index + 1).map((value) => <option key={value} value={value}>{value}</option>)}
        </select></label>
      <button type="button" className="primary" onClick={() => onGo({ do: "learn", trade: lesson.trade, weeks: taken })}>
        Take lessons for {gold(taken * bench.a_week)}</button>
    </>);
  }

  if (bench.making) {
    const { item: what, left, count: many } = bench.making;
    return (<>
      <p className="dialog-copy">On the bench: <strong>{what}{many > 1 ? ` (${many})` : ""}</strong>, {days(left)} to go.</p>
      <button type="button" className="primary" onClick={() => onGo({ do: "go_on" })}>Work on it for {days(Math.min(28, left))}</button>
    </>);
  }
  const free = bench.lessons.filter((one) => one.free);
  return (<>
    {bench.to_pick > 0 && free.length > 0 && (
      <div className="trade-pick">
        <p className="dialog-copy">You learned {bench.to_pick === 1 ? "a trade" : `${bench.to_pick} trades`} before all this. Which?</p>
        <div>{free.map((one) => <button type="button" className="secondary" key={one.trade} title={one.does}
          onClick={() => { void api.pick(one.trade).then(setBench).catch(() => setError("That didn't work. Close this and try again.")); }}>{one.name}</button>)}</div>
      </div>
    )}
    {chosen ? (<>
      <label className="rest-dice-field wide-pick"><span>Make</span>
        <select value={chosen.item} onChange={(event) => { setItem(event.target.value); setCount(1); }}>
          {[false, true].map((scroll) => {
            const some = bench.can_make.filter((one) => one.scroll === scroll);
            return some.length > 0 && <optgroup key={String(scroll)} label={scroll ? "Spell scrolls" : "Gear and potions"}>
              {some.map((one) => <option key={one.item} value={one.item}>{one.item}{one.makes > 1 ? ` (${one.makes})` : ""}: {one.cost}, {days(one.days)}</option>)}
            </optgroup>;
          })}
        </select></label>
      <label className="rest-dice-field"><span>How many</span>
        <select value={count} onChange={(event) => setCount(Number(event.target.value))}>
          {[1, 2, 3, 4, 5, 10, 20].map((value) => <option key={value} value={value}>{value * chosen.makes}</option>)}
        </select></label>
      <p className="dialog-copy">Needed: {chosen.takes} ({chosen.who}). The material is half the price in the shops, and a day's work makes 10 gp worth. Big work goes on another time.</p>
      <button type="button" className="primary" disabled={!chosen.can}
        onClick={() => onGo({ do: "make", item: chosen.item, count })}>{chosen.can ? "Start making it" : "Not enough coin for the material"}</button>
    </>) : <p className="dialog-copy">Nobody here knows a trade that makes something. Learn one first: choose Learn a trade.</p>}
  </>);
}
