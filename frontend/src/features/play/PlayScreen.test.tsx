// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, within, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { axe } from "vitest-axe";
import { afterEach, describe, expect, test, vi } from "vitest";

import type { CampaignDetail } from "../../types";
import { initialPlayState } from "./state";
import type { PlayState } from "./state";
import { PlayScreen } from "./PlayScreen";

afterEach(() => { cleanup(); localStorage.clear(); });

const detail: CampaignDetail = {
  campaign: {
    id: 1,
    title: "The Gate",
    setting: "A sealed ruin",
    tone: "heroic",
    milestone_points: 0,
    created_at: "2026-08-21T00:00:00Z",
    updated_at: "2026-08-21T00:00:00Z",
    archived_at: null
  },
  characters: [],
  turns: [{
    id: 1,
    campaign_id: 1,
    speaker: "DM",
    content: "The gate waits in silence.",
    created_at: "2026-08-21T00:00:00Z"
  }],
  world_state: {
    id: 1,
    campaign_id: 1,
    current_location: "Old Gate",
    active_objective: "Enter",
    scene_summary: "The gate is sealed.",
    choices_json: "[]",
    facts_json: "[]",
    npcs_json: "[]",
    updated_at: "2026-08-21T00:00:00Z"
  },
  choices: [],
  pending_roll: null,
  recoverable_operation: null,
  opening: { status: "complete", idempotency_key: null, error: null, retryable: false },
  last_roll: null,
  encounter: null,
  quests: [{ id: 1, title: "Open the Gate", objective: "Find the key", status: "active", milestone_reward: 1 }],
  turn_page: { has_more: true, next_cursor: "cursor", limit: 20 }
};

function renderScreen(
  mutationPending: string | null,
  streaming = false,
  stateOverrides: Partial<PlayState> = {},
  utilityDrawer: "party" | "journal" | null = mutationPending ? "journal" : null,
  screenDetail: CampaignDetail = detail,
  extraProps: Record<string, unknown> = {}
) {
  return render(
    <PlayScreen
      detail={screenDetail}
      state={{
        ...initialPlayState,
        phase: streaming ? "generating" : "ready",
        streaming,
        draft: streaming ? "The gate begins to open." : "",
        statusMessage: streaming ? "The DM is shaping the scene..." : "Ready",
        ...stateOverrides
      }}
      mutationPending={mutationPending}
      onSetAction={vi.fn()}
      onSubmitAction={vi.fn(async () => undefined)}
      onSubmitCombatAction={vi.fn(async () => undefined)}
      onResolvePendingRoll={vi.fn(async () => undefined)}
      onGenerateOpening={vi.fn(async () => undefined)}
      onRetry={vi.fn(async () => undefined)}
      onCancel={vi.fn()}
      onClearError={vi.fn()}
      onLoadOlderTurns={vi.fn(async () => undefined)}
      onRest={vi.fn(async () => undefined)}
      onCompleteQuest={vi.fn(async () => undefined)}
      onCreateCampaign={vi.fn()}
      onOpenParty={vi.fn()}
      onOpenJournal={vi.fn()}
      utilityDrawer={utilityDrawer}
      onCloseUtilityDrawer={vi.fn()}
      maxActionChars={2_000}
      successor={{ heroes: [{ id: 9, name: "Brin", ancestry: "Elf", character_class: "Rogue", level: 1 } as never],
        onChoose: vi.fn(async () => undefined), onOpenHeroes: vi.fn() }}
      {...extraProps}
    />
  );
}

describe("PlayScreen after the hero dies", () => {
  test("replaces the action box with the successor picker", () => {
    renderScreen(null, false, {}, null, {
      ...detail,
      opening: { ...detail.opening, status: "complete" },
      needs_successor: true,
      fallen: [{ name: "Ash", ancestry: "Human", character_class: "Fighter", level: 2, role: "protagonist",
        cause: "Killed by wolves.", place: "Wolf Hollow", died_at: "2026-12-18T20:00:00Z" }]
    });
    expect(screen.getByRole("heading", { name: "Ash has fallen" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Brin/ })).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  test("lists fallen heroes in the party drawer", () => {
    renderScreen(null, false, {}, "party", {
      ...detail,
      fallen: [{ name: "Ash", ancestry: "Human", character_class: "Fighter", level: 2, role: "protagonist",
        cause: "Killed by wolves.", place: "Wolf Hollow", died_at: "2026-12-18T20:00:00Z" }]
    });
    expect(screen.getByRole("heading", { name: "Fallen" })).toBeInTheDocument();
    expect(screen.getByText(/Killed by wolves\./)).toBeInTheDocument();
  });
});

describe("PlayScreen recovery and accessibility", () => {
  test("shows an opening loader instead of an empty action prompt", () => {
    renderScreen(
      null,
      true,
      {
        draft: "",
        retry: { kind: "opening", campaignId: 1, idempotencyKey: "opening-test-key" }
      },
      null,
      {
        ...detail,
        turns: [],
        opening: { status: "processing", idempotency_key: "opening-test-key", error: null, retryable: false }
      }
    );
    expect(screen.getByLabelText("Opening scene generation")).toHaveTextContent(
      "The Dungeon Master is setting the stage"
    );
    expect(screen.queryByText("Describe what your character does to begin.")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Describe your character action")).not.toBeInTheDocument();
  });

  test("keeps token narration outside live regions", () => {
    const { container } = renderScreen(null, true);
    expect(container.querySelector(".scene-viewport")).not.toHaveAttribute("aria-live");
    expect(container.querySelector(".context-strip")).not.toHaveAttribute("aria-live");
    expect(container.querySelector(".status-pill")).toHaveAttribute("aria-live", "polite");
  });

  test("the hero's AC counts magic armour", () => {
    renderScreen(null, false, {}, null, {
      ...detail,
      characters: [{
        id: 2, campaign_id: 1, role: "protagonist", name: "Mira Voss",
        ancestry: "Human", character_class: "Rogue", backstory: "A scout.", level: 1,
        strength: 10, dexterity: 16, constitution: 12,
        intelligence: 12, wisdom: 12, charisma: 10, max_hp: 9, current_hp: 9,
        armor_class: 14, speed: 30, skills_json: "[]", saves_json: "[]", spells_json: "[]",
        inventory_json: JSON.stringify(["cloak of protection"]), resources_json: "{}", conditions_json: "[]"
      }]
    });
    expect(screen.getByRole("region", { name: "Campaign status" })).toHaveTextContent("Mira Voss · 9/9 HP · AC 15");
  });

  test("shows campaign context in one readable status strip", () => {
    renderScreen(null, false, {}, null, {
      ...detail,
      characters: [{
        id: 2, campaign_id: 1, role: "protagonist", name: "Mira Voss",
        ancestry: "Human", character_class: "Rogue", backstory: "A scout.", level: 1,
        strength: 10, dexterity: 16, constitution: 12,
        intelligence: 12, wisdom: 12, charisma: 10, max_hp: 9, current_hp: 9,
        armor_class: 14, speed: 30, skills_json: "[]", saves_json: "[]", spells_json: "[]",
        inventory_json: "[]", resources_json: "{}", conditions_json: "[]"
      }]
    });
    const strip = screen.getByRole("region", { name: "Campaign status" });
    expect(strip).toHaveTextContent("Mira Voss · 9/9 HP · AC 14");
    expect(strip).toHaveTextContent("Old Gate");
    expect(strip).toHaveTextContent("Enter");
  });

  test("uses distinct acting and target states without a disabled combat composer", async () => {
    localStorage.setItem("tavernlight.fightView", "list");
    const user = userEvent.setup();
    const combatDetail: CampaignDetail = {
      ...detail,
      encounter: {
        id: 3, name: "Battle with Bandits", status: "active", round_number: 2,
        current_combatant_id: 10, protagonist_combatant_id: 10,
        recent_events: ["Mira Voss hits Bandit for 6 damage."],
        combatants: [
          { id: 10, character_id: 2, name: "Mira Voss", side: "party", lane: "front",
            initiative: 11, max_hp: 9, current_hp: 9, armor_class: 14, conditions: [],
            death_successes: 0, death_failures: 0, defeated: false },
          { id: 11, character_id: null, name: "Bandit", side: "enemy", lane: "front",
            initiative: 10, max_hp: 11, current_hp: 5, armor_class: 12, conditions: [],
            death_successes: 0, death_failures: 0, defeated: false }
        ],
        legal_actions: [
          { id: "weapon_attack", label: "Weapon Attack", requires_target: true,
            target_type: "enemy", description: "Attack", resource: null },
          { id: "move_lane", label: "Change Lane", requires_target: false,
            target_type: "none", description: "Move", resource: null }
        ]
      }
    };
    renderScreen(null, false, {}, null, combatDetail);
    const mira = screen.getByRole("button", { name: /Mira Voss, 9 of 9 hit points, acting now/ });
    const bandit = screen.getByRole("button", { name: /Bandit, bloodied/ });
    expect(bandit).not.toHaveTextContent("5/11");
    expect(bandit).not.toHaveTextContent("AC 12");
    expect(bandit).toHaveTextContent("Bloodied");
    expect(mira).toHaveAttribute("aria-current", "true");
    expect(mira).toHaveAttribute("aria-pressed", "false");
    expect(bandit).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByLabelText("Describe your character action")).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Change Lane destination" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Weapon Attack/ })).toHaveTextContent("Target: Bandit");
    expect(screen.getByRole("log", { name: "Recent combat results" })).toHaveTextContent(
      "Mira Voss hits Bandit for 6 damage."
    );

    await user.click(mira);
    expect(mira).toHaveAttribute("aria-pressed", "true");
    expect(bandit).toHaveAttribute("aria-pressed", "false");
  });

  test("shows which lasting spell a hero is holding", () => {
    localStorage.setItem("tavernlight.fightView", "list");
    const combatDetail: CampaignDetail = {
      ...detail,
      encounter: {
        id: 3, name: "Battle with Bandits", status: "active", round_number: 1,
        current_combatant_id: 10, protagonist_combatant_id: 10, recent_events: [],
        combatants: [
          { id: 10, character_id: 2, name: "Mira Voss", side: "party", lane: "front",
            initiative: 11, max_hp: 9, current_hp: 9, armor_class: 14, conditions: ["blessed"],
            death_successes: 0, death_failures: 0, defeated: false, concentrating: "Bless" },
          { id: 11, character_id: null, name: "Bandit", side: "enemy", lane: "front",
            initiative: 10, max_hp: 11, current_hp: 11, armor_class: 12, conditions: [],
            death_successes: 0, death_failures: 0, defeated: false, concentrating: null }
        ],
        legal_actions: []
      }
    };
    renderScreen(null, false, {}, null, combatDetail);
    expect(screen.getByRole("button", { name: /Mira Voss/ })).toHaveTextContent("Holding Bless");
    expect(screen.getByRole("button", { name: /Bandit/ })).not.toHaveTextContent("Holding");
  });

  test("disables duplicate auxiliary mutations and exposes pending labels", () => {
    renderScreen("history");
    expect(screen.getByRole("button", { name: "Loading..." })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Short Rest" })).toBeDisabled();
  });

  test("has no automated accessibility violations in the stable state", async () => {
    const { container } = renderScreen(null);
    const result = await axe(container);
    expect(result.violations).toEqual([]);
  });

  test("a question typed as a move waits for who it's meant for", () => {
    const onSubmitAction = vi.fn(async () => undefined);
    const asked = "Can I turn into a bird?";
    renderScreen(null, false, { action: asked }, null, detail, { onSubmitAction, onAskGm: vi.fn(async () => "No.") });
    fireEvent.click(screen.getByRole("button", { name: "Send action" }));
    expect(onSubmitAction).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Ask the GM" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Say it in the story" }));
    expect(onSubmitAction).toHaveBeenCalledWith(asked);
  });

  test("a move is sent at once", () => {
    const onSubmitAction = vi.fn(async () => undefined);
    renderScreen(null, false, { action: "I climb the mast" }, null, detail, { onSubmitAction, onAskGm: vi.fn(async () => "No.") });
    fireEvent.click(screen.getByRole("button", { name: "Send action" }));
    expect(onSubmitAction).toHaveBeenCalledWith("I climb the mast");
  });

  test("the full Journal, with every panel switched on, has no accessibility violations", async () => {
    const noop = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", {
      ...detail,
      safe_place: true,
      npcs: [{ name: "Holt", attitude: "hostile", note: "you punched him" }],
      factions: [{ name: "City Watch", attitude: "wary", notes: ["you ran"] }],
      table_talk: [{ question: "Q?", answer: "A." }],
      world_state: { ...detail.world_state, facts_json: JSON.stringify(["The gate is shut"]) },
      pinned_facts: ["The gate is shut"],
      quests: [{ id: 2, title: "Rescue Sildar", objective: "Free him", status: "active", milestone_reward: 1 }]
    }, {
      onAskGm: noop, onEditFacts: noop, onSetWantedMore: noop, onSetHeroGoal: noop, onSetAvoid: noop,
      onSetNotes: noop, onAbandonQuest: noop, onForgetPerson: noop, onDowntime: noop
    });
    const dialog = screen.getByRole("dialog", { name: "Adventure Journal" });
    const result = await axe(dialog);
    expect(result.violations).toEqual([]);
  });

  test("shows a retryable opening error instead of generic narration", () => {
    renderScreen(null, false, {}, null, {
      ...detail,
      turns: detail.turns.filter((turn) => turn.speaker !== "DM"),
      opening: {
        status: "failed",
        idempotency_key: "opening-retry-1",
        error: "The narrator returned no playable text. qwen3.5:9b returned an empty response.",
        retryable: true
      }
    });
    expect(screen.getByRole("alert")).toHaveTextContent("The narrator could not finish");
    expect(screen.getByRole("button", { name: "Retry opening" })).toBeInTheDocument();
    expect(screen.queryByText(/situation shifts/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Describe your character action")).not.toBeInTheDocument();
  });

  test("presents a pending roll as a labelled modal with focused action", () => {
    renderScreen(null, false, {
      phase: "roll_required",
      pendingRoll: {
        id: 4,
        campaign_id: 1,
        action_text: "Inspect the seal",
        formula: "1d20+3",
        ability: "Intelligence",
        skill: "Arcana",
        dc: 13,
        reason: "Understand the old ward.",
        narration: "The runes flare softly.",
        status: "pending"
      }
    });
    expect(screen.getByRole("dialog", { name: "Intelligence (Arcana) check" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Roll Dice" })).toHaveFocus();
  });

  test("blocks rest and quest mutations while a roll is pending", () => {
    renderScreen(null, false, {
      phase: "roll_required",
      pendingRoll: {
        id: 4,
        campaign_id: 1,
        action_text: "Inspect the seal",
        formula: "1d20+3",
        ability: "Intelligence",
        skill: "Arcana",
        dc: 13,
        reason: "Understand the old ward.",
        narration: "",
        status: "pending"
      }
    }, "journal");
    expect(screen.getByRole("button", { name: "Short Rest" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Long Rest" })).toBeDisabled();
  });

  test("keeps the roll outcome and the GM's story hidden until the dice land", () => {
    const roll = { id: 20, pending_roll_id: 5, formula: "1d20+3", rolls: [7], modifier: 3, total: 10,
      dc: 20, outcome: "failure", reason: "Climb the wall" };
    const rollTurns = [...detail.turns,
      { id: 2, campaign_id: 1, speaker: "Player" as const, content: "Climb the wall.", created_at: "2026-08-21T00:00:00Z" },
      { id: 3, campaign_id: 1, speaker: "Roll" as const, content: "1d20+3 -> [7] +3 = 10 vs DC 20: failure", created_at: "2026-08-21T00:00:00Z" },
      { id: 4, campaign_id: 1, speaker: "DM" as const, content: "You slip and fall hard.", created_at: "2026-08-21T00:00:00Z" }];
    const rolling = { lastRoll: roll, rollResult: "1d20+3 = 10 vs DC 20: failure", draft: "You slip" };
    renderScreen(null, true, rolling, null, { ...detail, turns: rollTurns });
    expect(screen.queryByText(/You slip/)).toBeNull();
    expect(screen.queryByText(/vs DC 20/)).toBeNull();
    expect(screen.getByText("Rolling...")).toBeInTheDocument();
    cleanup();

    renderScreen(null, false, { ...rolling, draft: "", landedRollId: 20 }, null, { ...detail, turns: rollTurns });
    expect(screen.getAllByText(/You slip and fall hard/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/vs DC 20/).length).toBeGreaterThan(0);
  });

  test("the party sheet shows inventory as icons", () => {
    renderScreen(null, false, {}, "party", {
      ...detail,
      characters: [{
        id: 2, campaign_id: 1, role: "protagonist", name: "Mira Voss",
        ancestry: "Human", character_class: "Rogue", backstory: "A scout.", level: 1,
        strength: 10, dexterity: 16, constitution: 12,
        intelligence: 12, wisdom: 12, charisma: 10, max_hp: 9, current_hp: 9,
        armor_class: 14, speed: 30, skills_json: "[]", saves_json: "[]", spells_json: "[]",
        inventory_json: JSON.stringify(["shortbow", "healing potion (2)", "15 gp"]),
        resources_json: "{}", conditions_json: "[]"
      }]
    });
    const bag = screen.getByRole("list", { name: "Inventory" });
    expect(within(bag).getAllByRole("button").map((item) => item.getAttribute("aria-label"))).toEqual([
      "Gold pieces: 15", "Shortbow", "Healing potion: 2"
    ]);
  });

  test("the GM runs quests: no self-award button, every quest listed, milestones shown", () => {
    renderScreen(null, false, {}, "journal", {
      ...detail,
      campaign: { ...detail.campaign, milestone_points: 1 },
      quests: [
        { id: 1, title: "Open the Gate", objective: "Find the key", status: "complete", milestone_reward: 1 },
        { id: 2, title: "Rescue Sildar", objective: "Free him from the goblins", status: "active", milestone_reward: 1 },
        { id: 3, title: "Find Cragmaw Castle", objective: "Learn where it lies", status: "active", milestone_reward: 1 }
      ]
    });
    expect(screen.queryByRole("button", { name: "Mark complete" })).toBeNull();
    expect(screen.getByText("Rescue Sildar")).toBeInTheDocument();
    expect(screen.getByText("Find Cragmaw Castle")).toBeInTheDocument();
    expect(screen.getByText("Completed: Open the Gate")).toBeInTheDocument();
    expect(screen.getByText("1 milestone to level 3 (1 earned)")).toBeInTheDocument();
  });

  test("the Journal lists the people you've met and how they feel about you", () => {
    renderScreen(null, false, {}, "journal", {
      ...detail,
      npcs: [
        { name: "Holt", attitude: "hostile", note: "you punched him" },
        { name: "Mara", attitude: "friendly", note: "" }
      ]
    });
    const people = screen.getByRole("list", { name: "People you've met" });
    expect(within(people).getByText("Holt")).toBeInTheDocument();
    expect(within(people).getByText("Hostile")).toHaveClass("attitude-hostile");
    expect(within(people).getByText("you punched him")).toBeInTheDocument();
    expect(within(people).getByText("Friendly")).toHaveClass("attitude-friendly");
  });

  test("downtime is offered in a safe place and spends the chosen days", () => {
    const onDowntime = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", { ...detail, safe_place: true }, { onDowntime });
    fireEvent.click(screen.getByRole("button", { name: "Downtime" }));
    fireEvent.click(screen.getByRole("radio", { name: /Carouse/ }));
    fireEvent.click(screen.getByRole("button", { name: "Spend the days" }));
    expect(onDowntime).toHaveBeenCalledWith("carouse", 1, "");
  });

  test("no downtime out on the road", () => {
    renderScreen(null, false, {}, "journal", { ...detail, safe_place: false }, { onDowntime: vi.fn() });
    expect(screen.queryByRole("button", { name: "Downtime" })).toBeNull();
  });

  test("a quest can be given up after a second click, and failed ones are listed", () => {
    const onAbandonQuest = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", {
      ...detail,
      quests: [
        { id: 2, title: "Rescue Sildar", objective: "Free him", status: "active", milestone_reward: 1 },
        { id: 3, title: "Find the mill", objective: "Look", status: "failed", milestone_reward: 1 }
      ]
    }, { onAbandonQuest });
    fireEvent.click(screen.getByRole("button", { name: "Give up Rescue Sildar" }));
    expect(onAbandonQuest).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, give up Rescue Sildar" }));
    expect(onAbandonQuest).toHaveBeenCalledWith(2);
    expect(screen.getByText("Failed or given up: Find the mill")).toBeInTheDocument();
  });

  test("a quest that went quiet is not a failed one, and can be taken up again", () => {
    const onTakeUpQuest = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", {
      ...detail, quests_aside: [3],
      quests: [
        { id: 3, title: "Investigate the boulder", objective: "Look", status: "failed", milestone_reward: 1 },
        { id: 4, title: "Find the mill", objective: "Look", status: "failed", milestone_reward: 1 }
      ]
    }, { onTakeUpQuest });
    expect(screen.getByText("Failed or given up: Find the mill")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Put away: 1 that went quiet"));
    fireEvent.click(screen.getByRole("button", { name: "Take up again: Investigate the boulder" }));
    expect(onTakeUpQuest).toHaveBeenCalledWith(3);
  });

  test("the player says once how people speak of their hero", () => {
    const onSetSpokenOf = vi.fn(async () => undefined);
    const noop = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", { ...detail, spoken_of: "" }, { onSetSpokenOf, onSetWantedMore: noop, onSetHeroGoal: noop });
    fireEvent.change(screen.getByRole("combobox", { name: /^People speak of .+ as$/ }), { target: { value: "she" } });
    expect(onSetSpokenOf).toHaveBeenCalledWith("she");
  });

  test("the Journal lists groups and how they regard you", () => {
    renderScreen(null, false, {}, "journal", {
      ...detail,
      factions: [{ name: "City Watch", attitude: "hostile", notes: ["you drew steel on a guard", "you fled from a guard"] }]
    });
    const groups = screen.getByRole("list", { name: "Groups and how they regard you" });
    expect(within(groups).getByText("City Watch")).toBeInTheDocument();
    expect(within(groups).getByText("Hostile")).toHaveClass("attitude-hostile");
    expect(within(groups).getByText("you fled from a guard")).toBeInTheDocument();
  });

  test("the player can ask for more of what they enjoy and set their hero's goal", () => {
    const onSetWantedMore = vi.fn(async () => undefined);
    const onSetHeroGoal = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", detail, { onSetWantedMore, onSetHeroGoal });
    fireEvent.change(screen.getByLabelText("More of this, please"), { target: { value: "puzzles" } });
    fireEvent.click(screen.getByRole("button", { name: "Save more of this" }));
    expect(onSetWantedMore).toHaveBeenCalledWith("puzzles");
    fireEvent.change(screen.getByLabelText("My hero's own goal"), { target: { value: "Find Tam" } });
    fireEvent.click(screen.getByRole("button", { name: "Save goal" }));
    expect(onSetHeroGoal).toHaveBeenCalledWith("Find Tam");
  });

  test("the Journal has quick jumps to its sections", () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    renderScreen(null, false, {}, "journal", detail);
    const jumps = screen.getByRole("navigation", { name: "Journal sections" });
    expect(within(jumps).queryByRole("button", { name: "Foes" })).toBeNull(); // nothing faced yet
    fireEvent.click(within(jumps).getByRole("button", { name: "Story" }));
    expect(scrolled).toHaveBeenCalled();
  });

  test("before the first move, the opening can be tried again", () => {
    const onNewOpening = vi.fn(async () => undefined);
    renderScreen(null, false, {}, null, detail, { onNewOpening });
    fireEvent.click(screen.getByRole("button", { name: "Try another opening" }));
    expect(onNewOpening).toHaveBeenCalled();
  });

  test("the latest scene can be told again", () => {
    const onRetell = vi.fn(async () => undefined);
    const answered = { ...detail, turns: [
      { id: 1, campaign_id: 1, speaker: "Player" as const, content: "I knock.", created_at: "2026-08-21T00:00:00Z" },
      { id: 2, campaign_id: 1, speaker: "DM" as const, content: "The gate creaks.", created_at: "2026-08-21T00:00:00Z" }
    ] };
    renderScreen(null, false, {}, null, answered, { onRetell });
    fireEvent.click(screen.getByRole("button", { name: "Tell it again" }));
    expect(onRetell).toHaveBeenCalled();
  });

  test("the latest scene can be told again with a note for the GM", () => {
    const onRetell = vi.fn(async () => undefined);
    const answered = { ...detail, turns: [
      { id: 1, campaign_id: 1, speaker: "Player" as const, content: "I knock.", created_at: "2026-08-21T00:00:00Z" },
      { id: 2, campaign_id: 1, speaker: "DM" as const, content: "The gate creaks.", created_at: "2026-08-21T00:00:00Z" }
    ] };
    renderScreen(null, false, {}, null, answered, { onRetell });
    fireEvent.click(screen.getByRole("button", { name: "With a note" }));
    fireEvent.change(screen.getByLabelText("What should the GM do differently?"), { target: { value: "Less gore" } });
    fireEvent.click(screen.getByRole("button", { name: "Retell with this note" }));
    expect(onRetell).toHaveBeenCalledWith("Less gore");
  });

  test("the latest move can be taken back", () => {
    const onTakeBack = vi.fn(async () => undefined);
    const answered = { ...detail, turns: [
      { id: 1, campaign_id: 1, speaker: "Player" as const, content: "I knock.", created_at: "2026-08-21T00:00:00Z" },
      { id: 2, campaign_id: 1, speaker: "DM" as const, content: "The gate creaks.", created_at: "2026-08-21T00:00:00Z" }
    ] };
    renderScreen(null, false, {}, null, answered, { onTakeBack });
    fireEvent.click(screen.getByRole("button", { name: "Take back my move" }));
    expect(onTakeBack).toHaveBeenCalled();
    cleanup();
    renderScreen(null, false, {}, null, detail, { onTakeBack });
    expect(screen.queryByRole("button", { name: "Take back my move" })).toBeNull();
  });

  test("a move that moved coins can be taken back, and one that the dice decided can't", () => {
    const onTakeBack = vi.fn(async () => undefined);
    const turn = (id: number, speaker: "Player" | "DM" | "System", content: string) =>
      ({ id, campaign_id: 1, speaker, content, created_at: "2026-08-21T00:00:00Z" });
    const paid = { ...detail, stands: "", turns: [
      turn(1, "Player", "I pay her."), turn(2, "DM", "She nods."), turn(3, "System", "You hand over 30 gp.")] };
    renderScreen(null, false, {}, null, paid, { onTakeBack });
    expect(screen.getByRole("button", { name: "Take back my move" })).toBeTruthy();
    cleanup();
    renderScreen(null, false, {}, null, { ...paid, stands: "The dice have had their say in that scene, so it stands." }, { onTakeBack });
    expect(screen.queryByRole("button", { name: "Take back my move" })).toBeNull();
  });

  test("no retelling while the GM is still writing, or for the opening scene", () => {
    renderScreen(null, false, {}, null, detail, { onRetell: vi.fn() });
    expect(screen.queryByRole("button", { name: "Tell it again" })).toBeNull();
    cleanup();
    renderScreen(null, true, {}, null, detail, { onRetell: vi.fn() });
    expect(screen.queryByRole("button", { name: "Tell it again" })).toBeNull();
    cleanup();
    renderScreen(null, false, {}, null, { ...detail, turns: detail.turns.filter((turn) => turn.speaker !== "DM") }, { onRetell: vi.fn() });
    expect(screen.queryByRole("button", { name: "Tell it again" })).toBeNull();
  });

  test("someone recorded by mistake can be taken off the People list", () => {
    const onForgetPerson = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", { ...detail, npcs: [{ name: "Holt", attitude: "hostile", note: "" }] }, { onForgetPerson });
    fireEvent.click(screen.getByRole("button", { name: "Forget Holt" }));
    expect(onForgetPerson).toHaveBeenCalledWith("Holt");
  });

  test("work on a quest from the Journal: it becomes your next move", () => {
    const onSetAction = vi.fn();
    renderScreen(null, false, {}, "journal", { ...detail, quests: [{ id: 3, campaign_id: 1, title: "Clear the mill", objective: "Rats", status: "active", created_at: "", updated_at: "" }] } as unknown as CampaignDetail, { onSetAction });
    fireEvent.click(screen.getByRole("button", { name: "Work on it: Clear the mill" }));
    expect(onSetAction).toHaveBeenCalledWith("I work on the quest: Clear the mill.");
  });

  test("seek someone out from the People list: it becomes your next move", () => {
    const onSetAction = vi.fn();
    renderScreen(null, false, {}, "journal", { ...detail, npcs: [{ name: "Holt", attitude: "friendly", note: "" }] }, { onSetAction });
    fireEvent.click(screen.getByRole("button", { name: "Talk to Holt" }));
    expect(onSetAction).toHaveBeenCalledWith("I seek out Holt to talk.");
  });

  test("no People section before you've met anyone", () => {
    renderScreen(null, false, {}, "journal", { ...detail, npcs: [] });
    expect(screen.queryByRole("list", { name: "People you've met" })).toBeNull();
  });

  test("the Party sheet shows spell slots and actions in plain words", () => {
    renderScreen(null, false, {}, "party", {
      ...detail,
      characters: [{
        id: 3, campaign_id: 1, role: "protagonist", name: "Tobin",
        ancestry: "Dwarf", character_class: "Cleric", backstory: "A priest.", level: 1,
        strength: 12, dexterity: 10, constitution: 14,
        intelligence: 10, wisdom: 16, charisma: 10, max_hp: 10, current_hp: 10,
        armor_class: 16, speed: 25, skills_json: "[]", saves_json: "[]", spells_json: "[]",
        inventory_json: "[]", conditions_json: "[]",
        resources_json: JSON.stringify({ hit_dice: 1, class_actions: ["cure_wounds"], spell_slots: { "1": 1 }, class_uses: {} })
      }]
    });
    expect(screen.getAllByText("1st: 1")[0]).toBeInTheDocument();
    expect(screen.getAllByText("Cure Wounds")[0]).toBeInTheDocument();
    expect(screen.queryByText(/object Object/)).toBeNull();
  });

  test("an inspired hero can roll with Inspiration", async () => {
    const onResolve = vi.fn(async () => undefined);
    const pendingRoll = {
      id: 4, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending" as const
    };
    const hero = {
      id: 3, campaign_id: 1, role: "protagonist" as const, name: "Tobin",
      ancestry: "Dwarf", character_class: "Cleric", backstory: "A priest.", level: 1,
      strength: 12, dexterity: 10, constitution: 14, intelligence: 10, wisdom: 16, charisma: 10,
      max_hp: 10, current_hp: 10, armor_class: 16, speed: 25, skills_json: "[]", saves_json: "[]",
      spells_json: "[]", inventory_json: "[]", conditions_json: "[]",
      resources_json: JSON.stringify({ inspiration: true })
    };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, { ...detail, characters: [hero] },
      { onResolvePendingRoll: onResolve });
    await userEvent.click(screen.getByRole("button", { name: "Roll with Inspiration (advantage)" }));
    expect(onResolve).toHaveBeenCalledWith(true);
  });

  test("no Inspiration button without Inspiration", () => {
    renderScreen(null, false, {
      phase: "roll_required",
      pendingRoll: {
        id: 4, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
        skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending"
      }
    });
    expect(screen.queryByRole("button", { name: /Inspiration/ })).toBeNull();
  });

  test("an adventure campaign lets you set how firmly the GM steers", async () => {
    const onSetPlotPull = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", { ...detail, adventure: { book: "Lost Mine of Phandelver", pull: "normal" } },
      { onSetPlotPull });
    expect(screen.getByText("Lost Mine of Phandelver")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Plot pull" }), "firm");
    expect(onSetPlotPull).toHaveBeenCalledWith("firm");
  });

  test("no plot pull outside a published adventure", () => {
    renderScreen(null, false, {}, "journal", { ...detail, adventure: null });
    expect(screen.queryByRole("combobox", { name: "Plot pull" })).toBeNull();
  });

  test("the Party sheet shows conditions with what they do", () => {
    renderScreen(null, false, {}, "party", {
      ...detail,
      characters: [{
        id: 2, campaign_id: 1, role: "protagonist", name: "Mira Voss",
        ancestry: "Human", character_class: "Rogue", backstory: "A scout.", level: 1,
        strength: 10, dexterity: 16, constitution: 12, intelligence: 12, wisdom: 12, charisma: 10,
        max_hp: 9, current_hp: 4, armor_class: 14, speed: 30, skills_json: "[]", saves_json: "[]",
        spells_json: "[]", inventory_json: "[]", resources_json: "{}", conditions_json: '["poisoned"]'
      }]
    });
    const conditions = screen.getByRole("list", { name: "Mira Voss's conditions" });
    const chip = within(conditions).getByText("Poisoned");
    expect(chip).toHaveAttribute("title", "Poisoned: Disadvantage on your attacks and checks. A short rest ends it.");
  });

  test("the Journal shows the day and time of day", () => {
    renderScreen(null, false, {}, "journal", { ...detail, clock: { day: 3, time: "evening", weather: "light rain" } });
    expect(screen.getAllByText("Day 3 · evening · light rain")).toHaveLength(2); // status strip and Journal
  });

  test("the hero spends a level 4 ability increase on the Party sheet", async () => {
    const onSpendAbilityIncrease = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "party", {
      ...detail,
      characters: [{
        id: 3, campaign_id: 1, role: "protagonist", name: "Tobin",
        ancestry: "Dwarf", character_class: "Cleric", backstory: "A priest.", level: 4,
        strength: 12, dexterity: 10, constitution: 14, intelligence: 10, wisdom: 16, charisma: 10,
        max_hp: 30, current_hp: 30, armor_class: 16, speed: 25, skills_json: "[]", saves_json: "[]",
        spells_json: "[]", inventory_json: "[]", conditions_json: "[]",
        resources_json: JSON.stringify({ ability_increase_pending: 2 })
      }]
    }, { onSpendAbilityIncrease });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "First point" }), "dexterity");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Second point" }), "constitution");
    await userEvent.click(screen.getByRole("button", { name: "Apply increase" }));
    expect(onSpendAbilityIncrease).toHaveBeenCalledWith(3, ["dexterity", "constitution"]);
  });

  test("the Journal lets you keep topics out of your game", async () => {
    const onSetAvoid = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", { ...detail, avoid: "" }, { onSetAvoid });
    await userEvent.type(screen.getByRole("textbox", { name: "Keep out of my game" }), "spiders");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSetAvoid).toHaveBeenCalledWith("spiders");
  });

  test("this turn's rule notes show under the story", () => {
    const turn = (id: number, speaker: string, content: string) => ({ id, campaign_id: 1, speaker, content, created_at: "2026-12-22T10:00:00Z" });
    renderScreen(null, false, {}, null, {
      ...detail,
      turns: [
        turn(1, "System", "Campaign created."),
        turn(2, "Player", "I climb."),
        turn(3, "DM", "You slip and fall hard."),
        turn(4, "System", "Ash takes 3 damage (1d4: 3), the fall. HP 9/12."),
        turn(5, "System", "New quest: Find the bell.")
      ]
    } as never);
    const notes = screen.getByRole("list", { name: "What the rules did this turn" });
    expect(within(notes).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Ash takes 3 damage (1d4: 3), the fall. HP 9/12.",
      "New quest: Find the bell."
    ]);
    expect(within(notes).queryByText("Campaign created.")).toBeNull();
  });

  test("actions and spells on the sheet explain themselves on hover", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({
      cure_wounds: { label: "Cure Wounds", summary: "1st-level spell. Heal an ally: 1d8+3 HP." }
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
    renderScreen(null, false, {}, "party", {
      ...detail,
      characters: [{
        id: 3, campaign_id: 1, role: "protagonist", name: "Tobin",
        ancestry: "Dwarf", character_class: "Cleric", backstory: "A priest.", level: 1,
        strength: 12, dexterity: 10, constitution: 14, intelligence: 10, wisdom: 16, charisma: 10,
        max_hp: 10, current_hp: 10, armor_class: 16, speed: 25, skills_json: "[]", saves_json: "[]",
        spells_json: "[]", inventory_json: "[]", conditions_json: "[]",
        resources_json: JSON.stringify({ class_actions: ["cure_wounds"] })
      }]
    });
    const chip = await screen.findByTitle("1st-level spell. Heal an ally: 1d8+3 HP.");
    expect(chip).toHaveTextContent("Cure Wounds");
    fetchMock.mockRestore();
  });

  test("a waiting dice check holds back while another window is open", () => {
    renderScreen(null, false, {
      phase: "roll_required",
      pendingRoll: {
        id: 4, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
        skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending"
      }
    }, null, detail, { holdDialogs: true });
    expect(screen.queryByRole("dialog", { name: /check/ })).toBeNull();
  });

  test("the Journal keeps your own notes", async () => {
    const onSetNotes = vi.fn(async () => undefined);
    renderScreen(null, false, {}, "journal", { ...detail, notes: "" }, { onSetNotes });
    await userEvent.type(screen.getByRole("textbox", { name: "My notes" }), "Barkeep lied.");
    await userEvent.click(screen.getByRole("button", { name: "Save notes" }));
    expect(onSetNotes).toHaveBeenCalledWith("Barkeep lied.");
  });

  test("the up arrow in an empty action box brings back your last move", async () => {
    const onSetAction = vi.fn();
    const turns = [...detail.turns,
      { id: 2, campaign_id: 1, speaker: "Player" as const, content: "Climb the wall.", created_at: "2026-08-21T00:00:00Z" },
      { id: 3, campaign_id: 1, speaker: "Player" as const, content: "Search the crates.", created_at: "2026-08-21T00:01:00Z" }];
    renderScreen(null, false, {}, null, { ...detail, turns }, { onSetAction });
    const box = screen.getByRole("textbox", { name: "Describe your character action" });
    box.focus();
    await userEvent.keyboard("{ArrowUp}");
    expect(onSetAction).toHaveBeenLastCalledWith("Search the crates.");
  });

  test("the up arrow leaves a half-written move alone", async () => {
    const onSetAction = vi.fn();
    renderScreen(null, false, { action: "I open" }, null, detail, { onSetAction });
    screen.getByRole("textbox", { name: "Describe your character action" }).focus();
    await userEvent.keyboard("{ArrowUp}");
    expect(onSetAction).not.toHaveBeenCalled();
  });

  test("a player rolling real dice can type in what they rolled", async () => {
    localStorage.removeItem("tavernlight.ownDice");
    const onResolve = vi.fn(async () => undefined);
    const pendingRoll = {
      id: 4, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending" as const
    };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, detail, { onResolvePendingRoll: onResolve });
    await userEvent.click(screen.getByRole("button", { name: "I rolled my own dice" }));
    const die = screen.getByRole("spinbutton", { name: "d20 result" });
    await userEvent.type(die, "21");
    expect(screen.getByRole("button", { name: "Use my roll" })).toBeDisabled();
    await userEvent.clear(die);
    await userEvent.type(die, "17");
    await userEvent.click(screen.getByRole("button", { name: "Use my roll" }));
    expect(onResolve).toHaveBeenCalledWith(false, [17]);
  });

  test("a Diviner can put a foreseen die in place of a roll", async () => {
    const onResolve = vi.fn(async () => undefined);
    const pendingRoll = {
      id: 5, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending" as const
    };
    const hero = {
      id: 3, campaign_id: 1, name: "Mei", role: "protagonist", character_class: "Wizard", ancestry: "Human", level: 3,
      max_hp: 18, current_hp: 18, armor_class: 12, resources_json: JSON.stringify({ subclass: "divination", portents: [4, 18] }),
      inventory_json: "[]", conditions_json: "[]"
    } as unknown as CampaignDetail["characters"][number];
    const seer = { ...detail, characters: [hero] };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, seer, { onResolvePendingRoll: onResolve });
    const group = screen.getByRole("group", { name: "Portent" });
    await userEvent.click(within(group).getByRole("button", { name: "18" }));
    expect(onResolve).toHaveBeenCalledWith(false, undefined, 18);
  });

  test("after using real dice once, the boxes open by themselves next time", async () => {
    localStorage.setItem("tavernlight.ownDice", "1");
    const pendingRoll = {
      id: 6, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending" as const
    };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, detail);
    expect(screen.getByRole("spinbutton", { name: "d20 result" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Let the app roll" }));
    expect(localStorage.getItem("tavernlight.ownDice")).toBeNull();
    expect(screen.getByRole("button", { name: "I rolled my own dice" })).toBeInTheDocument();
  });

  test("a companion's help is shown and both real d20s can be entered", async () => {
    localStorage.removeItem("tavernlight.ownDice");
    const onResolve = vi.fn(async () => undefined);
    const pendingRoll = {
      id: 7, campaign_id: 1, action_text: "Mara helps me lift the gate", formula: "1d20+2", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Heavy gate.", narration: "", status: "pending" as const, helped_by: "Mara"
    };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, detail, { onResolvePendingRoll: onResolve });
    expect(screen.getByText("Advantage (Mara): roll two d20s and keep the higher.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "I rolled my own dice" }));
    const boxes = screen.getAllByRole("spinbutton", { name: "d20 result" });
    expect(boxes).toHaveLength(2);
    await userEvent.type(boxes[0]!, "4");
    await userEvent.type(boxes[1]!, "15");
    await userEvent.click(screen.getByRole("button", { name: "Use my roll" }));
    expect(onResolve).toHaveBeenCalledWith(false, [4, 15]);
  });

  test("a poisoned hero is told they roll with disadvantage, and help cancels it", async () => {
    localStorage.removeItem("tavernlight.ownDice");
    const base = {
      id: 8, campaign_id: 1, action_text: "Climb", formula: "1d20+2", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending" as const, hindered_by: "poisoned"
    };
    const first = renderScreen(null, false, { phase: "roll_required", pendingRoll: base }, null, detail);
    expect(screen.getByText("Disadvantage (Poisoned): roll two d20s and keep the lower.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "I rolled my own dice" }));
    expect(screen.getAllByRole("spinbutton", { name: "d20 result" })).toHaveLength(2);
    first.unmount();
    localStorage.removeItem("tavernlight.ownDice");
    renderScreen(null, false, { phase: "roll_required", pendingRoll: { ...base, helped_by: "Mara" } }, null, detail);
    expect(screen.getByText("Advantage (Mara) and disadvantage (Poisoned) cancel out: one ordinary roll.")).toBeInTheDocument();
  });

  test("each party member's sheet can be downloaded from the Party drawer", async () => {
    const onDownloadSheet = vi.fn(async () => undefined);
    const hero = {
      id: 3, campaign_id: 1, role: "protagonist" as const, name: "Tobin",
      ancestry: "Dwarf", character_class: "Cleric", backstory: "A priest.", level: 1,
      strength: 12, dexterity: 10, constitution: 14, intelligence: 10, wisdom: 16, charisma: 10,
      max_hp: 10, current_hp: 10, armor_class: 16, speed: 25, skills_json: "[]", saves_json: "[]",
      spells_json: "[]", inventory_json: "[]", conditions_json: "[]", resources_json: "{}"
    };
    renderScreen(null, false, {}, "party", { ...detail, characters: [hero] }, { onDownloadSheet });
    await userEvent.click(screen.getByRole("button", { name: `Download sheet: ${hero.name}` }));
    expect(onDownloadSheet).toHaveBeenCalledWith(hero.id, hero.name);
  });

  test("a dice check can be set aside to look at the Journal and brought back", async () => {
    const pendingRoll = {
      id: 11, campaign_id: 1, action_text: "Climb", formula: "1d20+3", ability: "Strength",
      skill: "Athletics", dc: 15, reason: "Slick wall.", narration: "", status: "pending" as const
    };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, detail);
    await userEvent.click(screen.getByRole("button", { name: "Not yet" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "A dice check is waiting: Athletics, DC 15. Roll when ready." }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  test("the status strip shows the day, time and weather", () => {
    renderScreen(null, false, {}, null, { ...detail, clock: { day: 4, time: "evening", weather: "thick fog" } });
    const strip = screen.getByRole("region", { name: "Campaign status" });
    expect(strip).toHaveTextContent("Day 4 · evening · thick fog");
  });

  test("damage dice each get their own box", async () => {
    localStorage.removeItem("tavernlight.ownDice");
    const onResolve = vi.fn(async () => undefined);
    const pendingRoll = {
      id: 5, campaign_id: 1, action_text: "drink potion", formula: "2d4+2", ability: "Combat",
      skill: "Drink Potion", dc: 1, reason: "Resolve drink potion.", narration: "", status: "pending" as const
    };
    renderScreen(null, false, { phase: "roll_required", pendingRoll }, null, detail, { onResolvePendingRoll: onResolve });
    await userEvent.click(screen.getByRole("button", { name: "I rolled my own dice" }));
    const boxes = screen.getAllByRole("spinbutton", { name: "d4 result" });
    expect(boxes).toHaveLength(2);
    await userEvent.type(boxes[0]!, "3");
    await userEvent.type(boxes[1]!, "4");
    await userEvent.click(screen.getByRole("button", { name: "Use my roll" }));
    expect(onResolve).toHaveBeenCalledWith(false, [3, 4]);
  });

  test("you can type your next move while the GM is still writing, but not send it yet", async () => {
    const onSetAction = vi.fn();
    const onSubmitAction = vi.fn(async () => undefined);
    renderScreen(null, true, { retry: { kind: "action", campaignId: 1, content: "Look.", idempotencyKey: "k-1" } },
      null, detail, { onSetAction, onSubmitAction });
    const box = screen.getByRole("textbox", { name: "Describe your character action" });
    expect(box).toBeEnabled();
    expect(box).toHaveAttribute("placeholder", "Type your next move while the GM finishes...");
    await userEvent.type(box, "I");
    expect(onSetAction).toHaveBeenCalled();
    await userEvent.keyboard("{Control>}{Enter}{/Control}");
    expect(onSubmitAction).not.toHaveBeenCalled();
  });
});

test("the scene is headed by who is speaking, in plain words", () => {
  renderScreen(null);
  expect(screen.getByRole("heading", { name: "The Game Master" })).toBeInTheDocument();
});

test("calling it a night shows tonight's tally", async () => {
  const onCallItANight = vi.fn(async () => ({ moves: 4, fights_won: 1, fights_other: 0, loot: [], quests_done: [],
    quests_new: [], deeds: [], levels: [], backup: "" }));
  renderScreen(null, false, {}, null, detail, { onCallItANight });
  await userEvent.click(screen.getByRole("button", { name: /Call it a night/ }));
  expect(onCallItANight).toHaveBeenCalled();
  expect(await screen.findByRole("heading", { name: "Tonight at the table" })).toBeInTheDocument();
});

test("the timeline names who spoke in plain words", () => {
  const answered = { ...detail, turns: [
    { id: 1, campaign_id: 1, speaker: "Player" as const, content: "I knock.", created_at: "2026-08-21T00:00:00Z" },
    { id: 2, campaign_id: 1, speaker: "DM" as const, content: "The gate creaks.", created_at: "2026-08-21T00:00:00Z" }
  ] };
  renderScreen(null, false, {}, "journal", answered);
  const log = screen.getByRole("button", { name: /You I knock\./ });
  expect(log).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Game Master The gate creaks\./ })).toBeInTheDocument();
});

test("following a rumour fills in the next move", async () => {
  const onSetAction = vi.fn();
  renderScreen(null, false, {}, "journal", { ...detail, rumours: ["Smugglers use the old lighthouse."] },
    { onListenRumours: vi.fn(async () => undefined), onSetAction });
  await userEvent.click(screen.getByRole("button", { name: "Follow: Smugglers use the old lighthouse." }));
  expect(onSetAction).toHaveBeenCalledWith("I look into the rumour: Smugglers use the old lighthouse.");
});

test("out in the wild, the Journal says a long rest eats a ration each", () => {
  renderScreen(null, false, {}, "journal", { ...detail, in_the_wild: true, rations: 2 } as CampaignDetail);
  expect(screen.getByText("Out here, a long rest eats a ration each. Your party carries 2.")).toBeInTheDocument();
  cleanup();
  renderScreen(null, false, {}, "journal", { ...detail, in_the_wild: false, rations: 0 } as CampaignDetail);
  expect(screen.queryByText(/eats a ration/)).toBeNull();
});

test("forage for food out in the wild, once a day", async () => {
  const onForage = vi.fn(async () => undefined);
  renderScreen(null, false, {}, "journal", { ...detail, in_the_wild: true, rations: 0 } as CampaignDetail, { onForage });
  await userEvent.click(screen.getByRole("button", { name: "Forage" }));
  expect(onForage).toHaveBeenCalled();
  cleanup();
  renderScreen(null, false, {}, "journal", { ...detail, in_the_wild: true, foraged_today: true } as CampaignDetail, { onForage });
  expect(screen.getByRole("button", { name: "Forage" })).toBeDisabled();
});

test("party cards say what armour gives the AC", () => {
  const hero = {
    id: 3, campaign_id: 1, role: "protagonist" as const, name: "Tobin",
    ancestry: "Dwarf", character_class: "Cleric", backstory: "A priest.", level: 1,
    strength: 12, dexterity: 10, constitution: 14, intelligence: 10, wisdom: 16, charisma: 10,
    max_hp: 10, current_hp: 10, armor_class: 16, speed: 25, skills_json: "[]", saves_json: "[]",
    spells_json: "[]", inventory_json: "[]", conditions_json: "[]", resources_json: "{}"
  };
  renderScreen(null, false, {}, "party", { ...detail, characters: [hero], armor: { "3": "Leather armor" } } as CampaignDetail);
  expect(screen.getByText(/AC \d+ \(Leather armor\)/)).toBeInTheDocument();
});

test("the AC shown trusts the game's count of magic that is actually used", () => {
  const hero = {
    id: 3, campaign_id: 1, role: "protagonist" as const, name: "Tobin",
    ancestry: "Dwarf", character_class: "Wizard", backstory: "A mage.", level: 1,
    strength: 12, dexterity: 10, constitution: 14, intelligence: 16, wisdom: 10, charisma: 10,
    max_hp: 10, current_hp: 10, armor_class: 10, speed: 25, skills_json: "[]", saves_json: "[]",
    spells_json: "[]", inventory_json: "[\"+1 chain mail\"]", conditions_json: "[]", resources_json: "{}"
  };
  renderScreen(null, false, {}, "party", { ...detail, characters: [hero], magic_ac: { "3": 0 } } as CampaignDetail);
  expect(screen.getAllByText(/AC 10\b/).length).toBeGreaterThan(0);
  expect(screen.queryByText(/AC 11\b/)).toBeNull();
});

test("the Market button shows only where somebody is selling", async () => {
  const market = { load: vi.fn(async () => ({ open: true, reason: null, stock: [], heroes: [] })), buy: vi.fn(), sell: vi.fn(), done: vi.fn() };
  const onSetAction = vi.fn();
  renderScreen(null, false, {}, "journal", { ...detail, shop: null } as CampaignDetail, { market, onSetAction });
  expect(screen.queryByRole("button", { name: "Market" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Look for a shop" }));
  expect(onSetAction).toHaveBeenCalledWith("I look for a shop or a trader.");
  cleanup();
  renderScreen(null, false, {}, "journal", { ...detail, shop: { name: "Harl's Smithy", label: "Market" } } as CampaignDetail, { market });
  expect(screen.getAllByRole("button", { name: "Market" }).length).toBeGreaterThan(0);
  expect(screen.queryByRole("button", { name: "Look for a shop" })).toBeNull();
  cleanup();
  renderScreen(null, false, {}, "journal", { ...detail, in_the_wild: true, shop: null } as CampaignDetail, { market });
  expect(screen.queryByRole("button", { name: "Look for a shop" })).toBeNull();
});
