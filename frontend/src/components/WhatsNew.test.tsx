// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { CHANGELOG, unseen } from "../lib/changelog";
import version from "../../../version.json";
import { WhatsNew } from "./WhatsNew";

afterEach(cleanup);
beforeEach(() => window.localStorage.clear());

test("the changelog's newest entry is the version being released", () => {
  expect(CHANGELOG[0]?.version).toBe(version.version);
});

test("only versions after the one you last saw are listed", () => {
  expect(unseen("0.90.9").map((entry) => entry.version)).toEqual(["1.81.0", "1.80.0", "1.79.0", "1.78.0", "1.77.0", "1.76.0", "1.75.0", "1.74.0", "1.73.0", "1.72.0", "1.71.0", "1.70.0", "1.69.0", "1.68.0", "1.67.0", "1.66.0", "1.65.0", "1.64.0", "1.63.0", "1.62.1", "1.62.0", "1.61.0", "1.60.0", "1.59.0", "1.58.0", "1.57.0", "1.56.0", "1.55.0", "1.54.0", "1.53.0", "1.52.0", "1.51.0", "1.50.0", "1.49.0", "1.48.0", "1.47.0", "1.46.0", "1.45.0", "1.44.0", "1.43.0", "1.42.0", "1.41.0", "1.40.0", "1.39.0", "1.38.0", "1.37.0", "1.36.0", "1.35.0", "1.34.0", "1.33.0", "1.32.0", "1.31.0", "1.30.0", "1.29.1", "1.29.0", "1.28.0", "1.27.6", "1.27.5", "1.27.4", "1.27.3", "1.27.2", "1.27.1", "1.27.0", "1.26.9", "1.26.8", "1.26.7", "1.26.6", "1.26.5", "1.26.4", "1.26.3", "1.26.2", "1.26.1", "1.26.0", "1.25.5", "1.25.4", "1.25.3", "1.25.2", "1.25.1", "1.25.0", "1.24.0", "1.23.0", "1.22.1", "1.22.0", "1.21.1", "1.21.0", "1.20.0", "1.19.1", "1.19.0", "1.18.0", "1.17.0", "1.16.0", "1.15.0", "1.14.0", "1.13.0", "1.12.1", "1.12.0", "1.11.1", "1.11.0", "1.10.0", "1.9.0", "1.8.0", "1.7.0", "1.6.0", "1.5.0", "1.4.0", "1.3.0", "1.2.0", "1.1.0", "1.0.0", "0.99.4", "0.99.3", "0.99.2", "0.99.1", "0.99.0", "0.98.5", "0.98.4", "0.98.3", "0.98.2", "0.98.1", "0.98.0", "0.97.1", "0.97.0", "0.96.9", "0.96.8", "0.96.7", "0.96.6", "0.96.5", "0.96.4", "0.96.3", "0.96.2", "0.96.1", "0.96.0", "0.95.2", "0.95.1", "0.95.0", "0.94.1", "0.94.0", "0.93.3", "0.93.2", "0.93.1", "0.93.0", "0.92.4", "0.92.3", "0.92.2", "0.92.1", "0.92.0", "0.91.1", "0.91.0"]);
  expect(unseen(CHANGELOG[0]!.version)).toEqual([]);
});

test("a returning player sees what changed once, then never again", () => {
  window.localStorage.setItem("tavernlight.seenVersion", CHANGELOG[3]!.version);
  const { unmount } = render(<WhatsNew hasCampaigns />);
  expect(screen.getByRole("dialog", { name: "What's new in Tavernlight" })).toBeInTheDocument();
  expect(screen.getByText(CHANGELOG[2]!.title)).toBeInTheDocument();
  expect(screen.queryByText(CHANGELOG[3]!.title)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Got it" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  unmount();
  render(<WhatsNew hasCampaigns />);
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("someone who played before this window existed sees everything since 0.2.0", async () => {
  const { default: userEvent } = await import("@testing-library/user-event");
  render(<WhatsNew hasCampaigns />);
  await userEvent.click(screen.getByRole("button", { name: /^Show \d+ older updates$/ }));
  expect(screen.getByText("A fairer GM")).toBeInTheDocument();
});

test("tells the app while it is open, so other windows can wait", () => {
  window.localStorage.setItem("tavernlight.seenVersion", "0.14.1");
  const onOpenChange = vi.fn();
  render(<WhatsNew hasCampaigns onOpenChange={onOpenChange} />);
  expect(onOpenChange).toHaveBeenLastCalledWith(true);
  fireEvent.click(screen.getByRole("button", { name: "Got it" }));
  expect(onOpenChange).toHaveBeenLastCalledWith(false);
});

test("a brand-new player is not shown a history lesson", () => {
  render(<WhatsNew hasCampaigns={false} />);
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(window.localStorage.getItem("tavernlight.seenVersion")).toBe(CHANGELOG[0]!.version);
});

test("a long list shows the newest eight first, with the rest a click away", async () => {
  const { default: userEvent } = await import("@testing-library/user-event");
  localStorage.setItem("tavernlight.seenVersion", "0.2.0");
  render(<WhatsNew hasCampaigns />);
  const total = unseen("0.2.0").length;
  expect(total).toBeGreaterThan(8);
  expect(screen.getByText(`${total} updates since you last played`)).toBeInTheDocument();
  expect(document.querySelectorAll(".whats-new-list section:not(.whats-new-older)")).toHaveLength(8);
  expect(screen.getByText(/A fairer GM/)).toBeInTheDocument(); // older titles are listed in one line
  await userEvent.click(screen.getByRole("button", { name: `Show ${total - 8} older updates` }));
  expect(document.querySelectorAll(".whats-new-list section")).toHaveLength(total);
});
