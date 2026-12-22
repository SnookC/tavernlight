// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { ClassIcon } from "./ClassIcon";

afterEach(cleanup);

test("every class has its own badge, and unknown classes still get one", () => {
  const classes = ["Fighter", "Barbarian", "Paladin", "Monk", "Rogue", "Ranger", "Cleric", "Druid", "Wizard", "Sorcerer", "Warlock", "Bard", "Gladiator"];
  for (const name of classes) {
    render(<ClassIcon characterClass={name} />);
    expect(screen.getByTitle(name)).toBeInTheDocument();
    cleanup();
  }
});
