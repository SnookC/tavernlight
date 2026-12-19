# Inventory Icons and Tracking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Icon grid with hover details for each hero's inventory, backed by real item and coin tracking.

**Architecture:** Inventory stays a JSON list of strings (`"healing potion (3)"`, `"25 gp"`). A backend
`game/inventory.py` parses, merges and spends; the utility model reports gains/losses each turn and
`persist_narrative` applies them to the protagonist. The frontend parses the same strings into slots
and draws game-icons.net SVGs as masks with an accessible tooltip.

**Tech Stack:** Python/FastAPI/SQLModel, pytest; React/TypeScript, vitest + Testing Library.

**Spec:** docs/superpowers/specs/2026-12-18-inventory-design.md

## Global Constraints
- Inventory entries remain plain strings; old saves load unchanged.
- Coin denominations: pp, gp, ep, sp, cp (1 pp = 1000 cp, 1 gp = 100 cp, 1 ep = 50 cp, 1 sp = 10 cp).
- Starting coins: Fighter 10 gp, Rogue 15 gp, Cleric 15 gp, Wizard 10 gp, Ranger 10 gp, Bard 15 gp.
- Icons: game-icons.net, CC BY 3.0, credited in NOTICE.md, bundled (no network).

## Review Focus
- An entry with no number for coins ("some silver") is never added as money.
- Losing an item you do not have changes nothing.
- Spending more than you own never goes negative.
- A hero robbed to an empty inventory shows "No inventory listed." and no grid.
- Touch screens: tapping an icon shows its tooltip; tapping again hides it.

---

### Task 1: Inventory model (backend)
**Files:** Create `backend/dndllm26/game/inventory.py`; Test `backend/tests/game/test_inventory.py`
**Produces:** `parse_entry(text) -> tuple[str, int] | None`, `apply_inventory_changes(items, gained, lost) -> list[str]`,
`starting_coins(character_class) -> str`, `with_starting_coins(items, character_class) -> list[str]`, `has_coins(items) -> bool`.
- [ ] Tests: parse "3 healing potions" → ("healing potion", 3); "healing potion (3)" → same; "25 gold pieces" → ("gp", 25);
  "some silver" → None as coins; gain merges stacks; lose removes/decrements; unknown loss ignored;
  "5 gp" spent with 0 gp and 100 sp makes change (50 sp); overspend → zero coins; starting coins by class.
- [ ] Implement; run `uv run pytest backend/tests/game/test_inventory.py`; commit.

### Task 2: Starting coins (backend)
**Files:** Modify `game/catalog.py` (`build_hero_sheet` adds coins), `game/campaigns.py` (characters created
from heroes get coins if missing; `grant_missing_starting_coins(session)`), `main.py` (call at startup).
- [ ] Tests: new hero sheet inventory ends with class coins; campaign character from an old coinless hero gets coins;
  grant runs once per campaign (second call changes nothing).
- [ ] Implement; full suite; commit.

### Task 3: Turn tracking (backend)
**Files:** Modify `game/schemas.py` (`items_gained`, `items_lost` on WorldUpdateOutput, max 6, ≤80 chars),
`game/types.py` (WorldUpdate fields), `game/world.py` (copy cleaned lists), `game/prompts.py` (instructions),
`game/play.py` (`persist_narrative` applies to the protagonist and records `inventory_changed`).
- [ ] Tests: analyse_world_update passes gains through; persist_narrative applies them to the protagonist only and
  records the event; the prompt asks for items with amounts.
- [ ] Implement; full suite; commit.

### Task 4: Icon grid (frontend)
**Files:** Create `frontend/src/lib/inventory.ts`, `frontend/src/components/InventoryGrid.tsx`, icons under
`frontend/public/icons/items/`; Modify `PlayScreen.tsx`, `styles.css`, `NOTICE.md`.
- [ ] Tests: slots parse coins first with tints, stacks merge, unknown → pouch; grid shows tooltip with name,
  description and quantity on hover and on tap; empty inventory shows the hint.
- [ ] Implement; vitest + tsc + build; commit.

### Task 5: Release
- [ ] Bump to 0.1.8, mirror, practice-install update + e2e (coins appear, a found item is added, icons render), push.
