// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Hunt, Hunting } from "../../types";
import { HuntCard, HuntPanel } from "./HuntPanel";

afterEach(cleanup);

const notice = { key: "nobody", name: "Old Nobody-Home", what: "an owlbear as big as a hay cart", told: "It knocks.", land: "deep in the forest", pay: 360, match: "fair" as const };
const hunt: Hunt = {
  ...notice, ground: "forest", stage: "trail", near: 1, need: 3, wary: 0, days: 1, left: 100, log: ["Day 1. Follow the tracks."], edge: "It's always there first", rid: false, ready: [], fight: false,
  known: [{ key: "eats", title: "What it eats", text: "honey" }, { key: "minds", title: "What it minds", text: "" }, { key: "sleeps", title: "Where it sleeps", text: "" }],
  choices: [{ do: "step", what: "track", label: "Follow the tracks", how: "Survival, DC 12", can: true, note: "Nearer" }, { do: "step", what: "bait", label: "Lay out something it likes", how: "Animal Handling, DC 16", can: false, note: "" }],
};
const board: Hunting = { hunt: null, board: [notice, { ...notice, key: "b", name: "The Bishop" }, { ...notice, key: "c", name: "Grey Margery" }, { ...notice, key: "d", name: "Big Quiet" }], wall: [], why: "", all: 19 };

describe("HuntPanel", () => {
  it("takes a notice down from the board", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<HuntPanel hunting={board} onAct={act} />);
    expect(screen.queryByText("Big Quiet")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "And 1 more, underneath" }));
    expect(screen.getByText("Big Quiet")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: "Take it down" })[0]!);
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "take", what: "nobody" }));
  });

  it("goes after it from the notice, and shows what hangs on the wall", async () => {
    const act = vi.fn().mockResolvedValue(""), gone = vi.fn();
    render(<HuntPanel hunting={{ ...board, board: [], hunt: { ...hunt, stage: "town" }, wall: [{ name: "The Bishop", trophy: "a yellow tusk", how: "leave", day: 9, days: 3 }] }} onAct={act} onGone={gone} />);
    expect(screen.getByText(/A yellow tusk\. Day 9, after 3 days out; left where it lay\./)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Go after it" }));
    await waitFor(() => expect(gone).toHaveBeenCalled());
    expect(act).toHaveBeenCalledWith({ do: "set_out" });
  });
});

describe("HuntCard", () => {
  it("offers the ways to get nearer", async () => {
    const act = vi.fn().mockResolvedValue("");
    render(<HuntCard hunt={hunt} onAct={act} />);
    expect(screen.getByRole("img", { name: "1 of 3 on its trail, and it knows nothing" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Lay out something/ })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: /Follow the tracks/ }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "step", what: "track" }));
  });

  it("begins the fight when the ground is ready, and says what went wrong", async () => {
    const act = vi.fn().mockRejectedValue(new Error("Not now."));
    render(<HuntCard hunt={{ ...hunt, stage: "ground", near: 3, ready: [{ key: "pit", made: true, text: "It starts the fight hurt" }] }} onAct={act} />);
    expect(screen.getByText("It starts the fight hurt")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Now" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Not now.");
  });
});
