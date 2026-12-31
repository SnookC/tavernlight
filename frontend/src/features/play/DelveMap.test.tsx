// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { DelveMapView } from "../../types";
import { DelveMap, twoLines } from "./DelveMap";
import { OldPlaces } from "./OldPlaces";

afterEach(cleanup);

const room = (id: number, x: number, y: number, name: string, more = {}) => ({ id, x, y, name, seen: Boolean(name), here: false, heart: false, dangerous: false, way_in: id === 0, ...more });
const MAP: DelveMapView = {
  title: "The Crypt of Saint Oda", room: "the Lamp Room", chest: "an iron-bound chest", won: false, out: true,
  rooms: [room(0, 0, 0, "the Way In"), room(1, 0, -1, "the Lamp Room", { here: true }), room(2, 1, -1, ""), room(4, 0, -2, "")],
  ways: [{ a: 0, b: 1, shut: false, kind: "open" }, { a: 1, b: 2, shut: true, kind: "locked" }, { a: 1, b: 4, shut: false, kind: "door" }],
  exits: [
    { side: "north", look: "a door of black oak", to: "", shut: "", say: "I go north, through a door of black oak." },
    { side: "east", look: "an iron grille", to: "", shut: "locked", say: "I try to open the way east, an iron grille." },
    { side: "south", look: "a low arch", to: "the Way In", shut: "", say: "I go back south, through a low arch." }
  ]
};

test("every way on is a button, and says what it is", async () => {
  const onSay = vi.fn();
  render(<DelveMap map={MAP} disabled={false} onSay={onSay} />);
  await userEvent.click(screen.getByRole("button", { name: /North a door of black oak/ }));
  expect(onSay).toHaveBeenLastCalledWith("I go north, through a door of black oak.");
  await userEvent.click(screen.getByRole("button", { name: /East an iron grille, locked/ }));
  expect(onSay).toHaveBeenLastCalledWith("I try to open the way east, an iron grille.");
  await userEvent.click(screen.getByRole("button", { name: /Open it/ }));
  expect(onSay).toHaveBeenLastCalledWith("I open the iron-bound chest.");
  await userEvent.click(screen.getByRole("button", { name: /Leave/ }));
  expect(onSay).toHaveBeenLastCalledWith("I leave The Crypt of Saint Oda.");
});

test("a room on the map can be walked to", async () => {
  const onSay = vi.fn();
  render(<DelveMap map={MAP} disabled={false} onSay={onSay} />);
  await userEvent.click(screen.getByRole("button", { name: "the Way In" }));
  expect(onSay).toHaveBeenLastCalledWith("I go back south, through a low arch.");
  expect(screen.getByRole("img", { name: "the Lamp Room, you are here" })).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: "A room not seen yet" })).toHaveLength(2);
});

test("while the story is being told nothing can be pressed", async () => {
  const onSay = vi.fn();
  render(<DelveMap map={MAP} disabled onSay={onSay} />);
  await userEvent.click(screen.getByRole("button", { name: "the Way In" }));
  expect(onSay).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: /Search/ })).toBeDisabled();
});

test("long names break in two", () => {
  expect(twoLines("the Bell Room")).toEqual(["the Bell Room"]);
  expect(twoLines("the Chapel of Small Bones")).toHaveLength(2);
  expect(twoLines("the Stairwell That Isn't").join(" ")).toBe("the Stairwell That Isn't");
});

test("old places are set out for with a press", async () => {
  const onSay = vi.fn();
  render(<OldPlaces places={[{ theme: "crypt", title: "The Crypt of Saint Oda", size: "small", length: "an evening", rumour: "The bell rang.", begun: "", say: "I travel to The Crypt of Saint Oda and go in." }]} onSay={onSay} />);
  await userEvent.click(screen.getByRole("button", { name: "Set out: The Crypt of Saint Oda" }));
  expect(onSay).toHaveBeenCalledWith("I travel to The Crypt of Saint Oda and go in.");
});
