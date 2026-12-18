import type { Turn } from "../../types";
import type { PlayState } from "./state";

export type RevealedView = { rolling: boolean; rollResult: string; draft: string; turns: Turn[] };

/** True while a new roll's 3D dice are still tumbling. */
export function diceStillRolling(state: PlayState): boolean {
  return state.lastRoll !== null && state.landedRollId !== state.lastRoll.id;
}

/**
 * What the player may see right now. While the dice tumble, the outcome, the GM's
 * story about it and the saved roll turns stay hidden so nothing spoils the throw.
 */
export function revealedView(state: PlayState, turns: Turn[]): RevealedView {
  if (!diceStillRolling(state)) {
    return { rolling: false, rollResult: state.rollResult, draft: state.draft, turns };
  }
  return { rolling: true, rollResult: "Rolling...", draft: "", turns: turnsBeforeLatestRoll(turns) };
}

function turnsBeforeLatestRoll(turns: Turn[]): Turn[] {
  for (let index = turns.length - 1; index >= 0; index -= 1) {
    const speaker = turns[index]?.speaker;
    if (speaker === "Player") return turns;
    if (speaker === "Roll") return turns.slice(0, index);
  }
  return turns;
}
