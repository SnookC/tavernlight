# Adventure Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** GM-only adventure guide built from a PDF, chapter tracking, and roam-then-steer hooks.

**Architecture:** Extraction also returns per-page text and the PDF outline; the lore worker caches
them. `game/adventure.py` turns them into sections; an `AdventureWorker` writes GM notes per section
with the utility model. Campaigns link one adventure; `CampaignContext.adventure` feeds every prompt;
the world update moves the current section and the off-plot counter.

**Tech Stack:** Python/FastAPI/SQLModel/pypdf; React/TypeScript.

**Spec:** docs/superpowers/specs/2026-12-22-adventure-mode-design.md

## Global Constraints
- Save format v11 adds only new tables. Thresholds 8 and 16. Max 80 sections, 6000 chars per call.

## Review Focus
- A PDF with no bookmarks and no headings still yields at least one section (the whole book).
- Marking a book loaded before this release re-reads it instead of failing.
- A campaign whose adventure book is deleted keeps playing without the guide.
- The guide text never appears in the vault or any player-facing API.
- An unknown section title from the helper model leaves the current section unchanged.

---

### Task 1: Page texts and outline from extraction
`rag/pdf.py` (`ExtractedPdf.pages`, `.outline`), `rag/worker.py` caches `data/lore/pages/<id>.json`.

### Task 2: Sections from outline or headings
`game/adventure.py`: `sections_from_outline(outline, page_count)`, `sections_from_headings(pages)`,
`section_text(pages, section, limit)`.

### Task 3: Tables, marking API, guide worker
Models + schema v11; `POST/DELETE /api/lore/{id}/adventure`; `AdventureWorker` builds notes with
`AdventureNotesOutput`, progress, resume on start, re-read when no page cache.

### Task 4: Campaign link, context and prompts
`CampaignCreate.adventure_document_id`; `CampaignAdventure`; `AdventureSnapshot` on the context;
adventure block in `_context_block`; steering text; lore query includes the section title.

### Task 5: Tracking
`WorldUpdateOutput.adventure_section`, `.on_plot`; persist moves the section and the counter.

### Task 6: Frontend
Lore panel "Adventure" toggle + guide progress; campaign wizard adventure picker; journal line.

### Task 7: Release
Practice install: mark the scanned test adventure, build guide with the fake model, start a campaign,
play turns, see section and counter move. Push.
