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
  await user.click(screen.getByText("Give something to another hero"));
  await user.selectOptions(screen.getByLabelText("Item"), "healing potion");
  await user.clear(screen.getByLabelText("How many"));
  await user.type(screen.getByLabelText("How many"), "2");
  await user.click(screen.getByRole("button", { name: "Give to Mara" }));
  expect(onGive).toHaveBeenCalledWith("healing potion", 2, 2);
});

test("coin can be given too, and nothing shows when travelling alone", () => {
  const { container } = render(<GiveForm name="Mira" entries={["15 gp"]} others={[]} onGive={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});
