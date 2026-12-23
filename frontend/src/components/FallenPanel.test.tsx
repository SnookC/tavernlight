// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import type { FallenHero, Hero } from "../types";
import { FallenPanel } from "./FallenPanel";

afterEach(cleanup);

const fallen: FallenHero[] = [{
  name: "Ash", ancestry: "Human", character_class: "Fighter", level: 3, role: "protagonist",
  cause: "Killed by wolves.", place: "Wolf Hollow", died_at: "2026-12-18T20:00:00Z"
}];
const hero = (id: number, name: string) => ({ id, name, ancestry: "Elf", character_class: "Rogue", level: 1 }) as Hero;

test("shows who fell and lets the player choose who carries on", async () => {
  const onChoose = vi.fn().mockResolvedValue(undefined);
  const onOpenHeroes = vi.fn();
  render(<FallenPanel fallen={fallen} heroes={[hero(4, "Brin"), hero(5, "Ally")]} partyNames={["Ally"]}
    pending={false} onChoose={onChoose} onOpenHeroes={onOpenHeroes} />);

  expect(screen.getByRole("heading", { name: "Ash has fallen" })).toBeInTheDocument();
  expect(screen.getByText(/Killed by wolves\./)).toBeInTheDocument();
  expect(screen.getByText(/Wolf Hollow/)).toBeInTheDocument();
  // Party members can't be chosen again.
  expect(screen.queryByRole("button", { name: /Ally/ })).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole("button", { name: /Brin/ }));
  expect(onChoose).toHaveBeenCalledWith(4);
  await userEvent.click(screen.getByRole("button", { name: /Make a new hero/ }));
  expect(onOpenHeroes).toHaveBeenCalled();
});

test("when the whole party falls, the panel names your hero, not the last companion", () => {
  const wipe: FallenHero[] = [fallen[0]!, { ...fallen[0]!, name: "Brin", role: "companion" }];
  render(<FallenPanel fallen={wipe} heroes={[hero(6, "Cade")]} partyNames={[]}
    pending={false} onChoose={vi.fn()} onOpenHeroes={vi.fn()} />);
  expect(screen.getByRole("heading", { name: "Ash has fallen" })).toBeInTheDocument();
});
