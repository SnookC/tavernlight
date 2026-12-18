# 3D dice and number-free voice (Tavernlight 0.1.3)

## Why
The player wants a physical dice roll instead of a text result, and doesn't want the voice reading
dice math. Approved in chat.

## Design
- Dice: @3d-dice/dice-box-threejs (MIT) renders a 3D d20 (or the formula's die) thrown over the
  screen, landing on the server's roll via predetermined notation (`1d20@17`). The server still
  rolls; the animation only shows it. Player's own rolls only (checks, attacks, death saves).
  Lazy-loaded on first roll. Gold dice to match the brand; dice-hit sounds from the library (MIT).
- After landing: banner "Success" / "Failure" (gold glow on natural 20, red on natural 1), math in
  small print, fades after ~3 s; dice cleared.
- Voice: narration prompt describes the outcome in story terms and never states dice numbers,
  totals, modifiers or DCs. A speech filter also strips dice math from spoken text (dice notation,
  DC/AC numbers, "rolled a 17", "for 6 damage", "with 1 HP").
- Fix: the first GM scene of a new campaign is read aloud; opening an existing campaign still
  doesn't re-read old scenes.

## Non-goals
Animating enemy/companion rolls; dice skins picker.
