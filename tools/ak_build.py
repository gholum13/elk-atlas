#!/usr/bin/env python3
"""Build the Alaska caribou (docs/states/ak/) and moose (docs/states/am/) atlas data, same formats as wy_build.py.
Stages: python3 ak_build.py land gmu elev veg range terr roads pois codes ux
Grid must match GRIDS.AK in docs/index.html. The map stops at 180°: the western Aleutians (Unit 10 west of the date line)
are left out. Inputs come from tools/ak_dl.py, ak_harv_dl.sh and ak_regs.py (/home/claude/data/ak/)."""
import json, sys, os, math, re, collections, numpy as np
from PIL import Image
X0, Y0, W, H = -179.3, 71.5, 49.4, 20.4
OCS, RCS, ECS, VCS, WCS, GCS = .01, .05, .01, .01, .02, .01
LAT = 61.0
D = '/home/claude/data/ak/'; ROOT = '/home/claude/elk-atlas/docs/states/'
OUT = ROOT + 'ak/'; OUTM = ROOT + 'am/'
for o in (OUT, OUTM): os.makedirs(o, exist_ok=True)
OW, OH = round(W / OCS), round(H / OCS)
def T(cs):
    from rasterio.transform import from_origin; return from_origin(X0, Y0, cs, cs)
def gj(fn): return json.load(open(D + fn))['features']
def raster(shapes, cs, fill=0, dtype='uint8', all_touched=False):
    from rasterio import features
    shapes = [s for s in shapes if s[0]]
    if not shapes: return np.zeros((round(H / cs), round(W / cs)), dtype)
    return features.rasterize(shapes, out_shape=(round(H / cs), round(W / cs)), transform=T(cs), fill=fill, dtype=dtype, all_touched=all_touched)
def uid(c):
    """ADF&G subunit code to the app's unit number: '13A' -> 131, '18Z' -> 180 (D.ulab keeps the label)"""
    return int(c[:2]) * 10 + (0 if c[2] == 'Z' else ord(c[2]) - 64)
def ulabel(c): return str(int(c[:2])) + ('' if c[2] == 'Z' else c[2])
def clip_west(geom):
    """keep the part east of 180° (the map's west edge)"""
    from shapely.geometry import shape, box, mapping
    g = shape(geom)
    if not g.is_valid: g = g.buffer(0)
    s = g.intersection(box(-179.99, 50, -129, 72))
    return mapping(s) if not s.is_empty else None
def districts():
    G = {}
    for f in gj('gmu.geojson'):
        c = f['properties']['UnitSub']; g = clip_west(f['geometry'])
        if g: G[uid(c)] = {'type': 'Feature', 'properties': {'code': c, 'label': ulabel(c), 'sqmi': f['properties']['SqMi']}, 'geometry': g}
    return G
def loadjson(fn, default):
    try: return json.load(open(fn))
    except Exception: return default
def dsave(upd, out=OUT):
    d = loadjson(out + 'data.json', {}); d.update(upd); json.dump(d, open(out + 'data.json', 'w'), separators=(',', ':'))

# ---------------------------------------------------------------- land
# app classes: 1 BLM, 2 Forest Service, 3 wilderness, 4 state, 5 other federal open to hunting (refuges, national preserves),
# 6 outside the state, 7 private or closed (Native corporation land, other private, military, national parks and monuments)
def land():
    G = districts()
    from shapely.geometry import shape
    LC = {'Bureau of Land Management': 1, 'Forest Service': 2, 'State Patent or TA': 4, 'State Selected': 4, 'Fish and Wildlife Service': 5,
          'Native Selected': 1, 'National Park Service': 7, 'Native Patent or IC': 7, 'Private': 7, 'Military': 7, 'Metlakatla Indian Res.': 7, 'Water': 0}
    F = gj('land.geojson'); ras = np.zeros((OH, OW), np.uint8)
    for k in (0, 4, 1, 5, 2, 7):   # later wins
        m = raster([(f['geometry'], 1) for f in F if LC.get(f['properties']['STATUS_TYP']) == k and f['geometry']], OCS); ras[m == 1] = k
    # national preserves (sport hunting allowed) are open federal land; parks and monuments stay closed
    pres = [(f['geometry'], 1) for f in gj('nps.geojson') if f['geometry'] and 'Preserve' in (f['properties'].get('UNIT_TYPE') or '')]
    pm = raster(pres, OCS); ras[(pm == 1) & (ras == 7)] = 5
    wild = [(f['geometry'], 1) for f in gj('wild.geojson') if f['geometry']] if os.path.exists(D + 'wild.geojson') else []
    wm = raster(wild, OCS); ras[(wm == 1) & ((ras == 1) | (ras == 2) | (ras == 5))] = 3
    lab = raster([(f['geometry'], u) for u, f in G.items()], OCS, dtype='int32')
    stm = raster([(f['geometry'], 1) for f in gj('state.geojson')], OCS)
    ras[(lab == 0) & (stm == 1) & (ras != 0)] = 7
    cl = raster([(f['geometry'], 1) for f in gj('closed.geojson') if f['geometry']], OCS); ras[cl == 1] = 7   # ADF&G closed areas
    ras[(stm == 0) & (lab == 0)] = 6
    Image.fromarray(ras, 'L').save(OUT + 'own.png', optimize=True)
    np.save(D + 'own.npy', ras); np.save(D + 'lab.npy', lab)
    print('own', collections.Counter(ras.ravel().tolist()))
    sc = (OCS / .005) ** 2; st = []
    for u in sorted(G):
        m = lab == u; cnt = np.bincount((ras[m] & 7), minlength=8)
        st.append(f"{u}:" + ",".join(str(round(float(v) * sc, 1)).rstrip('0').rstrip('.') for v in cnt))
    f = round(RCS / OCS); rh, rw = OH // f, OW // f
    cls = (ras & 7)[:rh * f, :rw * f].reshape(rh, f, rw, f).transpose(0, 2, 1, 3).reshape(rh, rw, f * f)
    maj = np.apply_along_axis(lambda v: np.bincount(v, minlength=8).argmax(), 2, cls)
    code = '.BFWSR_X'; rows = []
    for y in range(rh):
        s = ''; x = 0
        while x < rw:
            v = maj[y, x]; e = x
            while e + 1 < rw and maj[y, e + 1] == v: e += 1
            n = e - x + 1; s += code[v] + (str(n) if n > 1 else ''); x = e + 1
        rows.append(s)
    # special areas as labelled outlines (like the access layers elsewhere): controlled use and management areas
    def ring_enc(r):
        x = y = 0; t = []
        for p in r:
            X = round((p[0] - X0) * 1e5); Y = round((Y0 - p[1]) * 1e5); t.append(f'{X-x},{Y-y}'); x, y = X, Y
        return ' '.join(t)
    labs = []; accl = []
    for fn, typ in (('cua.geojson', 'CUA'), ('mgmt.geojson', 'MA'), ('closed.geojson', 'CA')):
        for f in gj(fn):
            g = clip_west(f['geometry']) if f['geometry'] else None
            if not g: continue
            sh = shape(g).simplify(.002); ps = [sh] if sh.geom_type == 'Polygon' else list(sh.geoms)
            nm = (f['properties'].get('AREANAME') or typ).replace('|', '/').strip()
            c = sh.representative_point(); ac = round(float(f['properties'].get('SqMi') or 0) * 640)
            labs.append(f"{nm}|{typ}|{ac}|{c.x:.3f}|{c.y:.3f}")
            accl.append(f"{typ}|{nm}|https://www.adfg.alaska.gov/index.cfm?adfg=huntingmaps.restrictions:" + '|'.join(ring_enc(list(r.coords)) for pg in ps for r in [pg.exterior] + list(pg.interiors)))
    open(OUT + 'cpwacc.txt', 'w').write('\n'.join(accl))
    dsave({'stats': '\n'.join(st), 'ras': '\n'.join(rows), 'cpwMask': '', 'cpwLab': '\n'.join(labs)})
    print('special areas', len(labs), 'ras', rw, rh)

# ---------------------------------------------------------------- units
def gmu():
    G = districts(); lines = []
    from shapely.geometry import shape
    for u in sorted(G):
        sh = shape(G[u]['geometry']).simplify(.01, preserve_topology=True)
        ps = [sh] if sh.geom_type == 'Polygon' else list(sh.geoms); parts = []
        for pg in ps:
            if pg.area < .002: continue                               # specks and small islands at this scale
            for r in [pg.exterior] + list(pg.interiors):
                x = y = 0; t = []
                for lo, la in list(r.coords)[:-1]:
                    X = round((lo - X0) / GCS); Y = round((Y0 - la) / GCS)
                    if t and X == x and Y == y: continue
                    t.append(f'{X-x},{Y-y}'); x, y = X, Y
                if len(t) >= 3: parts.append(' '.join(t))
        lines.append(f"{u}:" + '|'.join(parts))
    for o in (OUT, OUTM): dsave({'gmu': '\n'.join(lines)}, o)
    fc = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"GMUID": u}, "geometry": G[u]['geometry']} for u in G]}
    hf = D + 'hd_gmuid.geojson'; json.dump(fc, open(hf, 'w'))
    os.system(f"python3 {os.path.dirname(os.path.abspath(__file__))}/gmu_hr.py {hf} {OUT}gmuhr.txt 5 {X0} {Y0} {LAT}")
    os.system(f"cp {OUT}gmuhr.txt {OUTM}gmuhr.txt")

# ---------------------------------------------------------------- rasters
def _get(u, tries=6):
    import subprocess, time
    for t in range(tries):
        r = subprocess.run(["curl", "-s", "-m", "300", u], capture_output=True)
        if r.stdout[:4] in (b'\x89PNG', b'II*\x00', b'MM\x00*'): return r.stdout
        time.sleep(3 * (t + 1))
    raise RuntimeError(u[:120])
def elev():
    import io, tifffile
    B = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    nx, ny = round(W / ECS), round(H / ECS); a = np.zeros((ny, nx)); step = 1000
    for ty in range(0, ny, step):
        for tx in range(0, nx, step):
            w, h = min(step, nx - tx), min(step, ny - ty); bx = X0 + tx * ECS; by = Y0 - ty * ECS
            u = f"{B}?bbox={bx},{by-h*ECS},{bx+w*ECS},{by}&bboxSR=4326&imageSR=4326&size={w},{h}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&compression=LZW&f=image"
            a[ty:ty + h, tx:tx + w] = tifffile.imread(io.BytesIO(_get(u))).astype(float)
    a[(a < -100) | ~np.isfinite(a)] = 0
    ft = np.clip(np.round(a * 3.28084), 0, 65535).astype(np.uint16); t10 = np.round(ft / 10).astype(np.uint16)
    rgb = np.zeros(a.shape + (3,), np.uint8); rgb[..., 0] = t10 >> 8; rgb[..., 1] = t10 & 255
    Image.fromarray(rgb, 'RGB').save(OUT + 'elev2.png', optimize=True)
    for n, lo, la in [('Denali 20310', -151.007, 63.069), ('Anchorage ~100', -149.9, 61.22), ('Fairbanks ~440', -147.72, 64.84)]:
        print(n, ft[int((Y0 - la) / ECS), int((lo - X0) / ECS)])
def veg():
    """NLCD 2016 Alaska land cover, folded into the app's cover classes (dwarf shrub, sedge and moss tundra go with grassland/shrub)"""
    import io
    pal = {11: '476ba0', 12: 'd1dde0', 21: 'ddc9c9', 22: 'd89382', 23: 'ed0000', 24: 'aa0000', 31: 'b2ada3', 41: '68aa63', 42: '1c6330', 43: 'b5c98e',
           51: 'a58c30', 52: 'ccba7c', 71: 'e2e2c1', 72: 'c9c977', 73: '99c147', 74: '77ad93', 81: 'dbd83d', 82: 'aa7028', 90: 'bad8ea', 95: '70a3ba'}
    cls = {11: 1, 12: 3, 21: 2, 22: 2, 23: 2, 24: 2, 31: 3, 41: 4, 42: 5, 43: 6, 51: 7, 52: 7, 71: 8, 72: 8, 73: 8, 74: 8, 81: 9, 82: 9, 90: 10, 95: 10}
    P = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in pal.values()]); V = np.array([cls[k] for k in pal])
    nx, ny = round(W / VCS), round(H / VCS); out = np.zeros((ny, nx), np.uint8); step = 1500
    B = "https://www.mrlc.gov/geoserver/mrlc_display/NLCD_2016_Land_Cover_AK/wms?service=WMS&version=1.1.1&request=GetMap&layers=NLCD_2016_Land_Cover_AK&styles=&srs=EPSG:4326&format=image/png&transparent=true"
    for ty in range(0, ny, step):
        for tx in range(0, nx, step):
            w, h = min(step, nx - tx), min(step, ny - ty); bx = X0 + tx * VCS; by = Y0 - ty * VCS
            im = np.array(Image.open(io.BytesIO(_get(f"{B}&bbox={bx},{by-h*VCS},{bx+w*VCS},{by}&width={w}&height={h}"))).convert('RGBA')).astype(int)
            d = ((im[..., None, :3] - P[None, None]) ** 2).sum(-1); k = d.argmin(-1)
            o = V[k].astype(np.uint8); o[(im[..., 3] < 128) | (d.min(-1) > 600)] = 0; out[ty:ty + h, tx:tx + w] = o
    Image.fromarray(out, 'L').save(OUT + 'veg.png', optimize=True); print('veg', collections.Counter(out.ravel().tolist()))
def range_():
    """species range (ADF&G home ranges): bit 0 = range; no winter range or wolf layer here"""
    nx, ny = round(W / WCS), round(H / WCS); z = np.zeros((ny, nx), np.uint8)
    for fn, out in (('caribou.geojson', OUT), ('moose.geojson', OUTM)):
        m = raster([(clip_west(f['geometry']), 1) for f in gj(fn) if f['geometry']], WCS)
        Image.fromarray(m.astype(np.uint8), 'L').save(out + 'elkrange.png', optimize=True); print(fn, float(m.mean()))
    Image.fromarray(z, 'L').save(OUT + 'wolf.png', optimize=True)

# ---------------------------------------------------------------- terrain per unit (shaded relief with elevation tints, sea level to ice)
def terr():
    import subprocess, io, tifffile, time
    from scipy import ndimage
    from PIL import ImageDraw
    from skimage import measure
    from matplotlib.path import Path
    from concurrent.futures import ThreadPoolExecutor
    B = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    TP = D + 'tp/'; os.makedirs(OUT + 'terrain', exist_ok=True); os.makedirs(TP, exist_ok=True)
    d = json.load(open(OUT + 'data.json')); G = {}
    for ln in d['gmu'].split('\n'):
        u, v = ln.split(':'); rings = []
        for r in v.split('|'):
            x = y = 0; pts = []
            for p in r.split():
                a, b = map(int, p.split(',')); x += a; y += b; pts.append((X0 + x * GCS, Y0 - y * GCS))
            rings.append(np.array(pts))
        G[int(u)] = rings
    def get(bb, w, h):
        u = f"{B}?bbox={bb[0]},{bb[1]},{bb[2]},{bb[3]}&bboxSR=4326&imageSR=4326&size={w},{h}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&compression=LZW&f=image"
        for t in range(8):
            r = subprocess.run(["curl", "-s", "-m", "240", u], capture_output=True)
            if t: time.sleep(2 * t)
            try:
                a = tifffile.imread(io.BytesIO(r.stdout)).astype(float)
                if a.shape == (h, w): return a
            except Exception: pass
        raise RuntimeError('fail')
    stops = [(0, (196, 214, 170)), (500, (170, 198, 142)), (1500, (140, 176, 116)), (2500, (150, 162, 120)), (3500, (168, 156, 124)), (5000, (150, 138, 118)), (7000, (176, 168, 156)), (9000, (214, 214, 214)), (14000, (246, 246, 248))]
    def tint(ft):
        e = [s[0] for s in stops]; return np.stack([np.interp(ft, e, [s[1][k] for s in stops]) for k in range(3)], -1)
    def one(u):
        pf = f'{TP}{u}.json'
        if os.path.exists(pf) and not os.environ.get('FORCE'): return json.load(open(pf))
        try: return _one(u)
        except Exception as e: print('FAIL', u, e, flush=True); return [u, None, None]
    def _one(u):
        pf = f'{TP}{u}.json'; rings = G[u]; allp = np.vstack(rings); x0, y0 = allp.min(0); x1, y1 = allp.max(0)
        mx = max((x1 - x0) * .08, .1); my = max((y1 - y0) * .08, .05); bb = [round(float(x0 - mx), 4), round(float(y0 - my), 4), round(float(x1 + mx), 4), round(float(y1 + my), 4)]
        kk = np.cos(np.radians((bb[1] + bb[3]) / 2)); ar = (bb[2] - bb[0]) * kk / (bb[3] - bb[1])
        w = 1500 if ar >= 1 else int(1500 * ar); h = int(w / ar)
        if h > 1500: h = 1500; w = int(h * ar)
        z = get(bb, w, h); z[(z < -100) | ~np.isfinite(z)] = np.nan
        sea = np.isnan(z) | (z <= 0.5); z = np.where(np.isnan(z), 0, z)
        mxm = (bb[2] - bb[0]) / w * 111320 * kk; mym = (bb[3] - bb[1]) / h * 111320
        gy, gx = np.gradient(ndimage.gaussian_filter(z, 0.6), mym, mxm)
        slope = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy)
        az, alt = np.radians(315), np.radians(42)
        hs = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - asp), 0, 1)
        ft = z * 3.28084
        rgb = np.clip(tint(ft) * (0.42 + 0.68 * hs[..., None]), 0, 255); rgb[sea] = (165, 196, 222)
        im = Image.fromarray(rgb.astype(np.uint8)); dr = ImageDraw.Draw(im)
        fs = ndimage.gaussian_filter(ft, 1.2); span = bb[2] - bb[0]
        step = 500 if span < 2 else 1000 if span < 5 else 2000
        for lev in range(step, int(np.nanmax(fs)) + 1, step):
            idx = lev % (step * 5) == 0
            for cn in measure.find_contours(fs, lev):
                if len(cn) < 10: continue
                dr.line([(p[1], p[0]) for p in cn[::2]], fill=(55, 45, 34) if idx else (110, 98, 82), width=1)
        im.save(OUT + f'terrain/t{u}.jpg', quality=72, optimize=True, progressive=True)
        yy, xx = np.mgrid[0:h, 0:w]; lon = bb[0] + (xx + .5) / w * (bb[2] - bb[0]); la = bb[3] - (yy + .5) / h * (bb[3] - bb[1])
        ins = np.zeros((h, w), bool); P = np.c_[lon.ravel(), la.ravel()]
        for r in rings: ins ^= Path(r).contains_points(P).reshape(h, w)
        f2 = ft[ins & ~sea]; sl = np.degrees(slope[ins & ~sea])
        st = [int(f2.min()), int(np.median(f2)), int(f2.max()), round(float((f2 > 3000).mean()), 3), round(float((f2 > 6000).mean()), 3), round(float((sl > 30).mean()), 3)] if f2.size else None
        json.dump([u, bb, st], open(pf, 'w')); return u, bb, st
    meta = {}; stats = {}
    with ThreadPoolExecutor(4) as ex:
        for i, (u, bb, st) in enumerate(ex.map(one, sorted(G))):
            if bb: meta[u] = bb; stats[u] = st
            if i % 10 == 0: print(i, u, st, flush=True)
    for o in (OUT, OUTM): dsave({'terr': meta, 'terrStats': stats}, o)
    os.system(f"mkdir -p {OUTM}terrain")   # moose reads the caribou folder's terrain images (SBASE)
    print('terr done', len(meta))

# ---------------------------------------------------------------- roads: TIGER primary and secondary roads only (most of Alaska is reached by plane or boat)
def roads():
    def paths(g):
        if not g: return []
        return [g['coordinates']] if g['type'] == 'LineString' else g['coordinates'] if g['type'] == 'MultiLineString' else []
    enc = []; tab = {}; hw = []
    for fn, c, hc in (('tsec.geojson', 8, 1), ('tprim.geojson', 7, 2)):
        for f in gj(fn):
            nm = (f['properties'].get('NAME') or '').strip() or 'Highway'; i = tab.setdefault(f"{nm}||||", len(tab))
            for p in paths(f['geometry']):
                p = [q for q in p if X0 <= q[0] <= X0 + W and Y0 - H <= q[1] <= Y0]
                if len(p) < 2: continue
                x0 = round((p[0][0] - X0) * 1e5); y0 = round((Y0 - p[0][1]) * 1e5); t = [f"{c},{i},{x0},{y0}"]; px, py = x0, y0
                for x, y in p[1:]:
                    X = round((x - X0) * 1e5); Y = round((Y0 - y) * 1e5)
                    if X == px and Y == py: continue
                    t.append(f"{X-px},{Y-py}"); px, py = X, Y
                if len(t) > 1: enc.append(' '.join(t))
                q = [(round(x, 2), round(y, 2)) for x, y in p]; q = [v for k, v in enumerate(q) if k == 0 or v != q[k - 1]]
                if len(q) > 1: hw.append(f"{hc} " + ' '.join(f"{x},{y}" for x, y in q))
    json.dump({'q': 100000, 'info': list(tab.keys()), 'ln': '\n'.join(enc)}, open(D + 'roads.json', 'w'), separators=(',', ':'))
    os.system(f"python3 {os.path.dirname(os.path.abspath(__file__))}/roads_cells.py {D}roads.json {OUT}roads {X0} {Y0}")
    for o in (OUT, OUTM): dsave({'hw': '\n'.join(hw)}, o)
    print('roads', len(enc), 'hw', len(hw))

# ---------------------------------------------------------------- towns and ADF&G offices (phone numbers as printed in the 2027-28 Drawing Supplement)
def pois():
    towns = []
    for fn in ('places.json', 'cdp.json'):
        for x in json.load(open(D + fn))['features']:
            q = x['attributes']; lo, la = float(q['INTPTLON']), float(q['INTPTLAT'])
            if lo > X0: towns.append([re.sub(r' (city and borough|town|city|CDP|borough|municipality)$', '', q['NAME']), round(lo, 4), round(la, 4)])
    T = {t[0].lower(): t for t in towns}
    OFF = [('ADF&G Anchorage', '907-267-2187', '333 Raspberry Rd, Anchorage', 'anchorage'), ('ADF&G Fairbanks', '907-459-7211', '1300 College Rd, Fairbanks', 'fairbanks'),
           ('ADF&G Douglas (Juneau)', '907-465-4265', 'Douglas', 'juneau'), ('ADF&G Palmer', '907-746-6322', '1801 S Margaret Way, Palmer', 'palmer'),
           ('ADF&G Nome', '907-443-2271', 'Nome', 'nome'), ('ADF&G Soldotna', '907-262-9368', 'Soldotna', 'soldotna'), ('ADF&G McGrath', '907-524-3323', 'McGrath', 'mcgrath')]
    off = [[n, ph, ad, T[c][1], T[c][2]] for n, ph, ad, c in OFF if c in T]
    print('missing offices', [c for *_, c in OFF if c not in T])
    ex = loadjson(OUT + 'extra.json', {}); ex.update({'th2': [], 'camp': [], 'towns': towns, 'off': off, 'hos': [], 'mig': '', 'snow': [], 'fires': ''})
    json.dump(ex, open(OUT + 'extra.json', 'w'), separators=(',', ':'))
    for o in (OUT, OUTM): dsave({'pts': ''}, o)
    print('towns', len(towns), 'off', len(off))

# ---------------------------------------------------------------- hunts open to nonresidents, per species (from ak_regs.py)
def codes():
    G = districts(); h = json.load(open(D + 'hunts.json')); YR = list(range(2021, 2027))
    HV = collections.defaultdict(lambda: [0, 0])   # (sp, hunt, year) -> hunted, killed
    UH = collections.defaultdict(lambda: [0, 0])   # (sp, unit, year)
    for sp, y, sub, hn, n, k in h['harv']:
        HV[(sp, hn, y)][0] += n; HV[(sp, hn, y)][1] += k
        if sub[:3] in [g['properties']['code'] for g in G.values()] or True:
            UH[(sp, uid(sub) if re.match(r'^\d\d[A-Z]$', sub) else None, y)][0] += n; UH[(sp, uid(sub) if re.match(r'^\d\d[A-Z]$', sub) else None, y)][1] += k
    KIND = {'HT': 'General season (harvest ticket)', 'RM': 'Registration permit', 'RC': 'Registration permit', 'DM': 'Drawing permit', 'DC': 'Drawing permit',
            'YM': 'Drawing permit', 'YC': 'Drawing permit', 'AM': 'Drawing permit (any-bull)', 'AC': 'Drawing permit'}
    for sp, out in (('C', OUT), ('M', OUTM)):
        byh = collections.OrderedDict(); closed = collections.defaultdict(set)
        for r in h['regs']:
            if r['sp'] != sp: continue
            if r.get('closed') and r['who'] in ('N', 'B'):
                for s in r['subs']: closed[uid(s)].add('closed to nonresidents' if r['who'] == 'N' else 'closed')
            if r['who'] not in ('N', 'B') or not r['hunt']: continue
            k = r['hunt'] + ('' if r['hunt'] != 'HT' else '-' + '-'.join(r['subs']))
            e = byh.setdefault(k, {'hunt': r['hunt'], 'subs': set(), 'seas': [], 'sure': True})
            e['subs'] |= set(r['subs']); e['seas'].append(r.get('season') or ''); e['sure'] &= bool(r.get('sure')); e.setdefault('who', set()).add(r['who'])
        for d in h['draws'].values():
            if d['sp'] != sp or d['who'] not in ('N', 'B'): continue
            e = byh.setdefault(d['hunt'], {'hunt': d['hunt'], 'subs': set(), 'seas': [], 'sure': True})
            e['subs'] |= set(d['units']); e['seas'].append(d['season']); e['draw'] = d; e.setdefault('who', set()).add(d['who'])
        codes = []; hp = {}; desc = {}
        for k, e in byh.items():
            us = sorted({uid(s) for s in e['subs'] if uid(s) in G})
            if not us: continue
            hn = e['hunt']; d = e.get('draw'); pre = hn[:2]
            kind = 'P' if d or pre[0] in 'DYA' else 'G'
            last = next(((y, HV[(sp, hn, y)]) for y in range(2025, 2020, -1) if HV.get((sp, hn, y)) and HV[(sp, hn, y)][0] > 0), None) if hn != 'HT' else None
            sc, hnum = (round(100 * last[1][1] / last[1][0], 1), last[1][0]) if last else (None, None)
            q = None
            if d:
                m = re.search(r'\d+', d.get('permits') or ''); q = int(m.group()) if m else None
            hc = k if hn != 'HT' else 'HT-' + '-'.join(ulabel(s) for s in sorted(e['subs']))
            c = [hc, 'M', 'O', 1, 'R', kind, us, None, None, None, 0, sc, hnum, q]
            if d and d.get('odds2026'):
                a, p, _ = d['odds2026']
                if a: c[7] = a; c[8] = p; hp[hc] = [None] * 5 + [f"0:{round(100 * min(p, a) / a, 1)}"]
            codes.append(c)
            seas = '; '.join(sorted({x for x in e['seas'] if x}))
            txt = KIND.get(pre, 'Permit hunt') if hn != 'HT' else KIND['HT']
            who = ' (nonresidents only)' if e.get('who') == {'N'} else ' (residents and nonresidents)'
            desc[hc] = (f"{txt} {hn if hn != 'HT' else ''}".strip() + who + (f" · {seas}" if seas else '') +
                        (f" · up to {q} permits" if q else '') + (f" · 2026 draw: {c[7]:,} applicants, {c[8]} permits" if c[7] else '') +
                        (f" · {last[0]} reports: {hnum} hunted, {sc}% took one" if last else '') +
                        ' · bag limit, antler rules and permit conditions: see the ADF&G booklet' + ('' if e['sure'] else ' · read from the booklet table; confirm who it is open to'))
        uh = {'1': {}}
        for u in G:
            t = {}
            for y in range(2021, 2026):
                n, kk = UH.get((sp, u, y), [0, 0])
                if n > 0: t[str(y)] = [round(100 * kk / n), n, round(100 * kk / n), n]
            uh['1'][str(u)] = t
        names = {str(u): G[u]['properties']['label'] for u in G}
        dsave({'codes': codes, 'hp': hp, 'hpS': {}, 'hpG': None, 'hp0': 2021, 'drawYr': 2026, 'hist': {}, 'uharv': uh, 'uyrs': [str(y) for y in range(2021, 2026)],
               'succYr': 2025, 'nrh': {}, 'cdesc': desc, 'hdn': names, 'ulab': names, 'akclosed': {str(u): sorted(v) for u, v in closed.items()},
               'dau': {}, 'pops': {}, 'otc': {}, 'maps': [], 'cabins': []}, out)
        print(sp, 'codes', len(codes), collections.Counter(c[5] for c in codes), 'with odds', len(hp), 'with succ', sum(1 for c in codes if c[11] is not None))

# ---------------------------------------------------------------- per-unit metrics (ux): range share, remoteness from roads, slope; no snow, wolves or fires layers
def ux():
    from scipy import ndimage
    own = np.load(D + 'own.npy'); lab = np.load(D + 'lab.npy'); NY, NX = own.shape; CS = OCS
    c = own & 7; pub = ((c >= 1) & (c <= 5)) | ((own >> 3) & 1 == 1)
    r = json.load(open(D + 'roads.json')); Q = r['q']; lines = []; segs = []
    for l in r['ln'].split('\n'):
        t = l.split(' '); cl, i, x, y = map(int, t[0].split(',')); p = [(X0 + x / Q, Y0 - y / Q)]
        for q in t[1:]:
            dx, dy = map(int, q.split(',')); x += dx; y += dy; p.append((X0 + x / Q, Y0 - y / Q))
        if len(p) > 1: lines.append(({'type': 'LineString', 'coordinates': p}, 1)); segs.append(p)
    acc = raster(lines, CS, all_touched=True)
    for t in json.load(open(OUT + 'extra.json'))['towns']:
        x = int((t[1] - X0) / CS); y = int((Y0 - t[2]) / CS)
        if 0 <= x < NX and 0 <= y < NY: acc[y, x] = 1
    dist = ndimage.distance_transform_edt(acc == 0, sampling=(CS * 111200, CS * 111200 * math.cos(math.radians(LAT))))
    rem = pub & (dist > 1609)
    up = lambda img, f: np.array(img)[np.minimum((np.arange(NY)[:, None] * CS / f).astype(int), np.array(img).shape[0] - 1), np.minimum((np.arange(NX)[None, :] * CS / f).astype(int), np.array(img).shape[1] - 1)]
    for o in (OUT, OUTM):
        E = up(Image.open(o + 'elkrange.png'), WCS); out = {}
        for u in np.unique(lab):
            if u == 0: continue
            m = lab == u; pu = (pub & m).sum()
            ys, xs = np.nonzero(m); cyl = Y0 - ys.mean() * CS; ca = (CS * 111320) * (CS * 111320 * np.cos(np.radians(cyl))) / 4046.86
            out[str(int(u))] = dict(sr=round(float((E[m] & 1).mean()), 3), sc=0, wr=0, sxs=0, rem=round(float((rem & m).sum() / max(pu, 1)), 3), remA=int((rem & m).sum() * ca),
                                    burn=0, snow=None, wolf=0, ll=0)
        dsave({'ux': out}, o); print('ux', o, len(out))

def share():
    """moose (am) reads the shared map layers from its own data.json: copy the base keys over"""
    a = loadjson(OUT + 'data.json', {}); dsave({k: a[k] for k in ('stats', 'ras', 'cpwMask', 'cpwLab', 'gmu', 'terr', 'terrStats', 'hw', 'pts') if k in a}, OUTM); print('shared')

if __name__ == '__main__':
    for st in sys.argv[1:]: globals()['range_' if st == 'range' else st]()
