// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { MarketDialog, type MarketView } from "./MarketDialog";

afterEach(cleanup);

const view = (purse_cp = 1400, open = true): MarketView => ({
  open, reason: open ? null : "The shops are shut for the night. Come back in the morning.",
  stock: [
    { item: "healing potion", price: "50 gp", price_cp: 5000, shelf: "Potions", bundle: 1 },
    { item: "rope", price: "1 gp", price_cp: 100, shelf: "Supplies", bundle: 1 },
    { item: "arrows", price: "1 gp", price_cp: 100, shelf: "Supplies", bundle: 20 },
    { item: "longsword", price: "15 gp", price_cp: 1500, shelf: "Weapons", bundle: 1 }
  ],
  heroes: [
    { id: 1, name: "Mira", purse: "14 gp", purse_cp, able: true, sellable: [{ item: "dagger", count: 2, each: "1 gp" }] },
    { id: 2, name: "Brin", purse: "3 gp", purse_cp: 300, able: true, sellable: [] }
  ]
});

test("buy from the market and see what it cost", async () => {
  const load = vi.fn().mockResolvedValueOnce(view()).mockResolvedValue(view(1300));
  const onBuy = vi.fn().mockResolvedValue("Mira buys rope for 1 gp. Purse: 13 gp.");
  render(<MarketDialog load={load} onBuy={onBuy} onSell={vi.fn()} onClose={vi.fn()} />);
  expect(await screen.findByText("Mira's purse: 14 gp")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Buy healing potion, 50 gp" })).toBeDisabled();
  expect(screen.getByText("arrows (20)")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Buy rope, 1 gp" }));
  expect(onBuy).toHaveBeenCalledWith(1, "rope", 1);
  expect(await screen.findByRole("status")).toHaveTextContent("Mira buys rope for 1 gp.");
  await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
});

test("shelves narrow the list and the shopper can change", async () => {
  render(<MarketDialog load={vi.fn().mockResolvedValue(view())} onBuy={vi.fn()} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  await userEvent.selectOptions(screen.getByLabelText("Shelf"), "Weapons");
  expect(screen.queryByText("rope")).not.toBeInTheDocument();
  expect(screen.getByText("longsword")).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("Shopping for"), "2");
  expect(screen.getByText("Brin's purse: 3 gp")).toBeInTheDocument();
});

test("sell what the market will take", async () => {
  const onSell = vi.fn().mockResolvedValue("Mira sells dagger for 1 gp. Purse: 15 gp.");
  render(<MarketDialog load={vi.fn().mockResolvedValue(view())} onBuy={vi.fn()} onSell={onSell} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  await userEvent.click(screen.getByRole("button", { name: "Sell" }));
  await userEvent.click(screen.getByRole("button", { name: "Sell one dagger for 1 gp" }));
  expect(onSell).toHaveBeenCalledWith(1, "dagger", 1);
  expect(screen.getByText(/magic items included/)).toBeInTheDocument();
});

test("an inn rents rooms and buys nothing", async () => {
  const inn: MarketView = { ...view(), place: "The Stonehill Inn", buys: false,
    stock: [{ item: "a room at the inn", price: "5 sp", price_cp: 50, shelf: "Services", bundle: 1, available: true }] };
  render(<MarketDialog load={vi.fn().mockResolvedValue(inn)} onBuy={vi.fn()} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  expect(screen.getByText("The Stonehill Inn")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Inn" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Buy a room at the inn, 5 sp" })).toBeEnabled();
  expect(screen.queryByRole("button", { name: "Sell" })).not.toBeInTheDocument();
  expect(screen.queryByLabelText("Shelf")).not.toBeInTheDocument();
});

test("a smithy offers only the shelves it has", async () => {
  const smithy: MarketView = { ...view(), place: "Harl's Smithy", buys: true, stock: view().stock.filter((entry) => entry.shelf !== "Potions") };
  render(<MarketDialog load={vi.fn().mockResolvedValue(smithy)} onBuy={vi.fn()} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByText("Harl's Smithy");
  expect([...(screen.getByLabelText("Shelf") as HTMLSelectElement).options].map((option) => option.value)).toEqual(["All", "Supplies", "Weapons"]);
});

test("every shelf the game has can be picked", async () => {
  const shelves = ["Supplies", "Gear", "Packs", "Tools", "Weapons", "Armour", "Stables"];
  const everything: MarketView = { ...view(), stock: shelves.map((shelf) => ({ item: `a ${shelf}`, price: "1 gp", price_cp: 100, shelf, bundle: 1 })) };
  render(<MarketDialog load={vi.fn().mockResolvedValue(everything)} onBuy={vi.fn()} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByLabelText("Shelf");
  expect([...(screen.getByLabelText("Shelf") as HTMLSelectElement).options].map((option) => option.value)).toEqual(["All", ...shelves]);
});

test("a shut market says why and sells nothing", async () => {
  render(<MarketDialog load={vi.fn().mockResolvedValue(view(1400, false))} onBuy={vi.fn()} onSell={vi.fn()} onClose={vi.fn()} />);
  expect(await screen.findByText(/shut for the night/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Buy rope, 1 gp" })).toBeDisabled();
});

test("the market has no automated accessibility problems", async () => {
  const { axe } = await import("vitest-axe");
  const { container } = render(<MarketDialog load={vi.fn().mockResolvedValue(view())} onBuy={vi.fn()} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  expect((await axe(container)).violations).toEqual([]);
});

test("selling what a hero is wearing or wielding asks twice", async () => {
  const onSell = vi.fn().mockResolvedValue("Mira sells dagger for 1 gp.");
  const inUse = view();
  inUse.heroes[0]!.sellable = [{ item: "dagger", count: 2, each: "1 gp", in_use: true }];
  render(<MarketDialog load={vi.fn().mockResolvedValue(inUse)} onBuy={vi.fn()} onSell={onSell} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  await userEvent.click(screen.getByRole("button", { name: "Sell" }));
  await userEvent.click(screen.getByRole("button", { name: "Sell one dagger for 1 gp" }));
  expect(onSell).not.toHaveBeenCalled();
  expect(screen.getByText(/Mira is using this/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Yes, sell one dagger for 1 gp" }));
  expect(onSell).toHaveBeenCalledWith(1, "dagger", 1);
});

test("gear the shopper isn't trained for is marked and asks twice", async () => {
  const monk = view(2000);
  monk.heroes[0] = { ...monk.heroes[0]!, untrained: ["longsword"] };
  const onBuy = vi.fn().mockResolvedValue("Mira buys longsword for 15 gp.");
  render(<MarketDialog load={vi.fn().mockResolvedValue(monk)} onBuy={onBuy} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  expect(screen.getByText("Not trained")).toBeInTheDocument();
  const first = screen.getByRole("button", { name: /Buy longsword, 15 gp/ });
  await userEvent.click(first);
  expect(onBuy).not.toHaveBeenCalled();
  expect(screen.getByText(/Mira isn't trained for this/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /Yes, buy longsword/ }));
  expect(onBuy).toHaveBeenCalledWith(1, "longsword", 1);
});

test("trade goods are bought by the lot, with word of prices elsewhere", async () => {
  const bazaar: MarketView = { ...view(20000), place: "The Grand Bazaar", buys: true,
    stock: [...view().stock, { item: "bag of ginger", price: "8 gp", price_cp: 800, shelf: "Trade goods", bundle: 1, available: true }],
    notes: { "bag of ginger": "cheap here this week, they have 4" },
    road: ["Neverwinter Market: ginger is dear there, 11 gp"] };
  const onBuy = vi.fn().mockResolvedValue("Mira buys bag of ginger (3) for 24 gp.");
  render(<MarketDialog load={vi.fn().mockResolvedValue(bazaar)} onBuy={onBuy} onSell={vi.fn()} onClose={vi.fn()} />);
  await screen.findByText("The Grand Bazaar");
  await userEvent.selectOptions(screen.getByLabelText("Shelf"), "Trade goods");
  expect(screen.getByText(/cheap here this week, they have 4/)).toBeInTheDocument();
  expect(screen.getByText(/ginger is dear there/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("How many"), "3");
  await userEvent.click(screen.getByRole("button", { name: "Buy 3 bag of ginger, 8 gp each" }));
  expect(onBuy).toHaveBeenCalledWith(1, "bag of ginger", 3);
});

test("selling several stops at what the hero has", async () => {
  const onSell = vi.fn().mockResolvedValue("Mira sells dagger (2) for 2 gp.");
  render(<MarketDialog load={vi.fn().mockResolvedValue(view())} onBuy={vi.fn()} onSell={onSell} onClose={vi.fn()} />);
  await screen.findByText("Mira's purse: 14 gp");
  await userEvent.click(screen.getByRole("button", { name: "Sell" }));
  await userEvent.selectOptions(screen.getByLabelText("How many"), "10");
  await userEvent.click(screen.getByRole("button", { name: "Sell 2 dagger for 1 gp each" }));
  expect(onSell).toHaveBeenCalledWith(1, "dagger", 2);
});

test("a temple casts spells for coin", async () => {
  const temple: MarketView = { ...view(30000), stock: [...view().stock,
    { item: "Lesser Restoration", price: "200 gp", price_cp: 20000, shelf: "Spells cast for you", bundle: 1, available: true }],
    notes: { "Lesser Restoration": "Ends blindness, deafness, paralysis or poison." } };
  const onBuy = vi.fn().mockResolvedValue("Mira is no longer poisoned.");
  render(<MarketDialog load={vi.fn().mockResolvedValue(temple)} onBuy={onBuy} onSell={vi.fn()} onClose={vi.fn()} />);
  await userEvent.selectOptions(await screen.findByLabelText("Shelf"), "Spells cast for you");
  expect(screen.getByText(/The temple casts these for coin/)).toBeInTheDocument();
  expect(screen.getByText(/Ends blindness/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("How many"), "5");
  const cast = screen.getByRole("button", { name: "Buy Lesser Restoration, 200 gp" });
  expect(cast).toHaveTextContent("Have it cast");
  await userEvent.click(cast);
  expect(onBuy).toHaveBeenCalledWith(1, "Lesser Restoration", 1);
});
