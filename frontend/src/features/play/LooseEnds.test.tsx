// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { CampaignDetail } from "../../types";
import { LooseEnds, looseEnds } from "./LooseEnds";

afterEach(cleanup);
const quest = (id: number, title: string, status = "active") => ({ id, title, status, objective: "" });
const detail = (more: Record<string, unknown> = {}) => ({ quests: [], ...more }) as unknown as CampaignDetail;
const inn = { key: "inn", title: "The Second-Best Inn", who: "Hob", price: 1000, weekly: 50, trouble: "guests leave in the night", mend: 100, sells_for: 500 };

it("puts money owed and trouble first, and leaves out what is over", () => {
  const ends = looseEnds(detail({
    quests: [quest(1, "Investigate the ghost"), quest(2, "Banish the ghost"), quest(3, "Find Tam", "complete"), quest(4, "Under the Mill")],
    mysteries: [{ title: "Investigate the ghost", clues: ["A lantern."], left: 0, truth: "" }, { title: "Banish the ghost", clues: ["A lantern."], left: 0, truth: "" }],
    jobs: { in_town: true, full: false, offers: [], taken: [{ title: "Under the Mill", who: "Wat Pickering", pay: 90, spot: "the old mill" }], owed: [{ title: "A Letter", who: "Calla Wren", pay: 1095 }] },
    fortune: { holdings: { weekly: 0, owned: [inn], for_sale: [] }, letter: { name: "Mother Tansy", says: "", more: 0, answers: [] } }
  }));
  expect(ends.map((end) => end.key)).toEqual(["owed:A Letter", "trouble:inn", "job:Under the Mill", "quest:1", "letter"]);
  expect(ends[0]!.what).toContain("1,095 gp");
  expect(ends[3]!.what).toContain("you know enough to settle it");
});

it("fills in the move, or opens the panel", async () => {
  const onMove = vi.fn();
  render(<LooseEnds onMove={onMove} detail={detail({
    jobs: { in_town: true, full: false, offers: [], taken: [], owed: [{ title: "A Letter", who: "Calla Wren", pay: 95 }] },
    fortune: { holdings: { weekly: 0, owned: [inn], for_sale: [] } }
  })} />);
  await userEvent.click(screen.getByRole("button", { name: /Collect it/ }));
  expect(onMove).toHaveBeenCalledWith("I go to Calla Wren, tell them the job is done, and ask for my pay.");
  await userEvent.click(screen.getByRole("button", { name: /See to it/ }));
  expect(onMove).toHaveBeenCalledTimes(1);
});

it("isn't there when there is nothing to do, and never runs on", () => {
  const { container, rerender } = render(<LooseEnds detail={detail()} onMove={vi.fn()} />);
  expect(container.textContent).toBe("");
  rerender(<LooseEnds onMove={vi.fn()} detail={detail({ quests: [quest(1, "A plain quest")], jobs: { in_town: true, full: false, offers: [], taken: [], owed: Array.from({ length: 9 }, (_, n) => ({ title: `Job ${n}`, who: "Wat", pay: 5 })) } })} />);
  expect(screen.getAllByRole("listitem")).toHaveLength(6);
  expect(screen.getByText(/And 3 more/)).toBeTruthy();
});
