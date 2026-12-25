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

test("a temple names its price, and who pays it", async () => {
  const user = userEvent.setup();
  const onRevive = vi.fn(async () => "Cora opens her eyes in the temple.");
  const note = "A temple casts Raise Dead for 2,500 gp. Your people sell The Black Swan Brewery (1,620 gp) to pay for it.";
  render(<ReviveOffer load={() => Promise.resolve([
    { fallen_id: 7, name: "Cora", caster_id: 0, caster: "The temple", cost: "2,500 gp", spell: "Raise Dead", note, can: true }
  ])} onRevive={onRevive} />);
  expect(await screen.findByText(note)).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "The temple casts Raise Dead on Cora" }));
  expect(onRevive).toHaveBeenCalledWith(7, 0);
});

test("a price nobody can pay is still told", async () => {
  render(<ReviveOffer load={() => Promise.resolve([
    { fallen_id: 7, name: "Cora", caster_id: 0, caster: "The temple", cost: "2,500 gp", spell: "Raise Dead", note: "Too dear.", can: false }
  ])} onRevive={vi.fn()} />);
  expect(await screen.findByRole("button", { name: /Raise Dead on Cora/ })).toBeDisabled();
});
