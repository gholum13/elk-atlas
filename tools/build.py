#!/usr/bin/env python3
"""Stamp asset versions into docs/index.html and regenerate docs/sw.js.
Run after changing any file in docs/:  python3 tools/build.py
Each data/map file gets a content hash (?v=...). Phones keep cached copies
across updates and only re-download files whose hash changed."""
import hashlib, json, os, re, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent / 'docs'
ASSETS = ['data.json', 'sources.json', 'verify.json', 'gmuhr.txt', 'cpwacc.txt', 'extra.json', 'veg.png', 'elkrange.png', 'own.png', 'wolf.png', 'elev2.png']
ASSETS += sorted('roads/' + f for f in os.listdir(ROOT / 'roads') if f.endswith('.json'))
ASSETS += sorted('terrain/' + f for f in os.listdir(ROOT / 'terrain') if f.endswith('.jpg'))
for st in sorted(os.listdir(ROOT / 'states')) if (ROOT / 'states').exists() else []:
    d = 'states/' + st + '/'
    ASSETS += [d + f for f in ['data.json', 'gmuhr.txt', 'cpwacc.txt', 'extra.json', 'veg.png', 'elkrange.png', 'own.png', 'wolf.png', 'elev2.png'] if (ROOT / d / f).exists()]
    for sub, ext in (('roads/', '.json'), ('terrain/', '.jpg')):  # a species folder (states/wd) may share the roads of its state
        if (ROOT / d / sub).exists():
            ASSETS += sorted(d + sub + f for f in os.listdir(ROOT / d / sub) if f.endswith(ext))
ASSETS += ['vendor/maplibre/maplibre-gl.js', 'vendor/maplibre/maplibre-gl.css']
h = lambda p: hashlib.sha1((ROOT / p).read_bytes()).hexdigest()[:10]
av = {a: h(a) for a in ASSETS}
avs = {a: (ROOT / a).stat().st_size for a in ASSETS}
idx = (ROOT / 'index.html').read_text()
idx = re.sub(r'const AV=\{.*?\}/\*AV\*/;', 'const AV=' + json.dumps(av, separators=(',', ':')) + '/*AV*/;', idx, count=1, flags=re.S)
idx = re.sub(r'const AVS=\{.*?\}/\*AVS\*/;', 'const AVS=' + json.dumps(avs, separators=(',', ':')) + '/*AVS*/;', idx, count=1, flags=re.S)
import datetime
# app version shown at the bottom of the page (and in error reports): the patch number goes up whenever the page or any
# data file changes; `--minor` or `--major` bumps those instead. tools/version.json keeps the last number and content hash.
VF = pathlib.Path(__file__).parent / 'version.json'
vj = json.loads(VF.read_text()) if VF.exists() else {'ver': '1.0.0', 'hash': ''}
norm = re.sub(r'<span id="bVer">[^<]*</span>|<span id="bDate">[^<]*</span>', '', idx)
h = hashlib.sha1(norm.encode()).hexdigest()
if h != vj['hash'] or '--minor' in sys.argv or '--major' in sys.argv:
    M, m, pt = map(int, vj['ver'].split('.'))
    if '--major' in sys.argv: M, m, pt = M + 1, 0, 0
    elif '--minor' in sys.argv: m, pt = m + 1, 0
    else: pt += 1
    vj = {'ver': f'{M}.{m}.{pt}', 'hash': h, 'date': datetime.date.today().isoformat()}
    VF.write_text(json.dumps(vj, indent=1) + '\n')
idx = re.sub(r'<span id="bVer">[^<]*</span>', '<span id="bVer">' + vj['ver'] + '</span>', idx, count=1)
idx = re.sub(r'<span id="bDate">[^<]*</span>', '<span id="bDate">' + datetime.date.fromisoformat(vj.get('date') or datetime.date.today().isoformat()).strftime('%b %-d, %Y') + '</span>', idx, count=1)
(ROOT / 'index.html').write_text(idx)
ver = hashlib.sha1((idx + json.dumps(av)).encode()).hexdigest()[:10]
# states/, roads/ and terrain/ are served from the Cloudflare R2 bucket (uploaded by .github/workflows/r2-sync.yml)
RB = re.search(r"const RB='([^']*)'/\*RB\*/", idx).group(1)
remote = lambda a: a.split('/')[0] in ('states', 'roads', 'terrain')
urls = [f'{RB if remote(a) else ""}{a}?v={v}' for a, v in av.items()]
core = ['./', 'index.html', 'firebase-config.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/touch-180.png', 'favicon.ico', 'icons/tab-32.png', 'icons/tab-48.png', 'icons/tab-96.png', 'icons/tab-192.png', 'vendor/fonts/barlow/Barlow-400-latin.woff2', 'vendor/fonts/barlow/Barlow-500-latin.woff2', 'vendor/fonts/barlow/Barlow-600-latin.woff2', 'vendor/fonts/barlow/BarlowCondensed-600-latin.woff2', 'vendor/fonts/barlow/BarlowCondensed-700-latin.woff2']
first = [u for u in urls if u.split('?')[0].replace(RB, '') in ('data.json', 'gmuhr.txt', 'cpwacc.txt', 'extra.json', 'veg.png', 'elkrange.png', 'own.png', 'wolf.png', 'elev2.png') or (u.replace(RB, '').startswith('roads/') and not u.split('?')[0].endswith('m.json'))]
sw = (pathlib.Path(__file__).parent / 'sw.template.js').read_text()
sw = sw.replace('__RB__', RB.rstrip('/')).replace('__VERSION__', ver).replace('__CORE__', json.dumps(core)).replace('__ASSETS__', json.dumps(urls)).replace('__FIRST__', json.dumps(first))
(ROOT / 'sw.js').write_text(sw)
print('app v' + vj['ver'] + ' · cache', ver, '·', len(urls), 'assets ·', round(sum(avs.values()) / 1e6, 1), 'MB')
