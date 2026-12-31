// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { HeroPath } from "../../types";
import { PathCard, PathsAhead, togglePick } from "./PathCard";

afterEach(cleanup);

const card: HeroPath = {
  name: "Battle Master", summary: "A thinking fighter.",
  features: [
    { level: 3, name: "Combat Superiority", text: "Four dice.", reached: true },
    { level: 7, name: "Know Your Enemy", text: "Size them up.", reached: false }
  ],
  pools: [{ name: "Superiority dice", left: 3, most: 4 }],
  choices: [{
    key: "maneuvers", label: "Maneuvers", note: "Spend dice on these.", count: 2, fixed: [],
    chosen: ["trip_attack", "riposte"],
    options: [
      { key: "trip_attack", name: "Trip Attack", text: "Knock it down" },
      { key: "riposte", name: "Riposte", text: "Strike back" },
      { key: "rally", name: "Rally", text: "Lift a friend" }
    ]
  }]
};

test("shows what the path gives now, what's left, and what's to come", () => {
  render(<PathCard name="Ash" card={card} inFight={false} mine onChoose={vi.fn()} />);
  expect(screen.getByLabelText("What Ash's path has left")).toHaveTextContent("3 of 4 Superiority dice");
  expect(within(screen.getByLabelText("Ash's path features")).getByText("Combat Superiority")).toBeInTheDocument();
  expect(screen.getByText("Level 7: Know Your Enemy")).toBeInTheDocument();
});

test("a new pick pushes out an old one, and is only sent when kept", async () => {
  const user = userEvent.setup();
  const onChoose = vi.fn().mockResolvedValue(undefined);
  const { container } = render(<PathCard name="Ash" card={card} inFight={false} mine onChoose={onChoose} />);
  container.querySelector("details")!.open = true;
  expect(screen.queryByRole("button", { name: "Keep these" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("checkbox", { name: /Rally/ }));
  expect(screen.getByRole("checkbox", { name: /Riposte/ })).not.toBeChecked();
  await user.click(screen.getByRole("button", { name: "Keep these" }));
  expect(onChoose).toHaveBeenCalledWith("maneuvers", ["trip_attack", "rally"]);
});

test("a long list can be narrowed, and what's chosen stays in sight", async () => {
  const user = userEvent.setup();
  const options = Array.from({ length: 30 }, (_, at) => ({ key: `s${at}`, name: `Spell ${at}`, text: at === 7 ? "Fire falls" : "Something" }));
  const long: HeroPath = { ...card, choices: [{ ...card.choices[0]!, key: "discoveries", label: "Magical Discoveries", options, chosen: ["s0", "s1"] }] };
  const { container } = render(<PathCard name="Ash" card={long} inFight={false} mine onChoose={vi.fn()} />);
  container.querySelector("details")!.open = true;
  await user.type(screen.getByRole("searchbox", { name: "Narrow the list" }), "fire");
  const boxes = screen.getAllByRole("checkbox");
  expect(boxes).toHaveLength(3);
  expect(boxes[0]).toBeChecked();
});

test("choices wait until the fight is over, and companions choose for themselves", () => {
  const { rerender, container } = render(<PathCard name="Ash" card={card} inFight mine onChoose={vi.fn()} />);
  container.querySelector("details")!.open = true;
  expect(screen.getByRole("group", { name: /Maneuvers/ })).toBeDisabled();
  rerender(<PathCard name="Ash" card={card} inFight={false} mine={false} onChoose={vi.fn()} />);
  expect(screen.queryByRole("group", { name: /Maneuvers/ })).not.toBeInTheDocument();
});

test("a maneuver that can't be swapped yet stays put", () => {
  expect(togglePick(["a", "b"], "a", 2, ["a"])).toEqual(["a", "b"]);
  expect(togglePick(["a", "b"], "c", 2, ["b"])).toEqual(["b", "c"]);
  expect(togglePick(["a", "b"], "c", 2, ["a", "b"])).toEqual(["a", "b"]);
  expect(togglePick(["a"], "b", 1, [])).toEqual(["b"]);
  expect(togglePick(["a"], "a", 1, [])).toEqual(["a"]);
});

test("a hero below level 3 can look ahead", () => {
  render(<PathsAhead options={[{ key: "thief", name: "Thief", summary: "The quickest hands." }]} />);
  expect(screen.getByText("Paths at level 3")).toBeInTheDocument();
  expect(screen.getByText("The quickest hands.")).toBeInTheDocument();
});

test("a class card offers its trades between fights only", async () => {
  const user = userEvent.setup();
  const onAct = vi.fn().mockResolvedValue(undefined);
  const sorcerer: HeroPath = { ...card, name: "Sorcerer features", choices: [], acts: [{ key: "sell_2", label: "Level 2 slot into points", note: "2 sorcery points" }] };
  const { rerender, container } = render(<PathCard name="Ash" card={sorcerer} of="class" inFight={false} mine onChoose={vi.fn()} onAct={onAct} />);
  container.querySelector("details")!.open = true;
  await user.click(within(screen.getByRole("group", { name: "Trades Ash can make" })).getByRole("button", { name: /Level 2 slot into points/ }));
  expect(onAct).toHaveBeenCalledWith("sell_2");
  expect(screen.getByLabelText("What Ash's class has left")).toBeInTheDocument();
  rerender(<PathCard name="Ash" card={sorcerer} of="class" inFight mine onChoose={vi.fn()} onAct={onAct} />);
  expect(screen.queryByRole("group", { name: "Trades Ash can make" })).not.toBeInTheDocument();
});

test("a druid's shapes sit in a list of their own", async () => {
  const user = userEvent.setup();
  const onAct = vi.fn().mockResolvedValue(undefined);
  const druid: HeroPath = { ...card, name: "Druid features", choices: [], acts: [
    { key: "become_rat", label: "Become a rat", note: "Tiny: walks 20 ft, climbs 20 ft", group: "shape" }] };
  const { container } = render(<PathCard name="Mira" card={druid} of="class" inFight={false} mine onChoose={vi.fn()} onAct={onAct} />);
  container.querySelectorAll("details").forEach((one) => { one.open = true; });
  expect(screen.queryByRole("group", { name: "Trades Mira can make" })).not.toBeInTheDocument();
  await user.click(within(screen.getByRole("group", { name: "Shapes Mira can take" })).getByRole("button", { name: /Become a rat/ }));
  expect(onAct).toHaveBeenCalledWith("become_rat");
});
