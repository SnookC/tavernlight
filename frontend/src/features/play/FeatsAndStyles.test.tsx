// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { PartyPanel } from "./PlayScreen";

afterEach(cleanup);

const base = {
  campaign_id: 1, ancestry: "Human", backstory: "", strength: 16, dexterity: 12, constitution: 14,
  intelligence: 10, wisdom: 10, charisma: 10, max_hp: 28, current_hp: 28, armor_class: 16, speed: 30,
  skills_json: "[]", saves_json: "[]", spells_json: "[]", inventory_json: "[]", conditions_json: "[]",
  role: "protagonist", name: "Ash"
};
const feats = [
  { key: "tough", name: "Tough", summary: "+2 maximum HP for every level you have, now and later." },
  { key: "alert", name: "Alert", summary: "+5 to initiative: you act sooner in fights." }
];
const styles = [
  { key: "defense", name: "Defense", summary: "+1 AC in fights." },
  { key: "dueling", name: "Dueling", summary: "+2 damage with your weapon hits." }
];

test("a waiting ability increase can become a feat", async () => {
  const user = userEvent.setup();
  const onTakeFeat = vi.fn(async () => undefined);
  const hero = { ...base, id: 1, character_class: "Wizard", level: 4,
    resources_json: JSON.stringify({ ability_increase_pending: 2 }) };
  render(<PartyPanel characters={[hero] as never} fallen={[]} onSpendAbilityIncrease={vi.fn(async () => undefined)}
    onLoadFeats={() => Promise.resolve(feats)} onTakeFeat={onTakeFeat} />);
  const pick = await screen.findByRole("combobox", { name: "Or take a feat" });
  await user.selectOptions(pick, "alert");
  expect(screen.getByText(/act sooner in fights/)).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Take this feat" }));
  expect(onTakeFeat).toHaveBeenCalledWith(1, "alert");
});

test("a fighter without a style is asked to choose one", async () => {
  const user = userEvent.setup();
  const onChooseStyle = vi.fn(async () => undefined);
  const hero = { ...base, id: 1, character_class: "Fighter", level: 1, resources_json: "{}" };
  render(<PartyPanel characters={[hero] as never} fallen={[]}
    onLoadStyles={() => Promise.resolve(styles)} onChooseStyle={onChooseStyle} />);
  expect(await screen.findByText("Choose Ash's fighting style")).toBeInTheDocument();
  await user.click(screen.getByRole("radio", { name: /Dueling/ }));
  await user.click(screen.getByRole("button", { name: "Use this style" }));
  expect(onChooseStyle).toHaveBeenCalledWith(1, "dueling");
});

test("paladins wait until level 2 for a style, and a chosen style is shown", async () => {
  const early = { ...base, id: 1, character_class: "Paladin", level: 1, resources_json: "{}" };
  const { unmount } = render(<PartyPanel characters={[early] as never} fallen={[]}
    onLoadStyles={() => Promise.resolve(styles)} onChooseStyle={vi.fn()} />);
  await screen.findByText(/Level 1 Human Paladin/);
  expect(screen.queryByText(/fighting style/)).toBeNull();
  unmount();
  const styled = { ...base, id: 1, character_class: "Fighter", level: 2,
    resources_json: JSON.stringify({ fighting_style: "defense" }) };
  render(<PartyPanel characters={[styled] as never} fallen={[]}
    onLoadStyles={() => Promise.resolve(styles)} onChooseStyle={vi.fn()} />);
  expect(await screen.findByText(/Defense style/)).toBeInTheDocument();
});

test("a hero card lists the hero's features", async () => {
  const user = userEvent.setup();
  const hero = { ...base, id: 5, character_class: "Fighter", level: 3, resources_json: "{}" };
  render(<PartyPanel characters={[hero] as never} fallen={[]} onSpendAbilityIncrease={vi.fn(async () => undefined)}
    features={{ "5": ["Second Wind (1 left)", "Longsword mastery (Sap): disadvantage on the foe's next attack"] }} />);
  await user.click(screen.getByText("Features"));
  expect(screen.getByRole("list", { name: "Ash's features" })).toHaveTextContent("Longsword mastery (Sap)");
});

test("companions take orders; the hero doesn't", async () => {
  const user = userEvent.setup();
  const onSetOrders = vi.fn(async () => undefined);
  const hero = { ...base, id: 1, character_class: "Rogue", level: 1, resources_json: "{}" };
  const mara = { ...base, id: 2, name: "Mara", role: "companion", character_class: "Cleric", level: 1,
    resources_json: JSON.stringify({ orders: "hold_magic" }) };
  render(<PartyPanel characters={[hero, mara] as never} fallen={[]} onSetOrders={onSetOrders} />);
  expect(screen.queryByRole("combobox", { name: "Orders for Ash" })).toBeNull();
  const orders = screen.getByRole("combobox", { name: "Orders for Mara" });
  expect(orders).toHaveValue("hold_magic");
  await user.selectOptions(orders, "all_out");
  expect(onSetOrders).toHaveBeenCalledWith(2, "all_out");
});
