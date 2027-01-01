// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Elsewhere, WorldVisit } from "../../types";
import { DoorPanel, WorldCard } from "./DoorPanel";

afterEach(cleanup);

const visit: WorldVisit = {
  key: "courts", name: "the Nine Courts", sky: "desks", law: "Anything can be had by signing for it.", stage: "scene", at: 1, of: 5, strands: 2, marks: 1, heavy: false, signed: 0, sign: true, log: ["You go in."], fight: false,
  title: "An Auction", told: "Lot nine.", ways: [{ label: "Bid a button", how: "Deception, DC 17", can: true, sign: true }, { label: "Get up", how: "comes to blows", can: true, sign: false }],
};
const doors: Elsewhere = { visit: null, all: 8, why: "", left: 4, doors: [{ key: "bright", name: "the Bright Wood", door: "There's a door in the hedge.", sky: "meadow", law: "An hour here isn't an hour at home.", been: false }], been: [{ key: "hall", name: "the Loud Hall", sky: "hall", times: 2, won: ["charm", "charm"] }] };

describe("DoorPanel", () => {
  it("goes through the door that's open, and says where the others led", async () => {
    const act = vi.fn().mockResolvedValue(""), gone = vi.fn();
    render(<DoorPanel worlds={doors} onAct={act} onGone={gone} />);
    expect(screen.getByText(/2 times\. Brought home: a charm\./)).toBeInTheDocument();
    expect(screen.getByText(/for 4 more days/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Go through" }));
    await waitFor(() => expect(gone).toHaveBeenCalled());
    expect(act).toHaveBeenCalledWith({ do: "enter", what: "bright" });
  });
});

describe("WorldCard", () => {
  it("rolls, or signs for it", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<WorldCard visit={visit} onAct={act} />);
    expect(screen.getByLabelText("2 of 3 strands of the thread home are left, and you have 1 mark")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Bid a button/ }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "choose", way: 0 }));
    fireEvent.click(await screen.findByRole("button", { name: /Sign for it/ }));
    fireEvent.click(screen.getByRole("button", { name: /Bid a button/ }));
    await waitFor(() => expect(act).toHaveBeenLastCalledWith({ do: "choose", way: 0, sign: true }));
  });

  it("asks at the heart, buys from the cloth, and can always go home", async () => {
    const act = vi.fn().mockResolvedValue("");
    const { rerender } = render(<WorldCard visit={{ ...visit, sign: false, stage: "heart", ways: [{ label: "A charm, please", how: "1 mark: a charm", can: true, sign: false }, { label: "More", how: "3 marks", can: false, sign: false }] }} onAct={act} />);
    expect(screen.getByRole("button", { name: /More/ })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /A charm/ }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "ask", way: 0 }));
    rerender(<WorldCard visit={{ ...visit, sign: false, stage: "shop", ways: [{ label: "Dragon orb", how: "200,000 gp", can: true, sign: false }] }} onAct={act} />);
    fireEvent.click(screen.getByRole("button", { name: /Dragon orb/ }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "buy", way: 0 }));
    fireEvent.click(screen.getByRole("button", { name: /That's all/ }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "leave" }));
  });

  it.each(["meadow", "street", "gears", "hall", "desks", "fish", "towers", "stars"])("draws the sky of %s", (sky) => {
    render(<WorldCard visit={{ ...visit, sky }} onAct={vi.fn()} />);
    expect(screen.getByRole("img", { name: "The Nine Courts" }).querySelectorAll("rect, path, circle").length).toBeGreaterThan(12);
  });
});
