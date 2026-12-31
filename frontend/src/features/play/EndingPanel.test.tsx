// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { EndingPanel } from "./EndingPanel";

afterEach(cleanup);

it("asks twice before it writes the last page, and takes a wish along", async () => {
  const onEnd = vi.fn().mockResolvedValue("You hang up your sword.");
  render(<EndingPanel hero="Cora" ready ended={false} onEnd={onEnd} onKeep={vi.fn()} />);
  await userEvent.type(screen.getByLabelText(/What would you like for Cora/), "An inn by the sea.");
  await userEvent.click(screen.getByRole("button", { name: "End the tale" }));
  expect(onEnd).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Yes, write the last page" }));
  expect(onEnd).toHaveBeenCalledWith("An inn by the sea.");
  expect(await screen.findByText("The last page is in the story.")).toBeInTheDocument();
});

it("keeps the hero, and says when it can't", async () => {
  const onKeep = vi.fn().mockRejectedValue(new Error("Finish the fight first."));
  render(<EndingPanel hero="Cora" ready ended onEnd={vi.fn()} onKeep={onKeep} />);
  await userEvent.click(screen.getByRole("button", { name: "Keep Cora for another adventure" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Finish the fight first.");
});

it("offers nothing while the tale is young", () => {
  render(<EndingPanel hero="Cora" ready={false} ended={false} onEnd={vi.fn()} onKeep={vi.fn()} />);
  expect(screen.queryByRole("button", { name: "End the tale" })).not.toBeInTheDocument();
});
