// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { TownPlace, TownSheet } from "../../types";
import { TownPanel } from "./TownPanel";

afterEach(cleanup);

const place = (name: string, more: Partial<TownPlace> = {}): TownPlace => ({
  key: name.toLowerCase(), name, kind: "door", quarter: "", what: "", keeper: "", busy: false, shut: false, here: false, new: false, mine: false, trouble: "", notes: [], panel: "", opens: "", say: `I go to ${name}.`, ...more
});
const town = (more: Partial<TownSheet> = {}): TownSheet => ({
  name: "", size: "town", water: "river", seed: 4, hour: "evening", in_town: true, ...more,
  places: more.places ?? [
    place("Grand Bazaar", { kind: "market", here: true, what: "Bread, boots, rope and rumors." }),
    place("The Three Larks Inn", { kind: "inn", busy: true, keeper: "Agda Fennimore, who knows what everybody owes", new: true, panel: "evening", opens: "The evening here" }),
    place("The Spice Exchange", { mine: true, trouble: "there's a rumor that the cinnamon is poisoned", panel: "business", opens: "Your businesses" })
  ]
});

describe("TownPanel", () => {
  it("begins where you are, and goes where you point", () => {
    const onSay = vi.fn();
    render(<TownPanel town={town()} onSay={onSay} />);
    expect(screen.getByText("The town")).toBeInTheDocument();
    expect(screen.getByText("Bread, boots, rope and rumors.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Go there" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "The Three Larks Inn: busy now" }));
    expect(screen.getByText("Agda Fennimore, who knows what everybody owes.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Go there" }));
    expect(onSay).toHaveBeenCalledWith("I go to The Three Larks Inn.");
  });

  it("says where there's trouble, and leads to the panel that settles it", () => {
    render(<><div data-panel="business"><button type="button">Businesses</button></div><TownPanel town={town()} onSay={vi.fn()} /></>);
    fireEvent.click(screen.getByRole("button", { name: "The Spice Exchange: trouble, yours" }));
    expect(screen.getByText("There's a rumor that the cinnamon is poisoned.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Your businesses" })).toBeInTheDocument();
    // The evening's panel isn't there by day: then nothing leads to it.
    fireEvent.click(screen.getByRole("button", { name: "The Three Larks Inn: busy now" }));
    expect(screen.queryByRole("button", { name: "The evening here" })).toBeNull();
  });

  it("can be read as a list, and waits while the story is being told", () => {
    render(<TownPanel town={town({ in_town: false })} disabled onSay={vi.fn()} />);
    fireEvent.click(screen.getByText("All 3 by name"));
    const list = screen.getByRole("list");
    fireEvent.click(within(list).getByRole("button", { name: "The Spice Exchange (trouble)" }));
    expect(screen.getByRole("button", { name: "Go there" })).toBeDisabled();
    expect(screen.getByText(/out of town just now/)).toBeInTheDocument();
  });

  it("takes a name", async () => {
    const onName = vi.fn(async () => "This town is called Lantern Gate from now on.");
    render(<TownPanel town={town()} onSay={vi.fn()} onName={onName} />);
    fireEvent.click(screen.getByRole("button", { name: "Name this town" }));
    fireEvent.change(screen.getByRole("textbox", { name: "What this town is called" }), { target: { value: " Lantern Gate " } });
    fireEvent.click(screen.getByRole("button", { name: "That's its name" }));
    await waitFor(() => expect(onName).toHaveBeenCalledWith("Lantern Gate"));
    await waitFor(() => expect(screen.queryByRole("textbox")).toBeNull());
  });

  it("draws every kind of place, at every hour", () => {
    const kinds = ["inn", "market", "arms", "potions", "magic", "temple", "hall", "watch", "library", "bank", "theater", "pit", "stables", "harbor", "yard", "home", "lair", "gone", "door", "outside"];
    for (const hour of ["dawn", "morning", "evening", "night"]) for (const size of ["village", "town", "city"] as const) {
      render(<TownPanel town={town({ hour, size, places: kinds.map((kind) => place(`The ${kind}`, { kind, quarter: kind === "outside" ? "outside" : "", shut: hour === "night" })) })} onSay={vi.fn()} />);
      expect(document.querySelectorAll(".town-spot")).toHaveLength(kinds.length);
      cleanup();
    }
  });
});
