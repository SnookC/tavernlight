# Reading scanned PDFs (OCR) — design

Approved in chat on 2026-12-18 ("Go ahead"), option 1 of three.

## Intent
All of the user's rulebook and adventure PDFs are scans (pictures of pages, no text). The lore
library rejects them with "No extractable text was found", so the GM cannot use any of them.
Tavernlight should read the page images itself and load the books like any text PDF. This is also
the foundation for the later Adventure mode.

## Goals
- A page with no real text is read with OCR automatically; pages that have text keep it.
- Two-column rulebook pages read left column then right column; full-width headings stay in place.
- Runs in the existing isolated reader process, in the background, with visible progress
  ("Reading scanned pages 120 of 360") in the Lore panel.
- Installs through the existing Update button on Windows with Python 3.14; no extra setup.

## Non-goals
- Using the AI model to read pages (option 2) or asking the user to convert PDFs (option 3).
- Perfect tables or stat blocks; occasional OCR slips are acceptable.
- Chapter detection (part of Adventure mode later).

## Approaches
1. Built-in OCR with RapidOCR (ONNX, bundled models) + pypdfium2 page rendering (chosen).
2. A vision model through Ollama: better on odd layouts, far slower and a large extra download.
3. User adds a text layer with a free tool (PDF24) first: no code, manual per book.

## Decisions
- Packages: `rapidocr==3.10.1` (models bundled, no runtime download), `onnxruntime`, `pypdfium2`.
  Windows cp314 wheels verified for every package. Added to the main requirements so the old
  updater installs them.
- A page is OCR'd when its extracted text has fewer than 25 non-space characters.
- Pages render at 1.5x (108 dpi). Spike on a noisy two-column scan: 789/789 words, ~7 s/page on
  2 slow cores; expected ~2 s/page on the user's 8-core Ryzen.
- The reader's time limit becomes an idle limit: it resets every time a page finishes, so a long
  book is never cut off while it is making progress.
- Progress lives in memory in the lore worker (no save-format change) and is returned with each
  document in the lore list.
- Linux memory cap for the reader rises from 768 MB to 3 GB (ONNX runtime needs room); Windows has none.
