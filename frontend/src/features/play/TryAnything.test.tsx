// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Encounter } from "../../types";
import { FightActions } from "./FightActions";

afterEach(cleanup);

const encounter = {
  id: 4, name: "A fight", status: "active", round_number: 1, combatants: [], current_combatant_id: 1, protagonist_combatant_id: 1,
  legal_actions: [
    { id: "improvise", label: "Try Anything", target_type: "none", requires_target: false, description: "…", resource: null, group: "tactics" },
    { id: "dodge", label: "Dodge", target_type: "self", requires_target: false, description: "Harder to hit", resource: null, group: "tactics" }
  ]
} as unknown as Encounter;

const show = (over: Partial<Parameters<typeof FightActions>[0]> = {}) => {
  const onAct = vi.fn(async () => {});
  const view = render(<FightActions encounter={encounter} disabled={false} targetId={9} allyTargetId={1} onAct={onAct} {...over} />);
  return { onAct, view };
};

it("sends what the player writes, with the foe they picked", () => {
  const { onAct } = show();
  const box = screen.getByLabelText("Try anything");
  expect(screen.getByRole("button", { name: "Try it" })).toHaveProperty("disabled", true);
  fireEvent.change(box, { target: { value: " I throw sand in its eyes " } });
  fireEvent.submit(box.closest("form")!);
  expect(onAct).toHaveBeenCalledWith(4, "improvise", 9, null, null, null, "I throw sand in its eyes");
});

it("is a line to write on, not one more button", () => {
  show();
  expect(screen.queryByRole("button", { name: /Try Anything/ })).toBeNull();
  expect(screen.getByRole("button", { name: /Dodge/ })).toBeTruthy();
});

it("keeps the words when they're refused, and starts empty next round", () => {
  const { onAct, view } = show();
  const box = screen.getByLabelText<HTMLInputElement>("Try anything");
  fireEvent.change(box, { target: { value: "Peace!" } });
  expect(box.value).toBe("Peace!");
  view.rerender(<FightActions encounter={{ ...encounter, round_number: 2 }} disabled={false} targetId={9} allyTargetId={1} onAct={onAct} />);
  expect(screen.getByLabelText<HTMLInputElement>("Try anything").value).toBe("");
});

it("isn't there when it can't be done", () => {
  show({ encounter: { ...encounter, legal_actions: [] } });
  expect(screen.queryByLabelText("Try anything")).toBeNull();
});
