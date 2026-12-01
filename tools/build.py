#!/usr/bin/env python3
"""Stamp asset versions into docs/index.html and regenerate docs/sw.js.
Run after changing any file in docs/:  python3 tools/build.py
Each data/map file gets a content hash (?v=...). Phones keep cached copies
across updates and only re-download files whose hash changed."""
import hashlib, json, os, re, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent / 'docs'
ASSETS = ['data.json', 'sources.json', 'gmuhr.txt', 'cpwacc.txt', 'extra.json', 'veg.png', 'elkrange.png', 'own.png', 'wolf.png', 'elev2.png']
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
idx = re.sub(r'<span id="bDate">[^<]*</span>', '<span id="bDate">' + datetime.date.today().strftime('%b %-d, %Y') + '</span>', idx, count=1)
(ROOT / 'index.html').write_text(idx)
ver = hashlib.sha1((idx + json.dumps(av)).encode()).hexdigest()[:10]
urls = [f'{a}?v={v}' for a, v in av.items()]
core = ['./', 'index.html', 'firebase-config.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png', 'icons/favicon-32.png', 'icons/favicon-48.png', 'icons/favicon-96.png', 'icons/icon-192-round.png', 'vendor/fonts/barlow/Barlow-400-latin.woff2', 'vendor/fonts/barlow/Barlow-500-latin.woff2', 'vendor/fonts/barlow/Barlow-600-latin.woff2', 'vendor/fonts/barlow/BarlowCondensed-600-latin.woff2', 'vendor/fonts/barlow/BarlowCondensed-700-latin.woff2']
first = [u for u in urls if u.split('?')[0] in ('data.json', 'gmuhr.txt', 'cpwacc.txt', 'extra.json', 'veg.png', 'elkrange.png', 'own.png', 'wolf.png', 'elev2.png') or (u.startswith('roads/') and not u.split('?')[0].endswith('m.json'))]
sw = (pathlib.Path(__file__).parent / 'sw.template.js').read_text()
sw = sw.replace('__VERSION__', ver).replace('__CORE__', json.dumps(core)).replace('__ASSETS__', json.dumps(urls)).replace('__FIRST__', json.dumps(first))
(ROOT / 'sw.js').write_text(sw)
print('version', ver, '·', len(urls), 'assets ·', round(sum(avs.values()) / 1e6, 1), 'MB')
