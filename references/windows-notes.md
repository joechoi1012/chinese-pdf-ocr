# Windows OCR and Tesseract

## Windows OCR

- Install the Windows OCR language for Traditional Chinese (Hong Kong), or supply another installed OCR language with `--language`.
- Keep `windows_ocr_batch.ps1` beside `windows_ocr_pdf.py`. The helper calls Windows PowerShell 5.1 (`powershell.exe`) for the WinRT bridge and leaves execution policy intact.
- The Windows engine returns line and word positions. It does not return character confidence. Review small print and mixed-language text at the selected raster size.
- The default font is Microsoft JhengHei at `C:/Windows/Fonts/msjh.ttc` (subfont 0). If unavailable, pass an embeddable TrueType CJK font with `--font`.

## Tesseract fallback

- Install Tesseract and obtain the `chi_tra.traineddata` and `eng.traineddata` models. Point `--tesseract` to the executable and `--tessdata` to the model directory. Supply an embeddable TrueType CJK font with `--font`.
- Some distributions omit named output config files. The helper enables TSV and plain-text output explicitly. Check the outputs even when Tesseract reports success.
- In large batches, `OMP_THREAD_LIMIT=1` can limit Tesseract threading. If parallelizing the workflow, keep PDFium rendering serial within each process.

## PDF verification

Normalize page rotation before positioning the text overlay. Check search, clipboard text, and selection alignment in the intended PDF reader. A Unicode map alone does not replace an embedded CJK font. Where possible, render before and after to verify that the scans look the same.
