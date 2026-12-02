#!/usr/bin/env python3
"""Fast high-res LiDAR: pre-build shaded-relief tiles for chosen hunt units into the R2 bucket.

Requests come from the app: an entitled account (for now: admins) writes users/{uid}.fastLidar.{ST-unit} =
{st, unit, bb:[lon0,lat0,lon1,lat1], at}. This job (.github/workflows/lidar-build.yml) reads the pending ones with
the Firebase service account, renders the tiles from the USGS 3DEP ImageServer in large blocks (one 14x14-tile
request instead of 196 slow single-tile requests), cuts them into the app's 528-px padded tiles and uploads
lidar/{st}/{unit}/{style}/{z}/{x}/{y}.webp plus lidar/{st}/{unit}/meta.json. Only tiles over the unit are kept (from z12),
the main shaded relief is built first and the strong-shadow style only when someone uses it. Prints totals only.

  FIREBASE_SA, R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY   (secrets)
  UNITS="CO-12:lon0,lat0,lon1,lat1;..."                                (optional manual list, skips Firestore)
"""
import io, json, math, os, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor

import boto3, requests
from botocore.config import Config
from PIL import Image

E3U = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage'
STYLES = {'lhs': 'Hillshade Multidirectional', 'lgs': 'Hillshade Gray-Stretch'}
Z0, Z1 = 9, 16          # 512-px tiles: z16 is about 1.2 m a pixel, the native LiDAR resolution
TS, PAD = 512, 8        # the app draws tiles with an 8-px border (naturalWidth/66) so hillshade seams never show
BLK = 14                # tiles per block side: 14*512+16 = 7184 px, under the server's 8000-px limit
R = 20037508.342789244
BUCKET = os.environ.get('R2_BUCKET', 'elk-atlas')

os.environ.setdefault('AWS_REQUEST_CHECKSUM_CALCULATION', 'when_required')
os.environ.setdefault('AWS_RESPONSE_CHECKSUM_VALIDATION', 'when_required')
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'], aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],
                  region_name='auto', config=Config(retries={'max_attempts': 8, 'mode': 'adaptive'}, max_pool_connections=32))
tX = lambda lo, z: int((lo + 180) / 360 * 2 ** z)
tY = lambda la, z: int((1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2 * 2 ** z)


def pending():
    if os.environ.get('UNITS'):
        out = []
        for part in os.environ['UNITS'].split(';'):
            key, bb = part.split(':')
            st, unit = key.split('-', 1)
            out.append((None, key, {'st': st, 'unit': unit, 'bb': [float(v) for v in bb.split(',')]}))
        return None, out
    import firebase_admin
    from firebase_admin import credentials, firestore
    sa = json.loads(os.environ.get('FIREBASE_SA') or '{}')
    if not sa.get('project_id'):
        sys.exit('FIREBASE_SA secret is missing')
    firebase_admin.initialize_app(credentials.Certificate(sa))
    db = firestore.client()
    out = []
    who = {a.id for a in db.collection('admins').stream()}       # admins, plus the accounts an admin approved on the admin page
    who |= {g.id for g in db.collection('fastLidar').stream()}   # (later: paid ones too)
    for uid in sorted(who):
        d = db.collection('users').document(uid).get()
        for key, r in ((d.to_dict() or {}).get('fastLidar') or {}).items():
            if isinstance(r, dict) and (not r.get('done') or (r.get('at') or 0) > r['done']) and r.get('bb') and len(r['bb']) == 4:
                out.append((uid, key, r))
    return db, out


def ring_parse(txt):
    out = []
    for r in (txt or '').split('|'):
        pts = [tuple(float(v) for v in p.split(',')) for p in r.split() if ',' in p]
        if len(pts) >= 3:
            out.append(pts)
    return out


def in_poly(x, y, rings):
    ins = False
    for r in rings:
        j = len(r) - 1
        for i in range(len(r)):
            xi, yi = r[i]; xj, yj = r[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                ins = not ins
            j = i
    return ins


tLon = lambda x, z: x / 2 ** z * 360 - 180
tLat = lambda y, z: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / 2 ** z))))


def keep(rings, z, x, y):
    # same rule as the app (flIn): from z12, the tile's centre or a tile-width around it inside the unit outline
    if not rings or z < 12:
        return True
    lo, la, pad = tLon(x + .5, z), tLat(y + .5, z), 360 / 2 ** z
    return any(in_poly(a, b, rings) for a, b in ((lo, la), (lo - pad, la), (lo + pad, la), (lo, la - pad * .77), (lo, la + pad * .77)))


def block(style, z, bx, by, nx, ny, rings=None):
    """one server image covering nx*ny tiles (plus the border), cut into padded tiles"""
    sz = 2 * R / 2 ** z
    p = sz * PAD / TS
    x0, y1 = -R + bx * sz - p, R - by * sz + p
    x1, y0 = -R + (bx + nx) * sz + p, R - (by + ny) * sz - p
    W, H = nx * TS + 2 * PAD, ny * TS + 2 * PAD
    q = {'bbox': f'{x0:.3f},{y0:.3f},{x1:.3f},{y1:.3f}', 'bboxSR': 3857, 'imageSR': 3857, 'size': f'{W},{H}', 'format': 'jpg',
         'compressionQuality': 90, 'renderingRule': json.dumps({'rasterFunction': STYLES[style]}), 'f': 'image'}
    for k in range(6):
        try:
            r = requests.get(E3U + '?' + urllib.parse.urlencode(q), timeout=240)
            if r.ok and r.headers.get('content-type', '').startswith('image/'):
                im = Image.open(io.BytesIO(r.content)).convert('RGB')
                if im.size == (W, H):
                    break
        except Exception:
            pass
        time.sleep(10 * (k + 1))
    else:
        return None
    im = im.convert('L')                       # shaded relief is grey: no colour to store
    tiles = []
    for j in range(ny):
        for i in range(nx):
            if not keep(rings, z, bx + i, by + j):
                continue
            t = im.crop((i * TS, j * TS, i * TS + TS + 2 * PAD, j * TS + TS + 2 * PAD))
            b = io.BytesIO(); t.save(b, 'WEBP', quality=72, method=5)
            tiles.append((bx + i, by + j, b.getvalue()))
    return tiles


def purge(prefix):
    tok = None
    while True:
        kw = {'Bucket': BUCKET, 'Prefix': prefix + '/'}
        if tok:
            kw['ContinuationToken'] = tok
        r = s3.list_objects_v2(**kw)
        ks = [{'Key': o['Key']} for o in r.get('Contents', [])]
        for i in range(0, len(ks), 1000):
            s3.delete_objects(Bucket=BUCKET, Delete={'Objects': ks[i:i + 1000], 'Quiet': True})
        if not r.get('IsTruncated'):
            return
        tok = r['NextContinuationToken']


def build(st, unit, bb, styles, rings):
    base = f'lidar/{st.lower()}/{unit}'
    n = nbytes = bad = 0
    with ThreadPoolExecutor(4) as srv, ThreadPoolExecutor(16) as up:
        for style in styles:
            for z in range(Z0, Z1 + 1):
                xa, xb, ya, yb = tX(bb[0], z), tX(bb[2], z), tY(bb[3], z), tY(bb[1], z)
                jobs = [srv.submit(block, style, z, bx, by, min(BLK, xb - bx + 1), min(BLK, yb - by + 1), rings)
                        for by in range(ya, yb + 1, BLK) for bx in range(xa, xb + 1, BLK)
                        if any(keep(rings, z, x, y) for y in range(by, min(by + BLK, yb + 1)) for x in range(bx, min(bx + BLK, xb + 1)))]
                ups = []
                for f in jobs:
                    tiles = f.result()
                    if tiles is None:
                        bad += 1; continue
                    for x, y, data in tiles:
                        n += 1; nbytes += len(data)
                        ups.append(up.submit(s3.put_object, Bucket=BUCKET, Key=f'{base}/{style}/{z}/{x}/{y}.webp', Body=data,
                                             ContentType='image/webp', CacheControl='public, max-age=31536000'))
                for u in ups:
                    u.result()
    return n, nbytes, bad


def write_meta(st, unit, bb, styles, poly, n, bad, old=None):
    base = f'lidar/{st.lower()}/{unit}'
    meta = {'st': st, 'unit': unit, 'bb': bb, 'z0': Z0, 'z1': Z1, 'fmt': 'webp', 'poly': poly, 'styles': styles, 'v': int(time.time()),
            'tiles': n + ((old or {}).get('tiles') or 0), 'failedBlocks': bad}
    s3.put_object(Bucket=BUCKET, Key=f'{base}/meta.json', Body=json.dumps(meta).encode(), ContentType='application/json', CacheControl='no-cache')
    return meta


db, todo = pending()
print(f'{len(todo)} unit(s) waiting')
def built(st, unit):
    try:
        return json.loads(s3.get_object(Bucket=BUCKET, Key=f'lidar/{st.lower()}/{unit}/meta.json')['Body'].read())
    except Exception:
        return None


done = 0
for i, (uid, key, r) in enumerate(todo, 1):
    st, unit = str(r['st']).upper(), str(r['unit'])
    bb = [float(v) for v in r['bb']]
    rings = ring_parse(r.get('rings'))
    if uid and not rings:
        print(f'unit {i}: waiting for the app to send the unit outline (open its LiDAR map once more)')
        continue
    want = [x for x in (r.get('styles') or ['lhs']) if x in STYLES] or ['lhs']
    meta = built(st, unit)
    if meta and meta.get('fmt') != 'webp':
        meta = None                                                # an older, larger build: replace it
    need = [x for x in want if not meta or x not in meta['styles']]
    if need:
        if done >= 3:                                              # a few builds per run keeps each run well under the time limit
            continue
        t0 = time.time()
        if not meta:
            purge(f'lidar/{st.lower()}/{unit}')                   # leftovers of an older or interrupted build
        n, nb, bad = build(st, unit, bb, need, rings)
        done += 1
        styles = sorted(set((meta or {}).get('styles', [])) | set(need))
        meta = write_meta(st, unit, bb, styles, bool(rings), n, bad, meta)
        print(f'unit {i}: {n} tiles, {nb / 1e6:.0f} MB, {bad} failed blocks, {(time.time() - t0) / 60:.1f} min')
    else:
        print(f'unit {i}: already built')
    if db is None or not uid:
        continue
    # share with everyone in the hunt or camp, but only one this account owns
    g = r.get('grp')
    if g and isinstance(g, str) and '/' not in g:
        h = db.document(f'groups/{g}/meta/hunt').get()
        if h.exists and (h.to_dict() or {}).get('owner') == uid:
            db.document(f'groups/{g}/meta/hunt').set({'fastLidar': {key: meta['v']}}, merge=True)
        else:
            print(f'unit {i}: not shared (the hunt or camp has another owner)')
    db.collection('users').document(uid).set({'fastLidar': {key: {'done': int(time.time() * 1000)}}}, merge=True)

if os.environ.get('PURGE'):
    for p in os.environ['PURGE'].split(';'):
        if p.startswith('lidar/') and p.count('/') >= 2:
            purge(p.rstrip('/'))
            print('removed one old folder')
