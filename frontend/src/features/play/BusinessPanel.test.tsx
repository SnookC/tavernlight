// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { Holdings, RichLetter } from "../../types";
import { BusinessPanel } from "./BusinessPanel";
import { LetterCard } from "./LetterCard";

afterEach(cleanup);
const inn = { key: "inn", title: "The Second-Best Inn", who: "Hob Larder", price: 1000, weekly: 50, trouble: "", mend: 100, sells_for: 900 };
const stall = { key: "stall", title: "The Fruit Stall", who: "Nan Pickle", role: "a fruit seller", pitch: "Good corner, bad knees.", price: 100, weekly: 5, can: true };
const some = (more: Partial<Holdings> = {}): Holdings => ({ weekly: 50, owned: [inn], for_sale: [stall, { ...stall, key: "baths", title: "The Warm Baths", price: 500, weekly: 25, can: false }], ...more });

it("buys what you can afford and shows what to save for", async () => {
  const onAct = vi.fn().mockResolvedValue("Cora buys The Fruit Stall for 100 gp.");
  render(<BusinessPanel holdings={some()} onAct={onAct} />);
  expect(screen.getByText(/bring in 50 gp/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Buy it: The Warm Baths/ })).toBeNull();
  expect(screen.getByText("Something to save up for")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Buy it: The Fruit Stall, 100 gp" }));
  expect(onAct).toHaveBeenCalledWith("buy", "stall");
  expect((await screen.findByRole("status")).textContent).toContain("Cora buys");
});

it("asks before it sells", async () => {
  const onAct = vi.fn().mockResolvedValue("Sold.");
  render(<BusinessPanel holdings={some()} onAct={onAct} />);
  await userEvent.click(screen.getByRole("button", { name: "Sell: The Second-Best Inn" }));
  expect(onAct).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Keep it" }));
  await userEvent.click(screen.getByRole("button", { name: "Sell: The Second-Best Inn" }));
  await userEvent.click(screen.getByRole("button", { name: "Yes, sell for 900 gp: The Second-Best Inn" }));
  expect(onAct).toHaveBeenCalledWith("sell", "inn");
});

it("gives a place a new name", async () => {
  const onAct = vi.fn().mockResolvedValue("A new sign goes up.");
  render(<BusinessPanel holdings={some()} onAct={onAct} />);
  await userEvent.click(screen.getByRole("button", { name: "Rename: The Second-Best Inn" }));
  const box = screen.getByRole("textbox", { name: "New name for The Second-Best Inn" });
  expect((screen.getByRole("button", { name: "Hang up the sign" }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.clear(box);
  await userEvent.type(box, "The Very Best Inn");
  await userEvent.click(screen.getByRole("button", { name: "Hang up the sign" }));
  expect(onAct).toHaveBeenCalledWith("rename", "inn", "The Very Best Inn");
  expect(await screen.findByText("A new sign goes up.")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("offers two ways out of trouble, and says what went wrong", async () => {
  const onAct = vi.fn().mockRejectedValueOnce(new Error("Cora doesn't have 100 gp.")).mockResolvedValue("Job taken.");
  render(<BusinessPanel holdings={some({ weekly: 0, owned: [{ ...inn, trouble: "guests leave in the night" }], for_sale: [] })} onAct={onAct} />);
  expect(screen.getByText(/Trouble: guests leave in the night/)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Send 100 gp: The Second-Best Inn" }));
  expect((await screen.findByRole("alert")).textContent).toContain("doesn't have 100 gp");
  await userEvent.click(screen.getByRole("button", { name: "See to it yourself: The Second-Best Inn" }));
  expect(onAct).toHaveBeenLastCalledWith("visit", "inn");
});

const letter: RichLetter = { name: "the Pell sisters", says: "Dear friend. We notice that you owe us nothing.", more: 1, answers: [
  { key: "loan", label: "Borrow 10,000 gp", what: "In 60 days they take back 12,000 gp.", can: true },
  { key: "debts", label: "Burn the small debts", what: "Costs 1,000 gp.", can: false }] };

it("a letter stays sealed until you read it, and takes one answer", async () => {
  const onAnswer = vi.fn().mockResolvedValue("");
  const { rerender } = render(<LetterCard letter={letter} onAnswer={onAnswer} />);
  expect(screen.getByText(/A letter from The Pell sisters/)).toBeTruthy();
  expect(screen.queryByText(/Dear friend/)).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Read it" }));
  expect(screen.getByText(/Dear friend/)).toBeTruthy();
  expect((screen.getByRole("button", { name: "Burn the small debts" }) as HTMLButtonElement).disabled).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Borrow 10,000 gp" }));
  expect(onAnswer).toHaveBeenCalledWith("the Pell sisters", "loan");
  rerender(<LetterCard letter={null} onAnswer={onAnswer} />);
  expect(screen.queryByText(/A letter from/)).toBeNull();
});

it("sees to every trouble at once, and puts the troubled ones first", async () => {
  const act = vi.fn().mockResolvedValue("Done.");
  const one = { who: "Hob", weekly: 10, sells_for: 100 };
  render(<BusinessPanel onAct={act} holdings={{ weekly: 30, for_sale: [], owned: [
    { ...one, key: "a", title: "The Quiet Inn", price: 900, mend: 90, trouble: "" }, { ...one, key: "b", title: "The Baths", price: 500, mend: 50, trouble: "eggs" }, { ...one, key: "c", title: "The Brewery", price: 300, mend: 30, trouble: "sour" }] }} />);
  expect(screen.getAllByRole("listitem")[0]!.textContent).toContain("The Baths");
  fireEvent.click(screen.getByRole("button", { name: "See to all of it for 80 gp" }));
  await waitFor(() => expect(act).toHaveBeenCalledWith("mend", ""));
});
