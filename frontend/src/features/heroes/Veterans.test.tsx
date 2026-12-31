// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { Hero } from "../../types";
import { CreateCampaignDialog } from "../campaigns/CreateCampaignDialog";
import { HeroManager } from "./HeroManager";

vi.mock("../../lib/api", async (real) => ({ ...(await real<Record<string, unknown>>()), getJson: vi.fn().mockResolvedValue([]) }));
afterEach(cleanup);

const cora = {
  id: 4, name: "Cora Thistledown", ancestry: "Halfling", character_class: "Rogue", backstory: "She counts.", level: 20,
  inventory_json: '["16483 gp"]', resources_json: '{"veteran":{"of":"Salt and Lanterns","of_id":2}}',
  strength: 8, dexterity: 20, constitution: 14, intelligence: 12, wisdom: 10, charisma: 18
} as unknown as Hero;

it("lets only the name and the backstory of a veteran be changed", async () => {
  render(<HeroManager heroes={[cora]} onCreate={vi.fn()} onUpdate={vi.fn()} onDelete={vi.fn()} />);
  expect(screen.getByText("Halfling Rogue, level 20, from Salt and Lanterns")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Edit Cora Thistledown" }));
  expect(screen.getByText(/only the name and the backstory can be changed/)).toBeInTheDocument();
  expect(screen.getByLabelText("Hero name")).toHaveValue("Cora Thistledown");
  expect(screen.queryByLabelText("Background")).not.toBeInTheDocument();
  expect(screen.queryByText(/Starting inventory/)).not.toBeInTheDocument();
});

it("begins a campaign no lower than the veteran's own level", async () => {
  render(<CreateCampaignDialog draft={{ title: "On", setting: "x", tone: "y" }} heroes={[cora]} lore={[]} protagonistId={4} companionIds={[]}
    selectedLoreIds={[]} creating={false} onDraftChange={vi.fn()} onSelectProtagonist={vi.fn()} onToggleCompanion={vi.fn()} onToggleLore={vi.fn()} onCancel={vi.fn()} onConfirm={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: /Continue/ }));
  const level = screen.getByLabelText(/Starting level/) as HTMLSelectElement;
  expect(level.value).toBe("20");
  expect(level.options).toHaveLength(1);
  expect(screen.getByText(/comes from Salt and Lanterns at level 20/)).toBeInTheDocument();
});
