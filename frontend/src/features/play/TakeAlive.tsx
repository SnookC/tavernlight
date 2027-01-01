import { useState } from "react";

/** One switch for the whole party: the last blow, if it's a melee one, knocks out instead of killing. */
/** A yes or no that holds for every fight, kept as soon as it's ticked. */
function FightChoice({ wanted, title, note, onChange }: { wanted: boolean; title: string; note: string; onChange: (on: boolean) => Promise<unknown> }) {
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
      <span>{title}</span>
      <small>{error || note}</small>
    </label>
  );
}

export function TakeAlive(props: { wanted: boolean; onChange: (on: boolean) => Promise<unknown> }) {
  return <FightChoice {...props} title="Take them alive" note="Your party's melee blows knock foes out instead of killing them. Arrows and most spells still kill." />;
}

export function PlayThemAll(props: { wanted: boolean; onChange: (on: boolean) => Promise<unknown> }) {
  return <FightChoice {...props} title="Play the whole party" note="Your companions' turns in a fight are yours too, with all that they can do. It starts with their next turn." />;
}
