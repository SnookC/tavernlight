import { describe, expect, it } from "vitest";
import type { RollResult, Turn } from "../../types";
import { initialPlayState, playReducer } from "./state";
import { revealedView } from "./reveal";

const roll: RollResult = {
  id: 20, pending_roll_id: 5, formula: "1d20+3", rolls: [7], modifier: 3, total: 10, dc: 20,
  outcome: "failure", reason: "Climb the wall"
};
const turn = (id: number, speaker: Turn["speaker"], content: string): Turn => ({
  id, campaign_id: 1, speaker, content, created_at: "2026-12-18T22:00:00Z"
});
const turns = [
  turn(1, "DM", "A guard blocks the alley."),
  turn(2, "Player", "Climb the wall."),
  turn(3, "Roll", "1d20+3 -> [7] +3 = 10 vs DC 20: failure"),
  turn(4, "DM", "You slip and fall.")
];

describe("revealedView", () => {
  const thrown = playReducer(
    { ...initialPlayState, draft: "You slip", rollResult: "Rolling..." },
    { type: "roll_result", text: "1d20+3 = 10 vs DC 20: failure", roll }
  );

  it("hides the result, the story and the saved turns while the dice are rolling", () => {
    const view = revealedView(thrown, turns);
    expect(view.rolling).toBe(true);
    expect(view.rollResult).toBe("Rolling...");
    expect(view.draft).toBe("");
    expect(view.turns.map((item) => item.id)).toEqual([1, 2]);
  });

  it("shows everything once that roll has landed", () => {
    const landed = playReducer(thrown, { type: "dice_landed", rollId: 20 });
    const view = revealedView(landed, turns);
    expect(view.rolling).toBe(false);
    expect(view.rollResult).toBe("1d20+3 = 10 vs DC 20: failure");
    expect(view.draft).toBe("You slip");
    expect(view.turns).toEqual(turns);
  });

  it("never hides anything when there is no new roll", () => {
    const view = revealedView({ ...initialPlayState, draft: "Hello" }, turns);
    expect(view.rolling).toBe(false);
    expect(view.turns).toEqual(turns);
    expect(view.draft).toBe("Hello");
  });

  it("keeps older turns visible if the player has acted since the last roll", () => {
    const later = [...turns, turn(5, "Player", "Talk to the guard.")];
    expect(revealedView(thrown, later).turns).toEqual(later);
  });
});
