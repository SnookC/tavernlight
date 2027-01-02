// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, expect, test, vi } from "vitest";
import type { ReadyStory } from "../../types";
import { AdventureDialog } from "../play/AdventureDialog";
import { AdventureRow } from "../play/AdventureRow";
import { CreateCampaignDialog, type CampaignDraft } from "./CreateCampaignDialog";
import { StoryShelf } from "./StoryShelf";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const story = (number: number, title: string, more: Partial<ReadyStory> = {}): ReadyStory => ({
  number, title, tone: "warm", setting: `The place of ${title}.`, kind: "mystery", level: number, blurb: `About ${title}.`,
  parts: 7, finished: false, ...more
});
const SHELF = [story(1, "The Shattered Gate"), story(2, "Salt and Lanterns", { finished: true })];

function NewCampaign({ seen }: { seen: CampaignDraft[] }) {
  const [draft, setDraft] = useState<CampaignDraft>({ title: "The Shattered Gate", setting: "A city.", tone: "tense", adventure_story: 1 });
  seen.push(draft);
  return <CreateCampaignDialog draft={draft} heroes={[]} lore={[]} protagonistId={null} companionIds={[]} selectedLoreIds={[]}
    creating={false} onDraftChange={setDraft} onSelectProtagonist={vi.fn()} onToggleCompanion={vi.fn()} onToggleLore={vi.fn()}
    onCancel={vi.fn()} onConfirm={vi.fn()} />;
}

test("a new campaign starts on the shelf, and a book fills in the title, tone and setting", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(SHELF), { headers: { "Content-Type": "application/json" } })));
  const seen: CampaignDraft[] = [];
  const { container } = render(<NewCampaign seen={seen} />);
  expect(await screen.findByRole("radio", { name: /The Shattered Gate/ })).toBeChecked();
  await userEvent.click(screen.getByRole("radio", { name: /Salt and Lanterns.*finished before/ }));
  expect(seen.at(-1)).toMatchObject({ title: "Salt and Lanterns", setting: "The place of Salt and Lanterns.", adventure_story: 2 });
  const { axe } = await import("vitest-axe");
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: /My own idea/ }));
  expect(seen.at(-1)!.adventure_story).toBeNull();
  // One of the ten beginnings lies there, and the one that's changed is still there after a look at the shelf.
  const { OPEN_IDEAS } = await import("../../lib/settingIdeas");
  expect(OPEN_IDEAS.map((idea) => idea.setting)).toContain(seen.at(-1)!.setting);
  await userEvent.type(screen.getByRole("textbox", { name: "Setting brief" }), " And it rains.");
  const own = seen.at(-1)!.setting;
  await userEvent.click(screen.getByRole("button", { name: /Ready-made adventure/ }));
  expect(seen.at(-1)).toMatchObject({ adventure_story: 2, start_level: 2 });
  await userEvent.click(screen.getByRole("button", { name: /My own idea/ }));
  expect(screen.getByRole("textbox", { name: "Setting brief" })).toHaveValue(own);
  await userEvent.click(screen.getByRole("button", { name: /Ready-made adventure/ }));
  expect(seen.at(-1)).toMatchObject({ adventure_story: 2, start_level: 2 });
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  const level = screen.getByRole("combobox", { name: /^Starting level/ });
  expect(level).toHaveValue("2");
  await userEvent.selectOptions(level, "1");
  expect(screen.getByText(/best from level 2, but its foes will be matched/)).toBeInTheDocument();
  await userEvent.selectOptions(level, "5");
  expect(screen.getByText(/begins at level 5, with gold and magic items/)).toBeInTheDocument();
  expect(seen.at(-1)!.start_level).toBe(5);
});

test("taking up an adventure in the middle of a campaign", async () => {
  const onTakeUp = vi.fn(async () => undefined);
  const onClose = vi.fn();
  const { container } = render(<AdventureDialog playing={1} leaving="The Shattered Gate" load={async () => SHELF} onTakeUp={onTakeUp} onClose={onClose} />);
  expect(await screen.findByRole("radio", { name: /The Shattered Gate.*playing now/ })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Begin" })).toBeDisabled();
  await userEvent.click(screen.getByRole("radio", { name: /Salt and Lanterns/ }));
  expect(screen.getByRole("note")).toHaveTextContent("leaves The Shattered Gate unfinished");
  const { axe } = await import("vitest-axe");
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: "Begin Salt and Lanterns" }));
  expect(onTakeUp).toHaveBeenCalledWith(2);
  await waitFor(() => expect(onClose).toHaveBeenCalled());
});

test("an adventure that can't be taken up says why and stays open", async () => {
  const onClose = vi.fn();
  render(<AdventureDialog playing={null} leaving={null} load={async () => SHELF}
    onTakeUp={async () => { throw new Error("Finish the fight first."); }} onClose={onClose} />);
  await userEvent.click(await screen.findByRole("radio", { name: /Salt and Lanterns/ }));
  await userEvent.click(screen.getByRole("button", { name: "Begin Salt and Lanterns" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Finish the fight first.");
  expect(onClose).not.toHaveBeenCalled();
});

test("the Journal says how far along you are, and turns the page after a second click", async () => {
  const onTurnThePage = vi.fn(async () => undefined);
  const onChoose = vi.fn();
  render(<AdventureRow adventure={{ book: "The Shattered Gate", pull: "normal", story: 1, part: 3, parts: 7, finished: false }}
    onTurnThePage={onTurnThePage} onChoose={onChoose} />);
  expect(screen.getByText("part 3 of 7")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Is the story stuck?" }));
  expect(onTurnThePage).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Go on to the next part" }));
  expect(onTurnThePage).toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Choose another adventure" }));
  expect(onChoose).toHaveBeenCalled();
});

test("free play offers the shelf, and a finished tale has nothing left to steer", () => {
  render(<AdventureRow adventure={null} onChoose={vi.fn()} />);
  expect(screen.getByText("Free play")).toBeInTheDocument();
  cleanup();
  render(<AdventureRow adventure={{ book: "Salt and Lanterns", pull: "firm", story: 2, part: 6, parts: 6, finished: true }} onChoose={vi.fn()} onTurnThePage={vi.fn()} />);
  expect(screen.queryByRole("combobox")).toBeNull();
  expect(screen.getByRole("button", { name: "Choose an adventure" })).toBeInTheDocument();
});

test("the shelf can be narrowed down to a mood", async () => {
  const shelf = [story(1, "The Shattered Gate", { moods: ["Mystery", "Dungeon"] }), story(22, "The Goose War", { moods: ["Funny"] })];
  const { container } = render(<StoryShelf stories={shelf} chosen={1} onChoose={vi.fn()} />);
  expect(screen.queryByText(/Chosen so far/)).toBeNull();
  expect(screen.getAllByRole("radio")).toHaveLength(2);
  await userEvent.click(screen.getByRole("button", { name: "Funny" }));
  expect(screen.getByRole("button", { name: "Funny" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("radio", { name: /The Goose War/ })).toBeInTheDocument();
  expect(screen.queryByRole("radio", { name: /The Shattered Gate/ })).toBeNull();
  expect(screen.getByText("Chosen so far: The Shattered Gate.")).toBeInTheDocument();
  const { axe } = await import("vitest-axe");
  expect((await axe(container)).violations).toEqual([]);
  await userEvent.click(screen.getByRole("button", { name: "All" }));
  expect(screen.getAllByRole("radio")).toHaveLength(2);
});
