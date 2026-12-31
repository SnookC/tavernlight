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
  expect(screen.getByText(/Sees 60 feet in the dark/)).toBeInTheDocument();
});

test("a background adds two skills and is sent with the hero", async () => {
  const onCreate = vi.fn(async () => undefined);
  render(<HeroManager heroes={[]} onCreate={onCreate} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.type(screen.getByRole("textbox", { name: /^Hero name/ }), "Vex");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Background/ }), "criminal");
  expect(screen.getByText(/Sleight of Hand and Stealth\. Feat: Alert/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ability increases/ }), "+2 Dexterity, +1 Constitution");
  await userEvent.click(screen.getByRole("button", { name: /Add Hero/ }));
  expect(onCreate).toHaveBeenCalledWith(expect.objectContaining({
    background: "criminal", raise_two: "dexterity", raise_one: "constitution",
  }));
});

test("the increases go when the background does, and a lineage goes with its folk", async () => {
  const onCreate = vi.fn(async () => undefined);
  render(<HeroManager heroes={[]} onCreate={onCreate} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.type(screen.getByRole("textbox", { name: /^Hero name/ }), "Vex");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ancestry/ }), "Elf");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Elven lineage/ }), "Drow");
  expect(screen.getByText(/Dancing Lights, and Faerie Fire/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ancestry/ }), "Goliath");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Giant ancestry/ }), "Frost's Chill");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Background/ }), "criminal");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ability increases/ }), "even");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Background/ }), "sage");
  await userEvent.click(screen.getByRole("button", { name: /Add Hero/ }));
  const sent = (onCreate.mock.calls as unknown as [Record<string, unknown>][])[0]![0];
  expect(sent).toMatchObject({ ancestry: "Goliath", lineage: "frost", background: "sage" });
  expect(sent.raise_even).toBeUndefined();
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

test("the lineage shown is the one sent, even when it was never touched", async () => {
  const onCreate = vi.fn(async () => undefined);
  render(<HeroManager heroes={[]} onCreate={onCreate} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.type(screen.getByRole("textbox", { name: /^Hero name/ }), "Vex");
  await userEvent.selectOptions(screen.getByRole("combobox", { name: /^Ancestry/ }), "Dragonborn");
  await userEvent.click(screen.getByRole("button", { name: /Add Hero/ }));
  expect(onCreate).toHaveBeenCalledWith(expect.objectContaining({ lineage: "red" }));
});

test("surprise me fills in a whole hero", async () => {
  const onCreate = vi.fn(async () => undefined);
  render(<HeroManager heroes={[]} onCreate={onCreate} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Create hero" }));
  await userEvent.click(screen.getByRole("button", { name: "Surprise me" }));
  expect((screen.getByRole("textbox", { name: /^Hero name/ }) as HTMLInputElement).value).not.toBe("");
  await userEvent.click(screen.getByRole("button", { name: /Add Hero/ }));
  expect(onCreate).toHaveBeenCalledWith(expect.objectContaining({ backstory: expect.stringMatching(/^Was an? /), background: expect.any(String) }));
});
