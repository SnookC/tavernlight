import type { QuestMystery } from "../../types";

const SMALL = ["no", "one", "two", "three"];

/** Under a quest: what the hero has found out about it, and how much is still to be found. */
export function QuestClues({ mystery }: { mystery?: QuestMystery }) {
  if (!mystery) return null;
  const left = SMALL[mystery.left] ?? String(mystery.left);
  return (
    <div className="quest-clues">
      {mystery.clues.length > 0 && <ul aria-label={`Clues: ${mystery.title}`}>{mystery.clues.map((clue) => <li key={clue}>{clue}</li>)}</ul>}
      <small>{mystery.left > 0 ? `${left.charAt(0).toUpperCase() + left.slice(1)} ${mystery.clues.length ? "more " : ""}${mystery.left === 1 ? "clue" : "clues"} to find. Ask people, and look in likely places.`
        : "You know enough. Go and settle it."}</small>
    </div>
  );
}

/** Finished quests whose secret can be told now. */
export function TruthsTold({ mysteries }: { mysteries: QuestMystery[] }) {
  const told = mysteries.filter((one) => one.truth);
  return <>{told.map((one) => <details key={one.title} className="quest-truth">
    <summary>What was behind it: {one.title}</summary>
    <p>{one.truth}</p>
  </details>)}</>;
}
