// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { FeatChoices } from "../../types";
import { LevelChoices } from "./FeatChoices";

afterEach(cleanup);

const hero = { id: 1, name: "Ash", role: "protagonist", resources_json: "{}" } as never;
const none: FeatChoices = { feats: [], origin: 0, skill_picks: 0, skills: [], expertise_picks: 0, expertise: [] };
const lucky = { key: "lucky", name: "Lucky", summary: "Luck points each day.", kind: "origin", abilities: [] };
const resilient = { key: "resilient", name: "Resilient", summary: "Proficiency on saves.", kind: "general", abilities: ["wisdom", "charisma"] };
const actor = { key: "actor", name: "Actor", summary: "Advantage while you pretend.", kind: "general", abilities: ["charisma"] };

test("nothing waiting shows nothing", () => {
  const { container } = render(<LevelChoices character={hero} onSpend={vi.fn()} onTakeFeat={vi.fn()} onPickSkill={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});

test("a new human hero picks an origin feat", async () => {
  const user = userEvent.setup();
  const onTakeFeat = vi.fn(async () => undefined);
  render(<LevelChoices character={hero} choices={{ ...none, origin: 1, feats: [lucky] }} onTakeFeat={onTakeFeat} />);
  await user.selectOptions(screen.getByRole("combobox", { name: "Ash's origin feat" }), "lucky");
  expect(screen.getByText("Luck points each day.")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Take this feat" }));
  expect(onTakeFeat).toHaveBeenCalledWith(1, "lucky", "");
});

test("a general feat asks which ability it raises, when there's a choice", async () => {
  const user = userEvent.setup();
  const onTakeFeat = vi.fn(async () => undefined);
  const waiting = { id: 1, name: "Ash", role: "protagonist", resources_json: JSON.stringify({ ability_increase_pending: 2 }) } as never;
  render(<LevelChoices character={waiting} choices={{ ...none, feats: [lucky, resilient, actor] }} onSpend={vi.fn()} onTakeFeat={onTakeFeat} />);
  const pick = screen.getByRole("combobox", { name: "Or take a feat" });
  await user.selectOptions(pick, "actor");
  expect(screen.getByText(/\+1 Charisma/)).toBeInTheDocument();
  await user.selectOptions(pick, "resilient");
  await user.selectOptions(screen.getByRole("combobox", { name: "Ability to raise" }), "charisma");
  await user.click(screen.getByRole("button", { name: "Take this feat" }));
  expect(onTakeFeat).toHaveBeenCalledWith(1, "resilient", "charisma");
});

test("skill picks and double proficiency are chosen one at a time", async () => {
  const user = userEvent.setup();
  const onPickSkill = vi.fn(async () => undefined);
  render(<LevelChoices character={hero} onPickSkill={onPickSkill}
    choices={{ ...none, skill_picks: 3, skills: ["Arcana", "Stealth"], expertise_picks: 1, expertise: ["Athletics"] }} />);
  expect(screen.getByText("Choose 3 skills")).toBeInTheDocument();
  await user.selectOptions(screen.getByRole("combobox", { name: "Skill for Ash" }), "Stealth");
  await user.click(screen.getByRole("button", { name: "Train in this skill" }));
  expect(onPickSkill).toHaveBeenCalledWith(1, "Stealth", false);
  await user.selectOptions(screen.getByRole("combobox", { name: "Double proficiency for Ash" }), "Athletics");
  await user.click(screen.getByRole("button", { name: "Double this skill" }));
  expect(onPickSkill).toHaveBeenLastCalledWith(1, "Athletics", true);
});
