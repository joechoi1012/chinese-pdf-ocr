"""Image-only CJK PDF OCR with resumable TSV cache and embedded Unicode text."""
import argparse, csv, hashlib, json, os, re, subprocess
from pathlib import Path
from io import BytesIO
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


def clean(text):
    text = text.translate(str.maketrans({'﹚':'）','﹙':'（','﹕':'：','﹁':'「','﹂':'」','﹐':'，','﹒':'。','﹣':'-'}))
    text = re.sub(r'(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])', '', text)
    text = re.sub(r'\s+([，。；：、！？）」])', r'\1', text)
    return re.sub(r'([（「])\s+', r'\1', text).strip()


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def page_selection(value, count):
    if not value:
        return list(range(count))
    chosen = set()
    for part in value.split(','):
        ends = part.strip().split('-')
        if len(ends) not in (1, 2):
            raise ValueError('Use source pages such as 1,3-5')
        first, last = int(ends[0]), int(ends[-1])
        if not 1 <= first <= last <= count:
            raise ValueError('Source page range out of bounds')
        chosen.update(range(first - 1, last))
    return sorted(chosen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--tesseract', type=Path, required=True)
    parser.add_argument('--tessdata', type=Path, required=True)
    parser.add_argument('--font', type=Path, required=True)
    parser.add_argument('--font-index', type=int, default=0)
    parser.add_argument('--lang', default='chi_tra+eng')
    parser.add_argument('--dpi', type=int, default=300)
    parser.add_argument('--pages')
    parser.add_argument('--corrections', type=Path)
    args = parser.parse_args()
    for file in (args.input, args.tesseract, args.font):
        if not file.is_file():
            parser.error(f'Missing file: {file}')
    if not 72 <= args.dpi <= 1200:
        parser.error('DPI must be between 72 and 1200')
    models = [args.tessdata / (lang + '.traineddata') for lang in args.lang.split('+')]
    for model in models:
        if not model.is_file():
            parser.error(f'Missing language model: {model}')
    reader = PdfReader(args.input)
    try:
        indices = page_selection(args.pages, len(reader.pages))
    except ValueError as exc:
        parser.error(str(exc))
    for i in indices:
        if (reader.pages[i].extract_text() or '').strip():
            parser.error(f'Source PDF page {i+1} already has text; inspect/remove old layer first')
    suffix = '_sample' if args.pages else ''
    stem = args.input.stem + suffix
    args.out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {kind: args.out_dir / f'{stem}_{kind}.{ext}' for kind, ext in
               [('searchable','pdf'), ('text','txt'), ('uncertain','json'), ('pages','json')]}
    if any(p.exists() for p in outputs.values()):
        parser.error('An output already exists; use a new folder/version')
    corrections = json.loads(args.corrections.read_text(encoding='utf-8-sig')) if args.corrections else []
    for item in corrections:
        if not isinstance(item.get('page'), int) or not 1 <= item['page'] <= len(reader.pages) or not item.get('old') or not isinstance(item.get('new'), str):
            parser.error('Each correction requires a valid source page, nonempty old text and new text')
    fingerprint = {'source': digest(args.input), 'lang': args.lang, 'dpi': args.dpi,
                   'engine': digest(args.tesseract), 'models': [digest(m) for m in models]}
    cache_id = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()[:24]
    cache = args.out_dir / '.ocr-cache' / cache_id
    cache.mkdir(parents=True, exist_ok=True)
    (cache/'manifest.json').write_text(json.dumps(fingerprint, indent=2), encoding='utf-8')
    raster_doc = pdfium.PdfDocument(str(args.input))
    try:
        for number, i in enumerate(indices, 1):
            base = cache / f'page_{i+1:05}'
            if not base.with_suffix('.tsv').exists() or not base.with_suffix('.txt').exists():
                page = raster_doc[i]
                bitmap = page.render(scale=args.dpi / 72)
                bitmap.to_pil().save(base.with_suffix('.png'))
                bitmap.close()
                page.close()
                env = os.environ.copy()
                env['OMP_THREAD_LIMIT'] = '1'
                result = subprocess.run([str(args.tesseract), str(base.with_suffix('.png')), str(base),
                    '--tessdata-dir', str(args.tessdata), '-l', args.lang, '--dpi', str(args.dpi),
                    '-c', 'tessedit_create_tsv=1', '-c', 'tessedit_create_txt=1'], capture_output=True, env=env)
                if result.returncode or not base.with_suffix('.tsv').exists() or not base.with_suffix('.txt').exists():
                    base.with_suffix('.tsv').unlink(missing_ok=True)
                    base.with_suffix('.txt').unlink(missing_ok=True)
                    raise RuntimeError(f'OCR failed on PDF page {i+1}: {result.stderr.decode(errors="replace")}')
                base.with_suffix('.png').unlink(missing_ok=True)
            print(f'OCR {number}/{len(indices)} (source page {i+1})', flush=True)
    finally:
        raster_doc.close()
    pdfmetrics.registerFont(TTFont('OCR_CJK', str(args.font), subfontIndex=args.font_index))
    if args.pages:
        writer = PdfWriter()
        for i in indices:
            writer.add_page(reader.pages[i])
    else:
        writer = PdfWriter(clone_from=reader)
    all_text, uncertain, info = [], [], []
    for target, source_index in enumerate(indices):
        page = writer.pages[target]
        page.transfer_rotation_to_content()
        width, height = float(page.mediabox.width), float(page.mediabox.height)
        # PDFium rendered the full visible page; reject uncommon shifted/cropped boxes.
        if float(page.mediabox.left) != 0 or float(page.mediabox.bottom) != 0 or list(page.cropbox) != list(page.mediabox):
            raise ValueError(f'Page {source_index+1} has shifted/cropped bounds; normalize its visible box before using helper')
        groups = {}
        with (cache/f'page_{source_index+1:05}.tsv').open(encoding='utf-8') as f:
            for word in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
                if word['level'] == '5' and word['text'].strip():
                    key = tuple(word[k] for k in ('block_num', 'par_num', 'line_num'))
                    groups.setdefault(key, []).append(word)
        buffer = BytesIO()
        layer = canvas.Canvas(buffer, pagesize=(width, height))
        lines = []
        for words in groups.values():
            text = clean(' '.join(w['text'] for w in words))
            for item in corrections:
                if item['page'] == source_index + 1:
                    text = text.replace(item['old'], item['new'])
            left = min(int(w['left']) for w in words)
            right = max(int(w['left']) + int(w['width']) for w in words)
            top = min(int(w['top']) for w in words)
            bottom = max(int(w['top']) + int(w['height']) for w in words)
            scale = 72 / args.dpi
            font_size = max((bottom-top) * scale, 2)
            text_width = pdfmetrics.stringWidth(text, 'OCR_CJK', font_size)
            if text_width:
                obj = layer.beginText(left*scale, height-bottom*scale)
                obj.setFont('OCR_CJK', font_size)
                obj.setTextRenderMode(3)
                obj.setHorizScale((right-left)*scale / text_width*100)
                obj.textOut(text)
                layer.drawText(obj)
            lines.append(text)
            tokens = [w['text'] for w in words if 0 <= float(w['conf']) < 65]
            if tokens:
                uncertain.append({'source_pdf_page': source_index+1, 'text': text, 'low_confidence_tokens': tokens})
        layer.showPage()
        layer.save()
        buffer.seek(0)
        page.merge_page(PdfReader(buffer).pages[0])
        all_text.append(f'\n===== {args.input.name} | 原 PDF 第 {source_index+1} 頁 =====\n'+'\n'.join(lines))
        info.append({'output_page':target+1,'source_pdf_page':source_index+1,'characters':sum(map(len, lines))})
    # No final output is written until every page has been assembled successfully.
    with outputs['searchable'].open('wb') as f:
        writer.write(f)
    outputs['text'].write_text('OCR 文字：未完整逐字校對；頁碼指原 PDF 頁碼。\n'+'\n'.join(all_text), encoding='utf-8-sig')
    outputs['uncertain'].write_text(json.dumps(uncertain, ensure_ascii=False, indent=2), encoding='utf-8')
    outputs['pages'].write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key:str(path) for key,path in outputs.items()}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()