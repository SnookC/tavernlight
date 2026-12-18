# True GM mode (Tavernlight 0.1.1)

## Why
The player wants the AI to run the game like a real Game Master: fair rules,
real danger, no special treatment for the player's hero. Today the game rescues
the party from every defeat, lets the AI set lenient DCs, and nothing tells the
narrator to say no.

## Goals
- Heroes can die. Death is permanent; "life turns to history".
- A lost fight has consequences chosen by who won, never a free rescue.
- Difficulty is honest and set on a fixed scale; failed rolls stick.
- The narrator is impartial: NPCs have their own goals, impossible actions fail,
  rewards are earned.
- When the hero dies, the world keeps going: a new hero arrives in the same
  campaign, and the fallen hero is remembered (sheet kept, vault note).

## Non-goals
- No full 5e combat rewrite (that comes with the Nat20 rules engine in 0.2).
- No resurrection magic yet.
- No difficulty UI; the old gentle behaviour stays reachable via
  `GM_STYLE=easy` in settings.env only.

## Anti-goals
- The code must never quietly undo a death or a loss.
- Losing a save game because of the schema upgrade.

## Approach (picked in chat)
Considered: (1) prompt-only strictness, (2) code-enforced rules plus prompt
rules, (3) wait for Nat20. Picked (2): local 14b models follow prompts loosely,
so anything that decides life, death or difficulty lives in code; the prompt
covers tone and NPC behaviour.

## Design
**Dying (code).** At 0 HP the hero makes death saves as now. Changes:
- 3 successes = stable at 0 HP (no longer ends the fight as a "defeat").
- A standing companion whose turn comes while the hero is dying spends it on a
  Medicine check (WIS, DC 10) to stabilise the hero instead of attacking.
- If no party member is standing, enemies attack the downed; each hit is one
  death-save failure.
- If the hero is down but stable, or no longer has a turn, the rest of the
  fight auto-resolves round by round (cap 20 rounds).
- Companions dropped to 0 HP in a won fight wake at 1 HP afterwards.
- 3 failures = the hero dies.

**Losing a fight (code).** "Rescue" is replaced by the winners' nature:
- wolves, skeletons, ogres: the downed are killed.
- goblins, cultists: captured. Wake at 1 HP, wounded, gear taken, location
  "captive of the <foes>", objective "Escape".
- bandits: robbed and left for dead. Wake at 1 HP, wounded, gear taken.
- Mixed foes: the deadliest rule applies.

**History (code + data).** New table `fallenhero` (snapshot of the sheet,
cause of death, place, date). The dead character row is removed from the
party. Schema 9 → 10 adds only that table; existing saves upgrade in place.
A campaign without a hero shows "Your hero has fallen" with a picker from the
Heroes roster; the chosen hero joins at the current location, with the same
companions, and a game note records the arrival. The vault gets a
`Fallen/<Name>.md` note and a "Fallen heroes" section in the overview.

**Honest difficulty (code + prompt).** The referee must use the fixed DC scale
(5 trivial, 10 easy, 15 medium, 20 hard, 25 nearly impossible); the engine
rounds any DC to the nearest step. The last 6 failed checks are shown to the
referee; an unchanged retry of a failed approach is an automatic failure
(`repeat_of_failed` in the referee output).

**Impartial narrator (prompt).** Added to the narration system prompt:
impartial GM, NPCs have their own goals and may refuse, lie, bargain or turn
hostile, impossible actions simply fail, rewards and information are earned,
consequences are never softened, the hero can die.

## Left to the builder
Exact wording of prompts and game notes; which helpers to extract; test layout.
