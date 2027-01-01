// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { axe } from "vitest-axe";
import { afterEach, expect, test, vi } from "vitest";
import type { Realm, War } from "../../types";
import { WarCard } from "./WarCard";

afterEach(cleanup);

const WAR: War = {
  stage: "letter", foe: "Duke Osbert the Patient", short: "the Duke", arms: "a snail, rampant", color: "#2f5a4a", why: "a chair", letter: "I'll have it.", mine: false,
  men: 182, foes: "about 300", heart: 6, theirs: null, craft: 0, line: 0, rout: 7, won: 3, round: 0, rounds: 5, weeks: 4, has: [], log: [], result: "",
  title: "A Letter from the Duke", told: "I'll have it in four weeks.", at: "front", measures: [], fight: false,
  ways: [{ label: "“Let them come”", how: "4 weeks", can: true }, { label: "Send them money", how: "2,600 gp", can: false }]
};
const realm = (war: Partial<War>) => ({
  key: "roe", name: "The Vale of Roe", country: "grassland", season: "autumn", villages: [], works: [], war: { ...WAR, ...war }
}) as unknown as Realm;

test("a letter is answered, and what can't be paid can't be pressed", () => {
  const onAct = vi.fn(async () => "");
  render(<WarCard realm={realm({})} onAct={onAct} />);
  expect(screen.getByText("Duke Osbert the Patient")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Send them money/ })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: /Let them come/ }));
  expect(onAct).toHaveBeenCalledWith({ do: "war", what: "reply", way: 0 });
});

test("four weeks, one thing in each, and marching early asks first", async () => {
  const onAct = vi.fn(async () => "");
  render(<WarCard realm={realm({ stage: "ready", ways: [], title: "The Duke Is Coming", told: "", measures: [
    { key: "drill", name: "Drill them", does: "They know left from right", how: "Athletics, DC 13", done: false, times: 1, can: true, why: "" },
    { key: "hire", name: "Hire soldiers", does: "Forty", how: "1,300 gp", done: false, times: 0, can: false, why: "The coffers haven't got it" },
    { key: "ditch", name: "Dig ditches, set stakes", does: "Further off", how: "", done: true, times: 1, can: false, why: "" }
  ] })} onAct={onAct} />);
  expect(screen.getByRole("button", { name: "Hire soldiers: takes a week" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: /Dig ditches/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Drill them: takes a week" }));
  expect(onAct).toHaveBeenCalledWith({ do: "war", what: "prepare:drill", way: 0 });
  await waitFor(() => expect(screen.getByRole("button", { name: "March out today" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "March out today" }));
  expect(screen.getByRole("button", { name: "Yes, now" })).toBeInTheDocument();
  expect(onAct).toHaveBeenCalledTimes(1);
});

test("a moment in the field says where the line is and what came before", async () => {
  const onAct = vi.fn(async () => { throw new Error("They've never been drilled."); });
  const { container } = render(<WarCard realm={realm({
    stage: "field", round: 2, line: 2, title: "Arrows", told: "It goes dark for a moment.", at: "left", log: ["You *shout*."],
    ways: [{ label: "Shields up", how: "", can: false, why: "They've never been drilled" }, { label: "Run in under them", how: "Athletics, DC 15", can: true }]
  })} onAct={onAct} />);
  expect(screen.getByRole("meter", { name: "How the line stands" })).toHaveAttribute("aria-valuetext", "2 ahead");
  expect(screen.getByRole("img", { name: /182 of yours, about 300 of theirs, and the line is 2 ahead/ })).toBeInTheDocument();
  expect(screen.getByText("They've never been drilled")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Run in under them/ }));
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("never been drilled"));
  expect((await axe(container)).violations).toEqual([]);
});

test("afterwards somebody has to count", () => {
  const onAct = vi.fn(async () => "");
  render(<WarCard realm={realm({ stage: "over", result: "won", line: 5, title: "They're Running", told: "They run.", ways: [], log: ["They run."] })} onAct={onAct} />);
  fireEvent.click(screen.getByRole("button", { name: "Go home, and count" }));
  expect(onAct).toHaveBeenCalledWith({ do: "war", what: "home", way: 0 });
});
