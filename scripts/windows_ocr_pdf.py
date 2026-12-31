"""Local Windows OCR on scans, with embedded Unicode text and source page markers."""
from pathlib import Path
from io import BytesIO
import argparse,hashlib,json,re,subprocess,sys
import pypdfium2 as pdfium
from pypdf import PdfReader,PdfWriter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image

def clean(t):
 t=t.translate(str.maketrans({'﹚':'）','﹙':'（','﹕':'：','﹁':'「','﹂':'」','﹐':'，','﹒':'。'}))
 t=re.sub(r'(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])','',t)
 t=re.sub(r'(?<=\d)\s*,\s*(?=\d)',',',t)
 t=re.sub(r'(?<=[\u3400-\u9fff])\s*,\s*','，',t)
 t=re.sub(r'(?<=[\u3400-\u9fff])\s*\?','？',t)
 t=re.sub(r'\s+([，。；：、！？）」])',r'\1',t)
 return re.sub(r'([（「])\s+',r'\1',t).strip()
def hash_file(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def main():
 a=argparse.ArgumentParser(description=__doc__)
 a.add_argument('input',type=Path);a.add_argument('--out-dir',type=Path,required=True)
 a.add_argument('--name');a.add_argument('--pages');a.add_argument('--language',default='zh-Hant-HK')
 a.add_argument('--font',type=Path,default=Path('C:/Windows/Fonts/msjh.ttc'))
 a.add_argument('--navigation-from',type=Path);a.add_argument('--corrections',type=Path)
 a.add_argument('--max-edge',type=int,default=2400);a.add_argument('--dpi',type=int,default=450)
 args=a.parse_args()
 if not 500<=args.max_edge<=2600:a.error('max-edge must be 500..2600')
 reader=PdfReader(args.input);indices=list(range(len(reader.pages)))
 if args.pages:
  indices=[]
  for part in args.pages.split(','):
   ends=list(map(int,part.split('-')));indices.extend(range(ends[0]-1,ends[-1]))
  indices=sorted(set(indices))
  if not indices or min(indices)<0 or max(indices)>=len(reader.pages):a.error('Invalid page selection')
 for i in indices:
  if (reader.pages[i].extract_text() or '').strip():a.error('Input has a text layer; use the image-only original instead of stacking OCR layers')
 args.out_dir.mkdir(parents=True,exist_ok=True)
 stem=(args.name or args.input.stem)+('_sample' if args.pages else '')
 paths={k:args.out_dir/f'{stem}_{k}.{ext}' for k,ext in [('searchable','pdf'),('text','txt'),('pages','json'),('uncertain','json')]}
 if any(p.exists() for p in paths.values()):a.error('Outputs exist; choose a new version/folder')
 ps=Path(__file__).with_name('windows_ocr_batch.ps1')
 fingerprint={'source':hash_file(args.input),'engine':'Windows.Media.Ocr','language':args.language,'max_edge':args.max_edge,'dpi':args.dpi,'ps_hash':hash_file(ps),'windows_version':sys.getwindowsversion().build}
 cache=args.out_dir/'.windows-ocr-cache'/hashlib.sha256(json.dumps(fingerprint,sort_keys=True).encode()).hexdigest()[:24]
 cache.mkdir(parents=True,exist_ok=True);jobs=[]
 doc=pdfium.PdfDocument(str(args.input))
 for i in indices:
  base=cache/f'page_{i+1:05}';out=base.with_suffix('.json');impath=base.with_suffix('.png')
  if out.exists():
   try:
    existing=json.loads(out.read_text(encoding='utf-8-sig'))
    if existing.get('page')!=i+1 or not isinstance(existing.get('lines'),list):raise ValueError('Invalid cached OCR')
   except (ValueError,json.JSONDecodeError):out.unlink()
  if not out.exists():
   page=doc[i];bitmap=page.render(scale=args.dpi/72);im=bitmap.to_pil()
   im.thumbnail((args.max_edge,args.max_edge),Image.Resampling.LANCZOS);im.save(impath)
   bitmap.close();page.close()
  jobs.append({'page':i+1,'image':str(impath.resolve()),'output':str(out.resolve())})
 doc.close()
 manifest=cache/'manifest.json';manifest.write_text(json.dumps({'language':args.language,'jobs':jobs,'fingerprint':fingerprint},ensure_ascii=False),encoding='utf-8')
 # Inline invocation does not change system execution policy.
 quoted=str(ps.resolve()).replace("'","''");mf=str(manifest.resolve()).replace("'","''")
 subprocess.run(['powershell.exe','-NoProfile','-Command',f"& ([scriptblock]::Create((Get-Content -LiteralPath '{quoted}' -Raw))) -Manifest '{mf}'"],check=True)
 corrections=json.loads(args.corrections.read_text(encoding='utf-8-sig')) if args.corrections else []
 for c in corrections:
  if not isinstance(c.get('page'),int) or not 1<=c['page']<=len(reader.pages) or not c.get('old') or not isinstance(c.get('new'),str):a.error('Invalid page-scoped correction')
 pdfmetrics.registerFont(TTFont('WindowsOCR_CJK',str(args.font),subfontIndex=0))
 writer=PdfWriter(clone_from=reader) if not args.pages else PdfWriter()
 if args.pages:
  for i in indices:writer.add_page(reader.pages[i])
 if args.navigation_from and not args.pages:
  nav=PdfReader(args.navigation_from)
  if len(nav.pages)!=len(reader.pages):a.error('Navigation page count differs')
  if not reader.outline:
   def outlines(items,parent=None):
    last=None
    for item in items:
     if isinstance(item,list):outlines(item,last or parent)
     else:
      n=nav.get_destination_page_number(item)
      if n is not None and 0<=n<len(reader.pages):last=writer.add_outline_item(item.title,n,parent=parent)
   outlines(nav.outline)
 texts=[];info=[];uncertain=[]
 for target,i in enumerate(indices):
  p=writer.pages[target];p.transfer_rotation_to_content();width,height=float(p.mediabox.width),float(p.mediabox.height)
  if list(p.cropbox)!=list(p.mediabox) or float(p.mediabox.left) or float(p.mediabox.bottom):raise ValueError('Normalize shifted/cropped source bounds first')
  rec=json.loads((cache/f'page_{i+1:05}.json').read_text(encoding='utf-8-sig'))
  mem=BytesIO();c=canvas.Canvas(mem,pagesize=(width,height));lines=[];applied=[]
  for line in rec['lines']:
   t=clean(line['text'])
   for fix in corrections:
    if fix['page']==i+1 and fix['old'] in t:
     t=t.replace(fix['old'],fix['new']);applied.append(fix)
   words=line['words']
   if not words or not t:continue
   left=min(w['x'] for w in words);right=max(w['x']+w['width'] for w in words)
   top=min(w['y'] for w in words);bottom=max(w['y']+w['height'] for w in words)
   fs=max((bottom-top)*height/rec['height'],2)
   obj=c.beginText(left*width/rec['width'],height-bottom*height/rec['height']);obj.setFont('WindowsOCR_CJK',fs);obj.setTextRenderMode(3)
   tw=pdfmetrics.stringWidth(t,'WindowsOCR_CJK',fs);obj.setHorizScale((right-left)*width/rec['width']/tw*100);obj.textOut(t);c.drawText(obj)
   lines.append(t)
  c.showPage();c.save();mem.seek(0);p.merge_page(PdfReader(mem).pages[0])
  text='\n'.join(lines);texts.extend([f'\n===== {args.input.name} | 原 PDF 第 {i+1} 頁 =====\n',text])
  info.append({'pdf_page':i+1,'chars':len(text),'engine':'Windows.Media.Ocr','language':args.language,'proofread':False,'verified_corrections':applied,'confidenceAvailable':False})
  if not text:uncertain.append({'pdf_page':i+1,'reason':'No recognized text: inspect blank or image-only page'})
  if rec.get('angle') and abs(rec['angle'])>1:uncertain.append({'pdf_page':i+1,'reason':'OCR text angle','angle':rec['angle']})
 with paths['searchable'].open('wb') as f:writer.write(f)
 paths['text'].write_text('\n'.join(texts),encoding='utf-8')
 paths['pages'].write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
 paths['uncertain'].write_text(json.dumps({'notice':'Windows OCR supplies no character confidence. Empty review list does not mean error-free. All pages remain unproofread except documented exact corrections.','issues':uncertain,'fingerprint':fingerprint},ensure_ascii=False,indent=2),encoding='utf-8')
 print('COMPLETE',paths['searchable'],flush=True)
if __name__=='__main__':main()
