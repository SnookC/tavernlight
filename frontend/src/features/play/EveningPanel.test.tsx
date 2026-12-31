// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { BonesTable, Evening, FeastView } from "../../types";
import { BonesDialog } from "./BonesDialog";
import { EveningNudge, EveningPanel } from "./EveningPanel";
import { FeastDialog } from "./FeastDialog";
import { PitDialog } from "./PitDialog";

afterEach(cleanup);

const table = (more: Partial<BonesTable> = {}): BonesTable => ({
  open: true, why: "", gold: 40, stakes: [1, 2, 5], net: 0, games: 0, crown: 50, game: null,
  players: [{ key: "orla", name: "Orla Fenn", role: "a ferrywoman", says: "Fast water, slow dice. Sit.", purse: 20 }], ...more
});
const feast = (more: Partial<FeastView> = {}): FeastView => ({ here: true, prize: 20, next: { name: "Mask Night", days: 6 }, today: null, contest: null, ...more });
const kept: FeastView["today"] = {
  name: "First Bread", kept: "Every oven in town is lit before dawn", gift: "The pit pays double purses tonight.", keepsake: "bread knife with a silver handle",
  contests: [
    { title: "The Loaf Race", skill: "Athletics", bonus: 5, what: "Up Temple Hill with a hot loaf under each arm.", stages: ["Down the lane", "The hill", "The last steps"] },
    { title: "Whose Loaf Is It?", skill: "Investigation", bonus: -1, what: "Nine loaves, nine bakers.", stages: ["Three", "Three more", "The last three"] }
  ]
};
const pit: Evening["pit"] = {
  open: true, why: "", champion: false, beaten: 1, bets: [5, 10],
  next: { rung: 2, name: "Twice-Round Tam", kind: "bandit", line: "Tam walks around the ring twice.", purse: 10, danger: "Hard", pays: 100, seconds: 0, hurt: false },
  board: [{ rung: 1, name: "Pip Underhay", state: "beaten" }, { rung: 2, name: "Twice-Round Tam", state: "next" }, { rung: 3, name: "Honest Corporal Bray", state: "ahead" }]
};
const evening = (more: Partial<Evening> = {}): Evening => ({ here: true, late: true, nudge: "", feast: feast(), bones: table(), pit, ...more });
const handlers = () => ({ bones: vi.fn(async () => table()), fight: vi.fn(async () => "The pit."), contest: vi.fn(async () => feast()), wait: vi.fn(async () => "Until the lamps are lit."), done: vi.fn(async () => {}) });

describe("an evening in town", () => {
  it("shows what's on, and stays away in the wild", () => {
    const { rerender } = render(<EveningPanel evening={evening()} handlers={handlers()} />);
    expect(screen.getByText(/Mask Night in 6 days/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sit down at the dice table" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Look at the board of the pit" })).toBeEnabled();
    rerender(<EveningPanel evening={evening({ here: false })} handlers={handlers()} />);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("lets the day go by until the lamps are lit", async () => {
    const on = handlers();
    render(<EveningPanel evening={evening({ late: false, bones: table({ open: false, why: "The dice come out in the evening." }), pit: { ...pit, open: false, why: "The pit fills up after dark." } })} handlers={on} />);
    fireEvent.click(screen.getByRole("button", { name: /wait for the evening/i }));
    await waitFor(() => expect(on.wait).toHaveBeenCalled());
  });

  it("points to the table when the player speaks of dice", () => {
    render(<EveningNudge evening={evening({ nudge: "bones" })} handlers={handlers()} />);
    fireEvent.click(screen.getByRole("button", { name: "Sit down" }));
    expect(screen.getByRole("heading", { name: "Bones" })).toBeInTheDocument();
  });
});

describe("the dice table", () => {
  const game: BonesTable["game"] = {
    with: "orla", name: "Orla Fenn", stake: 5, mine: [6, 5, 4], total: 15, theirs: { count: 4, showing: 3, total: null, dice: null },
    can: ["roll", "stand", "read", "raise", "palm"], log: ["Orla Fenn rolls 4 dice under the cup and leaves the 3 showing."], result: null
  };

  it("deals a game for the chosen stake", async () => {
    const act = vi.fn(async () => table({ game, gold: 35, games: 1, net: -5 }));
    render(<BonesDialog start={table()} onAct={act} onClose={() => {}} />);
    fireEvent.click(screen.getByRole("radio", { name: "5 gp" }));
    fireEvent.click(screen.getByRole("button", { name: "Play Orla Fenn for 5 gp" }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "deal", who: "orla", stake: 5 }));
    expect(await screen.findByText("15")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Your dice: 6, 5, 4" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Theirs: a 3 showing, and 3 dice under the cup" })).toBeInTheDocument();
    expect(screen.queryByText(/after one game/)).toBeNull();  // nothing is won or lost yet
    expect(screen.getByRole("button", { name: "Get up, and leave them the stake" })).toBeInTheDocument();
  });

  it("only offers what can be done now, and asks which face to turn up", async () => {
    const act = vi.fn(async () => table({ game }));
    render(<BonesDialog start={table({ game: { ...game!, can: ["roll", "stand", "palm"] } })} onAct={act} onClose={() => {}} />);
    expect(screen.queryByRole("button", { name: /raise/i })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /turn your last die/i }));
    fireEvent.click(screen.getByRole("button", { name: "Turn it to a 6" }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "palm", face: 6 }));
  });

  it("says how it ended, and lets the player get up", async () => {
    const act = vi.fn(async () => table({ open: false, why: "You've had your evening at the table. They'll be back tomorrow." }));
    const over = { ...game!, can: [], theirs: { count: 4, showing: 3, total: 19, dice: [3, 6, 6, 4] }, result: { won: true, gold: 5, text: "You show 20. Orla Fenn turns the cup over: 19. You win 5 gp." } };
    render(<BonesDialog start={table({ game: over, net: 5, games: 1 })} onAct={act} onClose={() => {}} />);
    expect(screen.getByRole("status")).toHaveTextContent("You win 5 gp.");
    expect(screen.getByText(/5 gp up after one game/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Get up from the table" }));
    await waitFor(() => expect(act).toHaveBeenCalledWith({ do: "leave" }));
    expect(await screen.findByText(/They'll be back tomorrow/)).toBeInTheDocument();
  });
});

describe("the pit", () => {
  it("shows who is next and what a bet would pay", async () => {
    const fight = vi.fn(async () => {});
    render(<PitDialog pit={pit} onFight={fight} onClose={() => {}} />);
    expect(screen.getByRole("heading", { name: "Twice-Round Tam" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Your bet on yourself"), { target: { value: "10" } });
    expect(screen.getByText(/win, and you get your 10 gp back with 10 gp on top/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Step into the ring" }));
    await waitFor(() => expect(fight).toHaveBeenCalledWith(10));
    expect(within(screen.getByRole("list", { name: "The board" })).getAllByRole("listitem")).toHaveLength(3);
  });

  it("warns whoever is already hurt, and says why it's closed", () => {
    const { rerender } = render(<PitDialog pit={{ ...pit, next: { ...pit.next!, hurt: true } }} onFight={async () => {}} onClose={() => {}} />);
    expect(screen.getByText(/less than half of your hit points/i)).toBeInTheDocument();
    rerender(<PitDialog pit={{ ...pit, open: false, why: "The pit fills up after dark." }} onFight={async () => {}} onClose={() => {}} />);
    expect(screen.getByRole("button", { name: "Step into the ring" })).toBeDisabled();
    expect(screen.getByText("The pit fills up after dark.")).toBeInTheDocument();
  });
});

describe("a feast", () => {
  it("lets the hero enter one contest and play it round by round", async () => {
    const go = vi.fn(async () => feast({ today: kept, contest: { which: 0, round: 1, place: null, gold: 0,
      mine: [{ how: "steady", points: 17, shown: "Athletics 12 + 5 = 17" }], standing: [{ name: "Ash", points: 17, you: true }, { name: "Old Tolliver", points: 9, you: false }] } }));
    render(<FeastDialog start={feast({ today: kept })} onGo={go} onClose={() => {}} />);
    expect(screen.getByText(/pays double purses/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Enter The Loaf Race" }));
    expect(screen.getByText("Down the lane")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /steady/i }));
    await waitFor(() => expect(go).toHaveBeenCalledWith(0, "steady"));
    expect(await screen.findByText("The hill")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Whose Loaf/ })).toBeNull();
    expect(screen.getByText("Athletics 12 + 5 = 17")).toBeInTheDocument();
  });

  it("tells who won", () => {
    render(<FeastDialog start={feast({ today: kept, contest: { which: 0, round: 3, place: 1, gold: 20, mine: [], standing: [{ name: "Ash", points: 50, you: true }, { name: "Old Tolliver", points: 40, you: false }] } })} onGo={async () => feast()} onClose={() => {}} />);
    expect(screen.getByRole("status")).toHaveTextContent(/You come first.*20 gp.*bread knife/);
    expect(screen.queryByRole("button", { name: /steady/i })).toBeNull();
  });
});
