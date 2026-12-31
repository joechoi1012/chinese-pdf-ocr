# Chinese PDF OCR

把繁體中文及英文掃描 PDF 轉成可搜尋、可複製文字的 PDF。保留可見掃描頁，另輸出按原 PDF 頁碼標記的 UTF-8 文字、逐頁資料和待核對紀錄。辨識在本機執行。

## 在 Codex 使用

把整個 `chinese-pdf-ocr` 資料夾放到 `~/.codex/skills/`，在 Codex 以 `$chinese-pdf-ocr` 呼叫，並提供掃描 PDF 的路徑。工作流程和選項見 [SKILL.md](SKILL.md)。

## 直接執行

安裝 Python 依賴。

```text
python -m pip install -r requirements.txt
```

Windows 版需要 Windows PowerShell 5.1 及香港繁體中文 OCR 語言。以下指令會先辨識第 1 頁。抽查文字後，可移除 `--pages 1` 處理全份文件。

```text
python scripts/windows_ocr_pdf.py "scan.pdf" --out-dir "ocr-output" --name "scan" --pages 1
```

也可使用 Tesseract 的 `chi_tra+eng`。語言模型、OCR 引擎和字型需自行安裝，設定見 [Windows OCR and Tesseract](references/windows-notes.md)。

兩個指令都適用於未有文字層的掃描 PDF。辨識可能讀錯姓名、專有名詞、數字及手寫字，請按原頁核對。
