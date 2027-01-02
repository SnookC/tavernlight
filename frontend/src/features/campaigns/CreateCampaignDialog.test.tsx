// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";

import { CreateCampaignDialog, type CampaignDraft } from "./CreateCampaignDialog";

afterEach(cleanup);

function Harness() {
  const [draft, setDraft] = useState<CampaignDraft>({
    title: "The Shattered Gate",
    setting: "A frontier city above sealed ruins.",
    tone: "tense heroic fantasy"
  });
  return <CreateCampaignDialog
    draft={draft}
    heroes={[]}
    lore={[]}
    protagonistId={null}
    companionIds={[]}
    selectedLoreIds={[]}
    creating={false}
    onDraftChange={setDraft}
    onSelectProtagonist={vi.fn()}
    onToggleCompanion={vi.fn()}
    onToggleLore={vi.fn()}
    onCancel={() => undefined}
    onConfirm={vi.fn()}
  />;
}

test("typing controlled campaign fields does not return focus to the close button", async () => {
  const user = userEvent.setup();
  render(<Harness />);
  const title = screen.getByRole("textbox", { name: "Campaign title" });
  const tone = screen.getByRole("textbox", { name: "Tone" });
  const setting = screen.getByRole("textbox", { name: "Setting brief" });

  expect(title).toHaveFocus();
  await user.clear(title);
  await user.type(title, "Moonfall Keep");
  expect(title).toHaveFocus();
  expect(title).toHaveValue("Moonfall Keep");

  await user.clear(tone);
  await user.type(tone, "eerie mystery");
  expect(tone).toHaveFocus();
  await user.clear(setting);
  await user.type(setting, "A flooded citadel wakes beneath the marsh.");
  expect(setting).toHaveFocus();
});

test("picking an adventure sets it on the campaign and names the campaign after the book", async () => {
  const user = userEvent.setup();
  const seen: CampaignDraft[] = [];
  function AdventureHarness() {
    const [draft, setDraft] = useState<CampaignDraft>({ title: "The Shattered Gate", setting: "A city.", tone: "grim" });
    return <CreateCampaignDialog draft={draft} heroes={[]} protagonistId={null} companionIds={[]} selectedLoreIds={[]}
      lore={[
        { id: 4, filename: "Monster Manual.pdf", status: "ready", chunks: 1, size_bytes: 1, page_count: 1, attempts: 1, embed_model: "", created_at: "", updated_at: "", error: null },
        { id: 7, filename: "Lost Mine of Phandelver.pdf", status: "ready", chunks: 1, size_bytes: 1, page_count: 1, attempts: 1, embed_model: "", created_at: "", updated_at: "", error: null, adventure_status: "building", adventure_done: 3, adventure_total: 20 }
      ]}
      creating={false} onDraftChange={(next) => { seen.push(next); setDraft(next); }}
      onSelectProtagonist={vi.fn()} onToggleCompanion={vi.fn()} onToggleLore={vi.fn()} onCancel={() => undefined} onConfirm={vi.fn()} />;
  }
  render(<AdventureHarness />);
  const picker = screen.getByRole("combobox", { name: "Play a published adventure" });
  expect(Array.from((picker as HTMLSelectElement).options).map((option) => option.textContent)).toEqual([
    "None: free play", "Lost Mine of Phandelver"
  ]);
  await user.selectOptions(picker, "7");
  expect(seen.at(-1)).toMatchObject({ adventure_document_id: 7, title: "Lost Mine of Phandelver" });
});

test("stuck for a world? Try another idea fills in a fresh title, tone and setting", async () => {
  const { SETTING_IDEAS } = await import("../../lib/settingIdeas");
  render(<Harness />);
  await userEvent.click(screen.getByRole("button", { name: "Try another idea" }));
  const title = (screen.getByLabelText("Campaign title") as HTMLInputElement).value;
  const idea = SETTING_IDEAS.find((entry) => entry.title === title);
  expect(idea).toBeDefined();
  expect(screen.getByLabelText("Tone")).toHaveValue(idea!.tone);
  expect(screen.getByLabelText("Setting brief")).toHaveValue(idea!.setting);
  await userEvent.click(screen.getByRole("button", { name: "Try another idea" }));
  expect((screen.getByLabelText("Campaign title") as HTMLInputElement).value).not.toBe(title);
  expect(SETTING_IDEAS.length).toBeGreaterThanOrEqual(10);
});

test("the ten beginnings that are ready lie there to be picked", async () => {
  const { OPEN_IDEAS } = await import("../../lib/settingIdeas");
  expect(OPEN_IDEAS).toHaveLength(10);
  render(<Harness />);
  const shelf = screen.getByRole("group", { name: "Ten beginnings that are ready" });
  expect(shelf.querySelectorAll("button")).toHaveLength(10);
  expect(screen.getByText(/the GM works out what's really going on/)).toBeInTheDocument();
  const pick = screen.getByRole("button", { name: "Low Tide" });
  await userEvent.click(pick);
  expect(pick).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByLabelText("Campaign title")).toHaveValue("Low Tide");
  expect(screen.getByLabelText("Setting brief")).toHaveValue(OPEN_IDEAS[3]!.setting);
  expect(screen.getByText(/only the GM knows/)).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Setting brief"), " And it rains.");
  expect(pick).toHaveAttribute("aria-pressed", "false");
});
