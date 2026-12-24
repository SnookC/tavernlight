// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { OffersCard } from "./OffersCard";

afterEach(cleanup);
const vial = { item: "vial of antitoxin", who: "Elara", price: "40 gp", count: 1, haggled: false };

test("nothing shows when nobody has offered anything", () => {
  const { container } = render(<OffersCard offers={[]} onAccept={vi.fn()} onHaggle={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});

test("an offer can be taken or argued over, and tells what came of it", async () => {
  const onAccept = vi.fn().mockResolvedValue("Cora sells vial of antitoxin to Elara for 40 gp.");
  const onHaggle = vi.fn().mockResolvedValue("Elara goes up to 48 gp (Persuasion 15, 13 needed).");
  render(<OffersCard offers={[vial, { ...vial, item: "arrows", who: "the smith", count: 20, haggled: true }]} onAccept={onAccept} onHaggle={onHaggle} />);
  expect(screen.getByText(/The smith offers/)).toHaveTextContent("The smith offers 40 gp for arrows (20)");
  expect(screen.getByText("Last word on the price")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Ask for more: vial of antitoxin" }));
  expect(onHaggle).toHaveBeenCalledWith("vial of antitoxin");
  expect(screen.getByRole("status")).toHaveTextContent("goes up to 48 gp");
  await userEvent.click(screen.getByRole("button", { name: "Sell vial of antitoxin for 40 gp" }));
  expect(onAccept).toHaveBeenCalledWith("vial of antitoxin");
  expect(await screen.findByText(/sells vial of antitoxin to Elara/)).toBeInTheDocument();
});

test("an offer that's gone says so", async () => {
  render(<OffersCard offers={[vial]} onAccept={vi.fn().mockRejectedValue(new Error("That offer is off the table."))} onHaggle={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: /^Sell/ }));
  expect(await screen.findByRole("alert")).toHaveTextContent("off the table");
});
