// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { ReviveOffer } from "./ReviveOffer";

afterEach(cleanup);

test("offers Revivify for someone who just fell", async () => {
  const user = userEvent.setup();
  const onRevive = vi.fn(async () => "Ash returns to life with 1 HP (Revivify).");
  render(<ReviveOffer load={() => Promise.resolve([
    { fallen_id: 4, name: "Ash", caster_id: 2, caster: "Bryn", cost: "a 3rd-level slot and 300 gp of diamond dust" }
  ])} onRevive={onRevive} />);
  const button = await screen.findByRole("button", { name: "Bryn casts Revivify on Ash" });
  expect(screen.getByText(/300 gp of diamond dust/)).toBeInTheDocument();
  await user.click(button);
  expect(onRevive).toHaveBeenCalledWith(4, 2);
  expect(await screen.findByText(/returns to life/)).toBeInTheDocument();
});

test("nothing shows when no one can be brought back", async () => {
  const { container } = render(<ReviveOffer load={() => Promise.resolve([])} onRevive={vi.fn()} />);
  await Promise.resolve();
  expect(container).toBeEmptyDOMElement();
});
