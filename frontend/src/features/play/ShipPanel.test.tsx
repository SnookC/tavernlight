// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Ship, ShipYard } from "../../types";
import { ShipPanel, VoyageCard } from "./ShipPanel";

afterEach(cleanup);

const yard: ShipYard = {
  owned: false, gold: 12000, say: "",
  for_sale: [
    { key: "keelboat", name: "keelboat", price: 3000, miles: 24, crew: 3, wages: 6, tons: 0.5, hp: 100, guns: 0, pitch: "Flat, slow and faithful." },
    { key: "warship", name: "warship", price: 25000, miles: 60, crew: 60, wages: 120, tons: 200, hp: 500, guns: 4, pitch: "Four ballistas and a ram." }]
};
const ship: Ship = {
  owned: true, name: "the Second Thoughts", hull: "sailing ship", key: "sailing_ship", hp: 260, max_hp: 300, crew: 6, mood: "is content", mate: "Big Ansa", about: "first mate, sings the orders", hands: 20,
  wages: 40, tons: 100, load: 5, worth: 4333, gold: 9000, here: true, port: "home", place: "the harbour, Riverbend", miles: 48, say: "",
  cargo: [{ good: "wine", name: "wine in barrels", tons: 5, paid: 2000 }],
  ports: [
    { key: "home", name: "The harbour, Riverbend", x: 9, y: 38, been: true, miles: 0, days: 0, cheap: [], dear: [], talk: "Home.", look: "" },
    { key: "gullhaven", name: "Gullhaven", x: 27, y: 47, been: false, miles: 180, days: 4, cheap: ["salt"], dear: ["wine in barrels"], talk: "They salt everything here.", look: "Grey roofs." }],
  repair: { points: 40, gold: 800, days: 4 }, leave: 120,
  goods: [{ key: "salt", name: "salt", each: 40, book: 50, stock: 200, wanted: 0 }, { key: "wine", name: "wine in barrels", each: 210, book: 200, stock: 40, wanted: 60 }],
  voyage: null
};

it("sells ships in a harbour, to those who can pay", async () => {
  const act = vi.fn(async () => "Yours.");
  render(<ShipPanel ship={yard} onAct={act} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: "Look at the ships" }));
  fireEvent.change(screen.getByLabelText("What will you call her?"), { target: { value: "Patience" } });
  expect(screen.getByRole("button", { name: "Buy the warship for 25,000 gp" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Buy the keelboat for 3,000 gp" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "buy", what: "keelboat", name: "Patience" }));
});

it("shows the way to a harbour", () => {
  const say = vi.fn();
  render(<ShipPanel ship={{ ...yard, for_sale: [], say: "I go to the harbour." }} onAct={async () => ""} onSay={say} />);
  fireEvent.click(screen.getByRole("button", { name: "Go to the harbour" }));
  expect(say).toHaveBeenCalledWith("I go to the harbour.");
});

it("picks a port on the chart, and sails", async () => {
  const act = vi.fn(async () => "Off.");
  render(<ShipPanel ship={ship} onAct={act} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: "Go aboard" }));
  fireEvent.click(screen.getByRole("button", { name: "Gullhaven, 180 miles" }));
  expect(screen.getByText(/They'd give a lot for:/).closest("p")).toHaveTextContent("wine in barrels");
  fireEvent.click(screen.getByRole("button", { name: "Set sail for Gullhaven" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "sail", what: "gullhaven" }));
});

it("loads by the ton and is charged by the half", async () => {
  const act = vi.fn(async () => "Loaded.");
  render(<ShipPanel ship={ship} onAct={act} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: "Go aboard" }));
  fireEvent.click(screen.getByRole("tab", { name: "Cargo" }));
  const row = screen.getByRole("row", { name: /^salt/ });
  expect(within(row).getByText("cheap here")).toBeInTheDocument();
  fireEvent.change(within(row).getByRole("spinbutton"), { target: { value: "10" } });
  fireEvent.click(within(row).getByRole("button", { name: "Load salt" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "load", what: "salt", count: 20 }));
  fireEvent.click(screen.getByRole("button", { name: /Sell what they'll take: about 2,100 gp for what cost you 2,000 gp/ }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "unload" }));
});

it("asks before the ship is sold", async () => {
  const act = vi.fn(async () => "Sold.");
  render(<ShipPanel ship={{ ...ship, cargo: [] }} onAct={act} onSay={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: "Go aboard" }));
  fireEvent.click(screen.getByRole("tab", { name: "The ship" }));
  fireEvent.click(screen.getByRole("button", { name: "Sell her for 4,333 gp" }));
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Yes, sell her" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "sell" }));
});

it("sails on, or decides", async () => {
  const act = vi.fn(async () => "");
  const voyage = { from: "home", to: "gullhaven", from_name: "home", to_name: "Gullhaven", miles: 180, left: 90, days: 2, log: ["2 days of good wind."], fought: false, event: null };
  const { rerender } = render(<VoyageCard ship={{ ...ship, here: false, voyage }} onAct={act} />);
  fireEvent.click(screen.getByRole("button", { name: "Sail on" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "on" }));
  rerender(<VoyageCard ship={{ ...ship, here: false, voyage: { ...voyage, event: { title: "White Water", told: "“White water ahead!”", choices: [{ label: "Thread her through", how: "Nature, DC 15" }, { label: "Go about", how: "" }] } } }} onAct={act} />);
  expect(screen.queryByRole("button", { name: "Sail on" })).not.toBeInTheDocument();
  fireEvent.click(await screen.findByRole("button", { name: "Go about" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "choose", way: 1 }));
});
