"""Build a static catalog and site from the public HTML files in this repository."""
import json, re, shutil, subprocess
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / '_site'
EXCLUDED = {'_site', 'node_modules', '__pycache__', 'build_catalog.py', 'README.md', 'README.txt', '사용방법.txt'}

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.text = {}, {'title': [], 'h1': []}
        self.capture = None
        self.skip = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and a.get('name') and a.get('content'):
            self.meta[a['name'].lower()] = a['content'].strip()
        if tag in self.text and not self.text[tag] and self.capture is None:
            self.capture = tag
    def handle_endtag(self, tag):
        if tag == self.capture:
            self.capture = None
    def handle_data(self, text):
        if self.capture:
            self.text[self.capture].append(text)

RULES = [
    ('인공지능', r'인공지능|머신.?러닝|딥.?러닝|신경망|학습.?모델|machine.?learning|deep.?learning|neural|\bai\b'),
    ('열역학', r'열역학|열전달|온도|엔트로피|냉동|냉매|heat|thermo|temperature|refriger'),
    ('유체역학', r'유체|유속|베르누이|fluid|bernoulli|flow'),
    ('전기전자', r'전기|전자회로|옴의|전압|전류|electric|circuit|ohm|voltage'),
    ('천문학', r'천문|우주|행성|궤도|astronom|planet|orbit|space'),
    ('디자인', r'디자인|색상|색채|착시|design|color|colour|optical.illusion'),
    ('물리학', r'물리|중력|운동|진동|파동|physics|gravity|motion|wave'),
]

def tidy(s): return ' '.join(s.split())
def date_for(p):
    try:
        dates = subprocess.check_output(['git','log','--follow','--format=%aI','--',p.relative_to(ROOT).as_posix()],cwd=ROOT,stderr=subprocess.DEVNULL,text=True).splitlines()
        if dates: return datetime.fromisoformat(dates[-1]).astimezone(timezone.utc).isoformat()
    except (subprocess.SubprocessError, OSError, ValueError): pass
    return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()

def info(p):
    rel=p.relative_to(ROOT).as_posix(); m=Metadata(); m.feed(p.read_text(encoding='utf-8-sig',errors='replace')); meta=m.meta
    if meta.get('lab:exclude','').lower() in {'true','yes','1'}: return None
    title=tidy(meta.get('lab:title') or ''.join(m.text['h1']) or ''.join(m.text['title']) or p.stem.replace('_',' ').replace('-',' '))
    title=re.sub(r'^Forever Star LAB\s*[|:—–-]\s*','',title,flags=re.I).strip() or p.stem
    description=tidy(meta.get('description') or '직접 실행하며 원리를 알아보는 체험형 실험실입니다.')
    category=tidy(meta.get('lab:category','')) or next((cat for cat,rule in RULES if re.search(rule,' '.join([rel,title,description]).replace('_',' ').replace('-',' '),re.I)), '기타')
    tags=[tidy(t) for t in meta.get('lab:tags','').split(',') if tidy(t)]
    return dict(path=rel,title=title,description=description,category=category,tags=tags,date=date_for(p))

def public(p):
    parts=p.relative_to(ROOT).parts
    return not any(x.startswith('.') or x in EXCLUDED for x in parts) and not p.is_symlink()

def main():
    if SITE.exists(): shutil.rmtree(SITE)
    SITE.mkdir(); labs=[]
    # Snapshot before copying, so the output directory is never scanned.
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file() or not public(p): continue
        rel=p.relative_to(ROOT); dest=SITE/rel; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
        if p.suffix.lower() in {'.html','.htm'} and rel.as_posix().lower() not in {'index.html','404.html'}:
            entry=info(p)
            if entry: labs.append(entry)
    labs.sort(key=lambda x:(x['date'],x['path']),reverse=True)
    template=(ROOT/'index.html').read_text(encoding='utf-8')
    payload=json.dumps(labs,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    pattern=r'(<script id="lab-data" type="application/json">).*?(</script>)'
    result,n=re.subn(pattern,lambda m:m[1]+payload+m[2],template,count=1,flags=re.S)
    if n!=1: raise RuntimeError('index.html catalog marker missing')
    (SITE/'index.html').write_text(result,encoding='utf-8')
    (SITE/'labs.json').write_text(json.dumps(labs,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Built {len(labs)} labs: '+', '.join(l['path'] for l in labs))

if __name__=='__main__': main()
