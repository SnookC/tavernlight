// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { StorySpell } from "../../types";
import { MagicDialog, type Caster } from "./MagicDialog";

afterEach(cleanup);

const spell = (key: string, name: string, more: Partial<StorySpell> = {}): StorySpell => ({
  key, name, level: 1, text: `${name} does its work.`, tags: [], cost: "Level 1 slot · 2 left", ready: true, ritual: false, now: false, who: "self", choices: [], ...more
});
const mira: Caster = { id: 1, name: "Mira", hero: true, spells: [spell("knock", "Knock", { level: 2 }), spell("detect_magic", "Detect Magic", { ritual: true, ready: false, cost: "No spell slot left" })] };
const brin: Caster = { id: 2, name: "Brin", hero: false, spells: [
  spell("enhance_ability", "Enhance Ability", { now: true, who: "ally", choices: ["strength", "dexterity"] }), spell("sending", "Sending")
] };
const show = (more = {}) => {
  const props = { casters: [mira, brin], friends: [{ id: 1, name: "Mira" }, { id: 2, name: "Brin" }], atWork: [],
    onCast: vi.fn().mockResolvedValue("Brin casts Enhance Ability."), onSay: vi.fn(), onLetGo: vi.fn().mockResolvedValue(undefined), onClose: vi.fn(), ...more };
  render(<MagicDialog {...props} />);
  return props;
};

test("a spell for the story goes into the next move", async () => {
  const { onSay, onCast } = show();
  await userEvent.click(screen.getByRole("button", { name: "Cast Knock" }));
  expect(onSay).toHaveBeenCalledWith("I cast Knock ");
  expect(onCast).not.toHaveBeenCalled();
});

test("a ritual needs no slot", async () => {
  const { onSay } = show();
  expect(screen.getByRole("button", { name: "Cast Detect Magic" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Cast Detect Magic as a ritual" }));
  expect(onSay).toHaveBeenCalledWith("I cast Detect Magic as a ritual ");
});

test("a companion's spell is cast at once, on whom and how you choose", async () => {
  const { onCast, onSay } = show();
  await userEvent.selectOptions(screen.getByLabelText("Caster"), "2");
  await userEvent.selectOptions(screen.getByLabelText("Enhance Ability: on whom"), "1");
  await userEvent.selectOptions(screen.getByLabelText("Enhance Ability: which ability"), "dexterity");
  await userEvent.click(screen.getByRole("button", { name: "Cast Enhance Ability" }));
  expect(onCast).toHaveBeenCalledWith(2, { spell: "enhance_ability", target_id: 1, choice: "dexterity" });
  expect(await screen.findByRole("status")).toHaveTextContent("Brin casts Enhance Ability.");
  await userEvent.click(screen.getByRole("button", { name: "Cast Sending" }));
  expect(onSay).toHaveBeenCalledWith("Brin casts Sending ");
});

test("spells at work can be ended", async () => {
  const { onLetGo } = show({ atWork: [{ key: "fly", name: "Fly", caster: "Brin", caster_id: "2", on: "on Mira", ends: "for a few minutes", held: "yes" }] });
  expect(screen.getByRole("list", { name: "Magic at work" })).toHaveTextContent("Brin, on Mira, for a few minutes, held");
  await userEvent.click(screen.getByRole("button", { name: "End Fly" }));
  expect(onLetGo).toHaveBeenCalledWith(2, "fly");
});

test("the Magic window has no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<MagicDialog casters={[mira, brin]} friends={[{ id: 1, name: "Mira" }]} atWork={[]} onCast={vi.fn()} onSay={vi.fn()} onLetGo={vi.fn()} onClose={vi.fn()} />);
  expect((await axe(container)).violations).toEqual([]);
});
