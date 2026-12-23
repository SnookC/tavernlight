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

test("a background adds two skills and is sent with the hero", async () => {
  const onCreate = vi.fn(async () => undefined);
  render(<HeroManager heroes={[]} onCreate={onCreate} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.type(screen.getByRole("textbox", { name: /^Hero name/ }), "Vex");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Background/ }), "criminal");
  expect(screen.getByText(/Deception and Stealth/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /Add Hero/ }));
  expect(onCreate).toHaveBeenCalledWith(expect.objectContaining({ background: "criminal" }));
});

test("suggest a name that fits the ancestry", async () => {
  const { HERO_NAMES } = await import("../../lib/heroNames");
  render(<HeroManager heroes={[]} onCreate={vi.fn()} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ancestry/ }), "Dwarf");
  await userEvent.click(screen.getByRole("button", { name: "Suggest a name" }));
  const name = (screen.getByRole("textbox", { name: /^Hero name/ }) as HTMLInputElement).value;
  expect(HERO_NAMES.Dwarf).toContain(name);
});
