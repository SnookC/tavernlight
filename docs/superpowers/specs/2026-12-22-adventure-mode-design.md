# Adventure mode — design

Approved in chat on 2026-12-18 ("Roam but eventually steer toward the plot"; option 2: bookmarks,
then section-by-section GM notes). Built autonomously on 2026-12-22 under the user's standing go-ahead.

## Intent
The user plans to play published adventure PDFs (often scanned). Today the GM only sees the four
best-matching passages per turn: it has no idea which chapter the hero is in, no overview of the
plot, and can blurt out secrets. Adventure mode gives the GM a private guide to the book and keeps
track of where the hero is, while the hero stays free to roam; ignored plots come looking for them.

## Goals
- Mark any lore PDF as an adventure. The game builds a GM-only guide in the background:
  sections in book order (from PDF bookmarks; otherwise chapter/part headings in the text), and for
  each section short GM notes (summary, NPCs and what they want, places, hooks onward, secrets).
- Progress shows in the Lore panel ("Preparing adventure: section 12 of 40"). Play is never blocked.
- A new campaign can pick one adventure. The opening scene starts from the adventure's first section.
- Every GM prompt carries the guide: an outline of section titles, the current section's notes, and
  the next section's hooks. Secrets stay secret until discovered; boxed read-aloud text may be used.
- After each turn the helper model reports which section the scene matches and whether the turn
  touched the main plot. Book searches favour the current section.
- Roam, then steer: after 8 turns away from the plot the GM brings a hook into the world; after 16,
  the plot actively comes to the hero. Never forced, never blocked, never out-of-character nagging.

## Non-goals
- Attaching an adventure to an existing campaign (new campaigns only).
- Showing the guide to the player or writing it into the vault (spoilers).
- Maps, encounters pre-built from the book, more than one adventure per campaign.

## Approaches
1. Model reads the whole book and invents structure: slow, error-prone structure.
2. Bookmarks (or headings) for structure + model notes per section (chosen).
3. Player names the chapter: spoils the book.

## Decisions (mine, under the go-ahead)
- New tables only (save format v11): `adventurebook`, `adventuresection`, `campaignadventure`.
- Page texts are cached per document at extraction time (`data/lore/pages/<id>.json`) so the guide
  can be built without reading the PDF again. Books loaded before this release are re-read once
  (OCR included) when marked as an adventure.
- Sections: bookmarks at any depth, in page order, capped at 80; headings fallback matches
  "Chapter/Part/Appendix N" lines and short all-caps title lines; at most 6000 characters of a
  section's text go to the model per call (long sections are summarised in parts, notes joined).
- Thresholds: steer gently at 8 turns off-plot, strongly at 16. A section change or an on-plot turn
  resets the count.
