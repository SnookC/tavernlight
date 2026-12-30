// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { MagicItems, type MagicCard } from "./MagicItems";

afterEach(cleanup);

const card = (over: Partial<MagicCard> = {}): MagicCard => ({
  attuned: ["ring of protection"], most: 3, boosted: {}, working: [], temp_hp: 0,
  items: {
    "ring of protection": { note: "Rare, needs attunement: +1 AC and +1 to every saving throw.", rarity: "rare", kind: "ring", attuned: true, barred: "" },
    "cloak of protection": { note: "Uncommon, needs attunement: +1 AC.", rarity: "uncommon", kind: "wondrous", attuned: false, barred: "" },
    "wand of fireballs": { note: "Rare: casts Fireball.", rarity: "rare", kind: "wand", attuned: false, barred: "Only a spellcaster can attune to it.", charges: 5, most_charges: 7 },
    "potion of heroism": { note: "Rare: 10 temporary HP.", rarity: "rare", kind: "potion", use: "drink" },
    "tome of clear thought": { note: "Very rare: six days of study.", rarity: "very rare", kind: "book", use: "study" }
  },
  ...over
});

test("shows how many items the hero is attuned to, and lets them attune or let go", async () => {
  const onAttune = vi.fn();
  render(<MagicItems name="Mira" card={card()} inFight={false} onAttune={onAttune} onUse={vi.fn()} />);
  expect(screen.getByText("Magic items (5)")).toBeInTheDocument();
  expect(screen.getByText("Attuned to 1 of 3")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Attune to cloak of protection" }));
  expect(onAttune).toHaveBeenCalledWith("cloak of protection", true);
  const letGo = screen.getByRole("button", { name: "End attunement to ring of protection" });
  await waitFor(() => expect(letGo).toBeEnabled());
  fireEvent.click(letGo);
  expect(onAttune).toHaveBeenCalledWith("ring of protection", false);
});

test("an item that won't answer to this hero says why instead of offering a button", () => {
  render(<MagicItems name="Mira" card={card()} inFight={false} onAttune={vi.fn()} onUse={vi.fn()} />);
  const wand = screen.getByText("Wand of fireballs").closest("li")!;
  expect(wand).toHaveTextContent("Only a spellcaster can attune to it.");
  expect(wand).toHaveTextContent("5 of 7 charges");
  expect(within(wand).queryByRole("button")).toBeNull();
});

test("a full hand of three offers no fourth", () => {
  const full = card({ attuned: ["a", "b", "c"] });
  render(<MagicItems name="Mira" card={full} inFight={false} onAttune={vi.fn()} onUse={vi.fn()} />);
  expect(screen.getByRole("button", { name: "Attune to cloak of protection" })).toBeDisabled();
});

test("cards are counted before they're drawn, and a bean is planted at once", async () => {
  const onUse = vi.fn();
  const odd = card({ items: {
    "mysterious deck": { note: "Legendary: draw a card.", rarity: "legendary", kind: "wondrous", use: "Draw a card",
      choices: [{ key: "1", label: "One card" }, { key: "2", label: "Two cards" }], ask: "Say how many first" },
    "bag of beans": { note: "Rare: plant one.", rarity: "rare", kind: "wondrous", use: "Plant a bean", charges: 8, most_charges: 8 },
  } });
  render(<MagicItems name="Mira" card={odd} inFight={false} onAttune={vi.fn()} onUse={onUse} />);
  fireEvent.click(screen.getByRole("button", { name: "Draw a card: mysterious deck" }));
  expect(onUse).not.toHaveBeenCalled();
  expect(screen.getByText("Say how many first.")).toBeInTheDocument();
  fireEvent.change(screen.getByRole("combobox", { name: "Draw a card: mysterious deck" }), { target: { value: "2" } });
  fireEvent.click(screen.getByRole("button", { name: "Yes: Draw a card, mysterious deck" }));
  expect(onUse).toHaveBeenCalledWith("mysterious deck", "2");
  const bean = screen.getByRole("button", { name: "Plant a bean: bag of beans" });
  await waitFor(() => expect(bean).toBeEnabled());
  fireEvent.click(bean);
  expect(onUse).toHaveBeenLastCalledWith("bag of beans");
});

test("a curse is told, and there is no letting go", () => {
  const bound = card({ items: { "berserker axe": { note: "Rare.", rarity: "rare", kind: "weapon", attuned: true, barred: "", curse: "you go berserk" } } });
  render(<MagicItems name="Mira" card={bound} inFight={false} onAttune={vi.fn()} onUse={vi.fn()} />);
  expect(screen.getByText(/Cursed: you go berserk/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /End attunement/ })).toBeNull();
});

test("potions are drunk at once; six days with a book are asked about first", async () => {
  const onUse = vi.fn();
  render(<MagicItems name="Mira" card={card()} inFight={false} onAttune={vi.fn()} onUse={onUse} />);
  fireEvent.click(screen.getByRole("button", { name: "Drink potion of heroism" }));
  expect(onUse).toHaveBeenCalledWith("potion of heroism");
  const study = screen.getByRole("button", { name: "Study tome of clear thought" });
  await waitFor(() => expect(study).toBeEnabled());
  fireEvent.click(study);
  expect(onUse).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "Yes, spend six days with tome of clear thought" }));
  expect(onUse).toHaveBeenLastCalledWith("tome of clear thought");
});

test("in a fight the buttons wait, and what is working is always shown", () => {
  const busy = card({ working: [{ name: "potion of hill giant strength", note: "your Strength is 21 for an hour" }], temp_hp: 6 });
  render(<MagicItems name="Mira" card={busy} inFight onAttune={vi.fn()} onUse={vi.fn()} />);
  expect(screen.getByRole("button", { name: "Attune to cloak of protection" })).toBeDisabled();
  expect(screen.getByText(/Potion of hill giant strength/)).toBeInTheDocument();
  expect(screen.getByText(/6 temporary hit points/)).toBeInTheDocument();
});

test("a hero with no magic has no panel", () => {
  const { container } = render(<MagicItems name="Mira" card={card({ items: {}, attuned: [] })} inFight={false} onAttune={vi.fn()} onUse={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});
