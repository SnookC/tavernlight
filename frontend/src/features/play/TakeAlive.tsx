import { useState } from "react";

/** One switch for the whole party: the last blow, if it's a melee one, knocks out instead of killing. */
export function TakeAlive({ wanted, onChange }: { wanted: boolean; onChange: (on: boolean) => Promise<unknown> }) {
  const [on, setOn] = useState(wanted);
  const [error, setError] = useState("");
  const change = async (next: boolean) => {
    setOn(next);
    setError("");
    try { await onChange(next); } catch { setOn(!next); setError("That didn't get through. Try again."); }
  };
  return (
    <label className="take-alive">
      <input type="checkbox" checked={on} onChange={(event) => void change(event.target.checked)} />
      <span>Take them alive</span>
      <small>{error || "Your party's melee blows knock foes out instead of killing them. Arrows and most spells still kill."}</small>
    </label>
  );
}
