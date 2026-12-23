// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { GiveForm } from "./GiveForm";

afterEach(cleanup);

test("hand two potions to a friend", async () => {
  const user = userEvent.setup();
  const onGive = vi.fn(async () => undefined);
  render(<GiveForm name="Mira" entries={["shortbow", "healing potion (3)", "15 gp"]}
    others={[{ id: 2, name: "Mara" }]} onGive={onGive} />);
  await user.click(screen.getByText("Give or leave behind"));
  await user.selectOptions(screen.getByLabelText("Item"), "healing potion");
  await user.clear(screen.getByLabelText("How many"));
  await user.type(screen.getByLabelText("How many"), "2");
  await user.click(screen.getByRole("button", { name: "Give to Mara" }));
  expect(onGive).toHaveBeenCalledWith("healing potion", 2, 2);
});

test("travelling alone you can still leave things behind, after a second click", async () => {
  const user = userEvent.setup();
  const onDrop = vi.fn(async () => undefined);
  render(<GiveForm name="Mira" entries={["rusty nails (4)"]} others={[]} onGive={vi.fn()} onDrop={onDrop} />);
  await user.click(screen.getByText("Give or leave behind"));
  expect(screen.queryByRole("button", { name: /Give to/ })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Leave behind" }));
  expect(onDrop).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Leave 1 behind for good?" }));
  expect(onDrop).toHaveBeenCalledWith("rusty nails", 1);
});

test("nothing to show with an empty pack", () => {
  const { container } = render(<GiveForm name="Mira" entries={[]} others={[]} onGive={vi.fn()} onDrop={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});
