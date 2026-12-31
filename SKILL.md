---
name: chinese-pdf-ocr
description: OCR scanned Traditional Chinese and English PDFs into searchable PDFs and cleaned page-indexed text, with embedded CJK fonts, rotation checks, source-verified corrections, and optional NotebookLM preparation. Use for scanned reading materials or Chinese PDF copy/search problems.
---

# Chinese PDF OCR

Produce a searchable PDF that keeps the visible original pages, UTF-8 text with original PDF page markers, and an uncertainty log. Default to 香港繁體中文 explanations and English terminology for bilingual study materials. Do not promise that OCR removes every typo.

## Inspect and choose the route

- Locate the user's actual folder; do not assume an English workspace alias exists. Keep source files unchanged and write distinctly named outputs.
- Check page count, rotation, existing extracted text, representative scan quality and copy/search behavior. Distinguish image-only PDFs from PDFs with broken existing text layers. The helper below is for image-only scans; it deliberately refuses existing text. For broken text layers, inspect and replace the old layer using appropriate PDF tools before OCR, rather than stacking duplicate text.
- Use a small representative sample before a long batch: Traditional Chinese, English terms, a table, a rotated page and a blank page where present. If output requires PDF layout work, follow the available PDF skill.
- On Windows, prefer the locally installed Windows OCR language `zh-Hant-HK` for Hong Kong Traditional Chinese scans when the language is installed. Confirm language availability and test representative pages on new documents. Keep Tesseract `chi_tra+eng` best as a fallback or second-engine comparison when Windows OCR is unavailable or the sample favors Tesseract. Read [references/windows-notes.md](references/windows-notes.md) for execution details.

## Run the reusable helper

`scripts/windows_ocr_pdf.py` with its adjacent `windows_ocr_batch.ps1` is the preferred Windows route. It uses the installed Windows.Media.Ocr engine through Windows PowerShell 5.1, pypdfium2, pypdf, reportlab and Pillow. It runs locally without uploading files or changing execution policy. Windows image API access may require the environment's normal execution escalation; this is not an instruction to weaken protections.

```text
python scripts/windows_ocr_pdf.py ORIGINAL_SCAN.pdf --out-dir NEW_VERSION_FOLDER --name lecture --navigation-from OLD_SEARCHABLE.pdf
```

Use an image-only original: do not pass an already searchable PDF or stack duplicate layers. `--navigation-from` imports existing bookmarks only when page counts match; the source supplies visible pages. Options: `--pages 1,3-5`, `--language zh-Hant-HK`, `--max-edge 2400`, `--dpi 450`, `--font FONT_PATH`, `--corrections verified-corrections.json`. Render DPI is not a claim of native scan resolution. The longest image edge must stay within Windows OCR's maximum dimension; default 2400 pixels was verified here. Cache identity includes source hash, language, render settings, Windows build and bridge-script hash. Windows updates may alter engine results, so recheck samples after updates.

Supply an embeddable Unicode TrueType CJK font; a common Windows option is `C:/Windows/Fonts/msjh.ttc` (subfont 0). Do not distribute proprietary fonts. Helpers refuse existing final outputs; select a new folder/version. They retain source PDF page markers including blank pages. Corrections are exact and page-scoped; mark the rest of the document as unproofread.

`scripts/ocr_pdf.py` remains the Tesseract fallback for arbitrary image-only PDFs:

```text
python scripts/ocr_pdf.py INPUT.pdf --out-dir OUTPUT_FOLDER --tesseract TESSERACT_EXE --tessdata LANGUAGE_MODEL_FOLDER --font CJK_TTF_OR_TTC
```

Optional flags: `--pages 1,3-5` for a sample, `--dpi 300`, `--lang chi_tra+eng`, `--corrections verified-corrections.json`. Output names include `_sample` when selecting pages. Existing outputs are refused; select a new output folder/version. Page numbers refer to source PDF pages, not printed page numbers. The resumable cache is keyed by input content, OCR options and engine/model fingerprints.

Corrections are an optional list of exact, case-sensitive replacements, scoped to a source PDF page: `[{"page": 16, "old": "錯誤字詞", "new": "按原頁核對的字詞"}]`. Only include replacements checked against the visible original. The helper cleans spaces between adjacent Chinese characters and a limited set of small punctuation forms, but leaves specialized terms for source verification. Do not reuse course-specific correction maps on unrelated files.

## Verify and deliver

- Normalize `/Rotate` into page content before placing text. Match OCR raster top-origin boxes to PDF bottom-origin positions. Embed the CJK font with a correct Unicode mapping; a nonembedded Identity/ToUnicode layer alone previously passed extraction checks but produced gibberish in Foxit.
- Parse TSV with `csv.QUOTE_NONE`; ordinary CSV quote handling can corrupt whole lines. Check that every requested page has outputs before building the PDF.
- Check page count, output text extraction with an independent engine where available, font embedding, representative visual rendering and text selection alignment. Compare original and output visible pages. Test actual copy/search in the user's intended PDF reader when UI access is available; internal extraction alone does not prove Foxit compatibility.
- Include blank pages and distinguish repeated versions. Preserve existing bookmarks for complete PDFs. Build chapter/task navigation only after checking visible headings and original PDF page positions.
- Windows OCR has no character confidence output. Never invent confidence scores or treat an empty uncertainty list as error-free; review medical terms, English, numbers, tables, missing lines and source-confirmed corrections. For Tesseract, confidence below 65 is only a review cue. Mark material that has not been fully proofread and retain source page references for corrections/indexes.
- Before replacing active PDFs, validate outputs and keep a versioned backup of old PDFs and accompanying text/JSON. Replace only files in scope. Local replacement does not update a NotebookLM import; report that separately and upload a new source only when authorized.

## Optional NotebookLM handoff

When requested, prepare one searchable PDF per original document and verified chapter/task/terminology indexes. Avoid uploading both the same PDF and its full text as duplicate sources. Prefer the source's Hong Kong terminology column when making a bilingual glossary. Separate verified indexes from automatically extracted text.

Use authorized browser/computer tools only when available; the skill itself grants no account or upload authorization. Do not claim a notebook exists without observing creation and source import. If control is unavailable, deliver a named notebook, an upload list and ready-to-paste instructions. Check current official product documentation only when needed for changing limits/formats; a paid subscription is not unlimited.

Suggested instructions: 用香港繁體中文解釋，首次提及附 English term。根據選取來源作答並附來源引用。索引是檢索輔助，逐字核對以 PDF 可見原頁為準。遇到疑似 OCR 錯字要指出不確定之處；找不到內容時不要編造原文、頁碼或答案。
