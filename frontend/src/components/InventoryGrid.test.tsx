// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { InventoryGrid } from "./InventoryGrid";

describe("InventoryGrid", () => {
  afterEach(cleanup);

  test("shows one icon per item with stack badges", () => {
    render(<InventoryGrid entries={["longsword", "healing potion (3)", "25 gp"]} />);
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((button) => button.getAttribute("aria-label"))).toEqual([
      "Gold pieces: 25", "Longsword", "Healing potion: 3"
    ]);
    expect(screen.getByText("×3")).toBeInTheDocument();
    expect(screen.getByText("25")).toBeInTheDocument();
  });

  test("hovering an icon tells you what it is and how many", () => {
    render(<InventoryGrid entries={["healing potion (3)", "25 gp"]} />);
    fireEvent.mouseEnter(screen.getByRole("button", { name: "Healing potion: 3" }));
    const tip = screen.getByRole("tooltip");
    expect(tip).toHaveTextContent("Healing potion");
    expect(tip).toHaveTextContent("You have 3");
    expect(tip).toHaveTextContent("2d4 + 2 hit points");
    fireEvent.mouseLeave(screen.getByRole("button", { name: "Healing potion: 3" }));
    expect(screen.queryByRole("tooltip")).toBeNull();

    fireEvent.mouseEnter(screen.getByRole("button", { name: "Gold pieces: 25" }));
    expect(screen.getByRole("tooltip")).toHaveTextContent("25 gold");
  });

  test("tapping shows the details and tapping again hides them", () => {
    render(<InventoryGrid entries={["rope"]} />);
    const rope = screen.getByRole("button", { name: "Rope" });
    fireEvent.click(rope);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Rope");
    expect(screen.getByRole("tooltip")).not.toHaveTextContent("You have");
    fireEvent.click(rope);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  test("keyboard focus shows the details too", () => {
    render(<InventoryGrid entries={["torch"]} />);
    fireEvent.focus(screen.getByRole("button", { name: "Torch" }));
    expect(screen.getByRole("tooltip")).toHaveTextContent("Torch");
  });

  test("an empty bag says so", () => {
    render(<InventoryGrid entries={[]} />);
    expect(screen.getByText("No inventory listed.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  test("a touch tap (hover then click) leaves the details open", () => {
    render(<InventoryGrid entries={["rope"]} />);
    const rope = screen.getByRole("button", { name: "Rope" });
    fireEvent.mouseEnter(rope);
    fireEvent.click(rope);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Rope");
    fireEvent.click(rope);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  test("scrolling hides the details so they never float in the wrong place", () => {
    render(<InventoryGrid entries={["rope"]} />);
    fireEvent.mouseEnter(screen.getByRole("button", { name: "Rope" }));
    expect(screen.getByRole("tooltip")).toBeInTheDocument();
    fireEvent.scroll(window);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  test("a magic item shows its rarity, what the game says it does, and that the hero is attuned", () => {
    render(<InventoryGrid entries={["ring of protection"]}
      magic={{ items: { "ring of protection": { note: "Rare, needs attunement: +1 AC.", rarity: "rare", attuned: true } } }} />);
    const ring = screen.getByRole("button", { name: "Ring of protection, attuned" });
    expect(ring).toHaveAttribute("data-rarity", "rare");
    fireEvent.mouseEnter(ring);
    expect(screen.getByRole("tooltip")).toHaveTextContent("Rare, needs attunement: +1 AC.");
  });
});
