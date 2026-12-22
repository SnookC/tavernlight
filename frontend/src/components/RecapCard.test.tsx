// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const postJson = vi.fn();
vi.mock("../lib/api", () => ({ postJson: (...args: unknown[]) => postJson(...args) }));

import { RecapCard, resetRecapsForTests } from "./RecapCard";

afterEach(cleanup);
beforeEach(() => { postJson.mockReset(); resetRecapsForTests(); });

test("shows the recap for a campaign you come back to, and can be dismissed", async () => {
  postJson.mockResolvedValue({ recap: "Previously, you fled the guards into the crowd." });
  render(<RecapCard campaignId={3} title="The Shattered Gate" />);
  expect(await screen.findByText("Previously, you fled the guards into the crowd.")).toBeInTheDocument();
  expect(screen.getByText("Previously on The Shattered Gate")).toBeInTheDocument();
  expect(postJson).toHaveBeenCalledWith("/campaigns/3/recap");
  fireEvent.click(screen.getByRole("button", { name: "Dismiss recap" }));
  expect(screen.queryByText(/fled the guards/)).toBeNull();
});

test("shows nothing while you are still playing", async () => {
  postJson.mockResolvedValue({ recap: null });
  const { container } = render(<RecapCard campaignId={4} title="Grim" />);
  await waitFor(() => expect(postJson).toHaveBeenCalled());
  expect(container).toBeEmptyDOMElement();
});

test("asks only once per campaign while the app is open", async () => {
  postJson.mockResolvedValue({ recap: "Previously, things happened." });
  const { unmount } = render(<RecapCard campaignId={5} title="A" />);
  await screen.findByText("Previously, things happened.");
  unmount();
  render(<RecapCard campaignId={5} title="A" />);
  await screen.findByText("Previously, things happened.");
  expect(postJson).toHaveBeenCalledTimes(1);
});

test("a failed request just shows nothing", async () => {
  postJson.mockRejectedValue(new Error("offline"));
  const { container } = render(<RecapCard campaignId={6} title="B" />);
  await waitFor(() => expect(postJson).toHaveBeenCalled());
  expect(container).toBeEmptyDOMElement();
});
