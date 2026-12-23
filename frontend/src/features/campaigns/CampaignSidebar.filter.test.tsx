// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Campaign } from "../../types";
import { CampaignSidebar } from "./CampaignSidebar";

function campaign(id: number, title: string): Campaign {
  return { id, title, tone: "heroic fantasy", updated_at: "2026-12-01T00:00:00Z", archived_at: null } as unknown as Campaign;
}

function rail(campaigns: Campaign[]) {
  return render(<CampaignSidebar campaigns={campaigns} activeId={null} collapsed={false}
    onSelect={vi.fn()} onCreate={vi.fn()} onToggleCollapsed={vi.fn()} onRestore={vi.fn()} />);
}

afterEach(cleanup);

describe("finding a campaign in a long list", () => {
  it("has no search box for a short list", () => {
    rail([campaign(1, "The Shattered Gate"), campaign(2, "Ash Road")]);
    expect(screen.queryByRole("searchbox", { name: /find a campaign/i })).toBeNull();
  });

  it("filters a long list by title as you type", () => {
    const many = Array.from({ length: 12 }, (_, n) => campaign(n + 1, `Tale ${n + 1}`));
    rail([...many, campaign(99, "The Shattered Gate")]);
    fireEvent.change(screen.getByRole("searchbox", { name: /find a campaign/i }), { target: { value: "shattered" } });
    expect(screen.getByRole("button", { name: /The Shattered Gate/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Tale 3/ })).toBeNull();
    fireEvent.change(screen.getByRole("searchbox", { name: /find a campaign/i }), { target: { value: "zzz" } });
    expect(screen.getByText(/no campaign matches/i)).toBeInTheDocument();
  });
});
