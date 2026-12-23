// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { SubclassChoice, pathName, type PathOption } from "./SubclassChoice";

afterEach(cleanup);

const fighter: PathOption[] = [
  { key: "champion", name: "Champion", summary: "Improved Critical: you crit on a natural 19 or 20." },
  { key: "battle_master", name: "Battle Master", summary: "Superiority: four times per short rest, a weapon hit deals 1d8 more damage." }
];

test("a level three hero picks a path", async () => {
  const user = userEvent.setup();
  const onChoose = vi.fn(async () => undefined);
  render(<SubclassChoice name="Ash" options={fighter} onChoose={onChoose} />);
  expect(screen.getByText("Choose Ash's path")).toBeInTheDocument();
  expect(screen.getByText(/crit on a natural 19 or 20/)).toBeInTheDocument();
  const choose = screen.getByRole("button", { name: "Follow this path" });
  expect(choose).toBeDisabled();
  await user.click(screen.getByRole("radio", { name: /Battle Master/ }));
  await user.click(choose);
  expect(onChoose).toHaveBeenCalledWith("battle_master");
});

test("path names come from the list", () => {
  expect(pathName({ Fighter: fighter }, "Fighter", JSON.stringify({ subclass: "champion" }))).toBe("Champion");
  expect(pathName({ Fighter: fighter }, "Fighter", "{}")).toBe("");
  expect(pathName({}, "Fighter", "not json")).toBe("");
});

test("the path picker has no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<SubclassChoice name="Ash" options={fighter} onChoose={vi.fn()} />);
  expect((await axe(container)).violations).toEqual([]);
});

test("the Party sheet shows paths and asks a level three hero to choose", async () => {
  const { PartyPanel } = await import("./PlayScreen");
  const base = {
    campaign_id: 1, ancestry: "Human", backstory: "", strength: 16, dexterity: 12, constitution: 14,
    intelligence: 10, wisdom: 10, charisma: 10, max_hp: 28, current_hp: 28, armor_class: 16, speed: 30,
    skills_json: "[]", saves_json: "[]", spells_json: "[]", inventory_json: "[]", conditions_json: "[]"
  };
  const characters = [
    { ...base, id: 1, name: "Ash", role: "protagonist", character_class: "Fighter", level: 3, resources_json: "{}" },
    { ...base, id: 2, name: "Bryn", role: "companion", character_class: "Fighter", level: 3,
      resources_json: JSON.stringify({ subclass: "champion" }) }
  ];
  const onChoose = vi.fn(async () => undefined);
  render(<PartyPanel characters={characters as never} fallen={[]}
    onLoadSubclasses={() => Promise.resolve({ Fighter: fighter })} onChooseSubclass={onChoose} />);
  expect(await screen.findByText("Choose Ash's path")).toBeInTheDocument();
  expect(screen.getByText(/Level 3 Human Fighter \(Champion\)/)).toBeInTheDocument();
});
