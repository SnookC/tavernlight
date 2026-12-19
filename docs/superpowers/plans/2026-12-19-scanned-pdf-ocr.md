# Scanned PDF OCR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Scanned (image-only) PDFs load into the lore library through built-in OCR, with progress.

**Architecture:** `rag/ocr.py` renders a page with pypdfium2 and reads it with RapidOCR, then orders
lines by column. `extract_pdf_text` OCRs pages with no real text and reports progress through a
callback; the isolated worker prints progress lines and the parent turns them into in-memory progress
on the lore worker, with an idle timeout.

**Tech Stack:** Python, pypdf, pypdfium2, rapidocr + onnxruntime; React/TypeScript.

**Spec:** docs/superpowers/specs/2026-12-19-scanned-pdf-ocr-design.md

## Global Constraints
- rapidocr==3.10.1, onnxruntime, pypdfium2; Windows cp314 wheels must exist.
- OCR threshold: fewer than 25 non-space characters on a page. Render scale 1.5.
- No save-format change.

## Review Focus
- A text PDF must not be OCR'd (speed): pages with text skip OCR entirely.
- A mixed PDF (text pages + scanned art pages) keeps text and OCRs only the empty pages.
- A long scan must not hit the time limit while pages keep finishing.
- A scan where OCR finds nothing still fails with a clear message.
- Progress disappears once a document is ready or failed.

---

### Task 1: Reading order
**Files:** Create `backend/dndllm26/rag/ocr.py`; Test `backend/tests/rag/test_ocr.py`
**Produces:** `OcrLine(text, left, top, right, bottom)`, `order_lines(lines, page_width) -> str`
- [ ] Tests: two columns come out left then right; a full-width heading between bands stays in place;
  single column stays top-to-bottom.

### Task 2: OCR fallback in extraction
**Files:** Modify `rag/pdf.py`, `rag/ocr.py` (`ocr_page(pdf_path, index) -> str`); Test `tests/rag/test_pdf.py`
- [ ] Tests: text pages are never sent to OCR; empty pages are; progress callback gets (done, total);
  a real one-page scan fixture reads back known words; OCR finding nothing raises the clear error.

### Task 3: Progress and idle timeout in the isolated worker
**Files:** Modify `rag/pdf.py` (`extract_pdf_isolated(..., on_progress)`), `rag/worker.py` (progress map),
`api/routes/lore.py` + `api/schemas.py` (progress fields); Tests in `tests/rag/test_pdf.py`, `tests/api`
- [ ] Tests: progress lines reach the callback; a worker that keeps reporting is not killed by the idle limit;
  lore list shows progress for a document being read.

### Task 4: Lore panel progress (frontend)
**Files:** Modify `frontend/src/features/lore/LorePanel.tsx`, types; Test `LorePanel.test.tsx`
- [ ] Test: "Reading scanned pages 12 of 360" shows while indexing.

### Task 5: Dependencies and release
- [ ] pyproject + uv lock + requirements export; Linux memory cap 3 GB; bump 0.2.0; practice install
  update + upload a scanned PDF and watch it finish; push.
