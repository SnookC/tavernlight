// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { CampaignSettings } from "./App";
import type { Campaign } from "./types";

test("the story can be downloaded as a readable book", async () => {
  const onStory = vi.fn(async () => undefined);
  const campaign = { id: 1, title: "The Shattered Gate" } as Campaign;
  render(<CampaignSettings campaign={campaign} onRename={vi.fn()} onArchive={vi.fn()} onExport={vi.fn()} onStory={onStory} />);
  expect(screen.getByText("Download story")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Download .md" }));
  expect(onStory).toHaveBeenCalledOnce();
});

test("deleting a campaign asks you to type its name first", async () => {
  const { cleanup } = await import("@testing-library/react");
  cleanup();
  const onDelete = vi.fn(async () => undefined);
  const campaign = { id: 1, title: "The Shattered Gate" } as Campaign;
  render(<CampaignSettings campaign={campaign} onRename={vi.fn()} onArchive={vi.fn()} onExport={vi.fn()} onDelete={onDelete} />);
  await userEvent.click(screen.getByRole("button", { name: "Delete..." }));
  const confirm = screen.getByRole("button", { name: "Delete for good" });
  expect(confirm).toBeDisabled();
  await userEvent.type(screen.getByLabelText("Type the campaign's name to confirm"), "the shattered gate");
  expect(confirm).toBeEnabled();
  await userEvent.click(confirm);
  expect(onDelete).toHaveBeenCalledOnce();
});
