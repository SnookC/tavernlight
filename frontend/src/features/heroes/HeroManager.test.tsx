// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { HeroManager } from "./HeroManager";

afterEach(cleanup);

test("choosing a class or ancestry explains it in a line", async () => {
  render(<HeroManager heroes={[]} onCreate={vi.fn()} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Class/ }), "Warlock");
  expect(screen.getByText(/Eldritch Blast/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ancestry/ }), "Tiefling");
  expect(screen.getByText(/sees in the dark/i)).toBeInTheDocument();
});
