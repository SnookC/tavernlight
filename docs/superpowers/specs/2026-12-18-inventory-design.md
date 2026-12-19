# Inventory icons and real inventory tracking — design

Approved in chat on 2026-12-18 ("Both").

## Intent
In the Party panel, "Inventory & resources" should show an icon for every item. Hovering
(or tapping) an icon tells you what it is and, for stacks and money, how many you have.
For that to mean anything, the game must actually track items and money during play:
until now the inventory only ever held the class's four starting items and no money existed.

## Goals
- Icon grid per hero: one square per item, coins first. Hover/focus/tap shows a tooltip with the
  name, a one-line description for known items, and the quantity when it is more than one or money.
- Stacks: duplicate items merge with a ×N badge. Money shows as tinted coin icons
  (platinum, gold, electrum, silver, copper) with the amount.
- Unknown items get a pouch icon; their name still shows on hover.
- After each turn the protagonist's inventory changes by what the story says they gained or lost
  (found, bought, stolen, used up, given away, spent).
- New heroes start with class starting coins; existing campaign heroes get them once on upgrade.
- Being robbed/captured already empties the inventory, which now includes coins.

## Non-goals
- Companion inventories (only the protagonist is tracked for now).
- Weight, encumbrance, equipping, prices or a shop UI.
- The engine inventing loot: the story decides; the game records it.

## Anti-goals
- Inventing amounts: coins with no number in the story are not added.
- Losing things you never had, or money going below zero.

## Approaches considered
1. Store items as plain strings with an optional quantity, e.g. `healing potion (3)`, coins as
   `25 gp` (chosen). Fully compatible with saves, the vault, the GM prompt and hero templates.
2. A new structured inventory table: cleaner, but needs a schema migration and touches every reader.
3. Icons only, no tracking: rejected by the user — the panel would stay empty.

## Decisions
- Icons: game-icons.net (CC BY 3.0), only the needed SVGs bundled into the app with the solid
  background removed, drawn as CSS masks so they take the theme's gold (coins take metal tints).
  Credit in NOTICE.md.
- Item matching on the frontend by keywords (sword, potion, armor, coins, gem…).
- The helper (utility) model that already writes suggestions also reports `items_gained` /
  `items_lost` as short strings with amounts ("2 healing potions", "15 gold pieces").
- Paying in a coin you lack makes change from your other coins; if you cannot afford it at all,
  your coins drop to zero rather than going negative.
- Starting coins (my call): Fighter 10 gp, Rogue 15 gp, Cleric 15 gp, Wizard 10 gp,
  Ranger 10 gp, Bard 15 gp.
- One-time upgrade grant recorded with a `starting_coins_granted` event per campaign.
