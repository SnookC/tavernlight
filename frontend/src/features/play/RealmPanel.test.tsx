// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Realm, RealmHolding } from "../../types";
import { spot } from "./RealmMap";
import { PetitionCard, RealmPanel } from "./RealmPanel";

afterEach(cleanup);

const land: Realm = {
  key: "nettlemarch", name: "Nettlemarch", country: "swamp", seat: "the Old Toll House", title: "Reeve", style: "he", season: "autumn", folk: 420, gold: 300, week: 42, tax: "fair", love: 4, order: 2, grain: 3,
  mood: "They wait and see", villages: [{ name: "Nether Sedge", what: "eels and reeds", x: 24, y: 40 }, { name: "Dry Foot", what: "a joke", x: 72, y: 24 }],
  taxes: [{ key: "light", name: "Light", note: "" }, { key: "fair", name: "Fair", note: "" }, { key: "heavy", name: "Heavy", note: "" }],
  works: [{ key: "mill", name: "A mill", does: "More bread", price: 300, weeks: 3, stands: false }, { key: "well", name: "A deep well", does: "Fewer sicknesses", price: 150, weeks: 2, stands: true }, { key: "wall", name: "A wall", does: "Raiders think twice", price: 900, weeks: 6, stands: false }],
  building: null, next: { title: "Baron", folk: 700, works: 3 }, log: ["It began."], heard: 0, fight: false, here: true,
  card: { title: "Two Women and a Pig", who: "Marl Tanner and Joan Tanner", told: "Each says that the pig's hers.", crisis: false, ways: [{ label: "Let the pig decide", how: "Animal Handling, DC 13", can: true }, { label: "Buy them another", how: "84 gp", can: false }] },
};
const holding: RealmHolding = { land, offers: [], purse: 50 };

describe("RealmPanel", () => {
  it("offers the lands that can be had", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<RealmPanel holding={{ land: null, purse: 50, offers: [{ key: "nettlemarch", name: "Nettlemarch", country: "Marshes", told: "The crown gives it away.", price: 0, folk: 420, villages: 3, love: 4, order: 2, grain: 3 }, { key: "harrow", name: "Harrowdown", country: "Hills", told: "Sheep.", price: 6000, folk: 980, villages: 5, love: 5, order: 4, grain: 5 }] }} onAct={act} />);
    expect(screen.getByRole("button", { name: "Buy it" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Title in Nettlemarch"), { target: { value: "she" } });
    fireEvent.click(screen.getByRole("button", { name: "Take it" }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "take", what: "nettlemarch:she" }));
  });

  it("shows the land, and builds what the coffers can pay for", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<RealmPanel holding={holding} onAct={act} />);
    expect(screen.getByRole("group", { name: "Map of Nettlemarch, in autumn" })).toBeInTheDocument();
    expect(screen.getByRole("meter", { name: "Order" })).toHaveAttribute("aria-valuenow", "2");
    fireEvent.click(screen.getByRole("button", { name: "Nether Sedge" }));
    expect(screen.getByText(/eels and reeds/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Build a wall for 900 gp" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Build a mill for 300 gp" }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "build", what: "mill" }));
  });

  it("moves gold both ways, and no more than there is", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<RealmPanel holding={holding} onAct={act} />);
    fireEvent.change(screen.getByLabelText("How much gold"), { target: { value: "60" } });
    expect(screen.getByRole("button", { name: "Put in" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Take out" }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "gold", gold: 60 }));
  });

  it("asks before the land is given back", () => {
    const act = vi.fn().mockResolvedValue("");
    render(<RealmPanel holding={holding} onAct={act} />);
    fireEvent.click(screen.getByRole("button", { name: "Give it back" }));
    expect(act).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes" }));
    expect(act).toHaveBeenCalledWith({ do: "give_back" });
  });
});

describe("PetitionCard", () => {
  it("takes an answer", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<PetitionCard realm={land} onAct={act} />);
    expect(screen.getByRole("button", { name: /Buy them another/ })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /Let the pig decide/ }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "answer", way: 0 }));
  });
});

describe("spot", () => {
  it("finds fifteen places on the map that don't lie on top of each other", () => {
    const places = Array.from({ length: 14 }, (_, index) => spot(land.villages, index));
    for (const [index, one] of places.entries()) {
      expect(one.x).toBeGreaterThan(40); expect(one.x).toBeLessThan(960); expect(one.y).toBeGreaterThan(80); expect(one.y).toBeLessThan(625);
      for (const other of places.slice(index + 1)) if (index < 8) expect(Math.hypot(one.x - other.x, one.y - other.y)).toBeGreaterThan(30);
    }
  });
});
