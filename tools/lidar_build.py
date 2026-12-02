#!/usr/bin/env python3
"""Fast high-res LiDAR: pre-build shaded-relief tiles for chosen hunt units into the R2 bucket.

Requests come from the app: an entitled account (for now: admins) writes users/{uid}.fastLidar.{ST-unit} =
{st, unit, bb:[lon0,lat0,lon1,lat1], at}. This job (.github/workflows/lidar-build.yml) reads the pending ones with
the Firebase service account, renders the tiles from the USGS 3DEP ImageServer in large blocks (one 14x14-tile
request instead of 196 slow single-tile requests), cuts them into the app's 528-px padded tiles and uploads
lidar/{st}/{unit}/{style}/{z}/{x}/{y}.jpg plus lidar/{st}/{unit}/meta.json. Prints totals only.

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
    for a in db.collection('admins').stream():                 # entitled accounts (later: paid ones too)
        d = db.collection('users').document(a.id).get()
        for key, r in ((d.to_dict() or {}).get('fastLidar') or {}).items():
            if isinstance(r, dict) and (not r.get('done') or (r.get('at') or 0) > r['done']) and r.get('bb') and len(r['bb']) == 4:
                out.append((a.id, key, r))
    return db, out


def block(style, z, bx, by, nx, ny):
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
    tiles = []
    for j in range(ny):
        for i in range(nx):
            t = im.crop((i * TS, j * TS, i * TS + TS + 2 * PAD, j * TS + TS + 2 * PAD))
            b = io.BytesIO(); t.save(b, 'JPEG', quality=78, optimize=True)
            tiles.append((bx + i, by + j, b.getvalue()))
    return tiles


def build(st, unit, bb):
    base = f'lidar/{st.lower()}/{unit}'
    n = nbytes = bad = 0
    with ThreadPoolExecutor(4) as srv, ThreadPoolExecutor(16) as up:
        for style in STYLES:
            for z in range(Z0, Z1 + 1):
                xa, xb, ya, yb = tX(bb[0], z), tX(bb[2], z), tY(bb[3], z), tY(bb[1], z)
                jobs = [srv.submit(block, style, z, bx, by, min(BLK, xb - bx + 1), min(BLK, yb - by + 1))
                        for by in range(ya, yb + 1, BLK) for bx in range(xa, xb + 1, BLK)]
                ups = []
                for f in jobs:
                    tiles = f.result()
                    if tiles is None:
                        bad += 1; continue
                    for x, y, data in tiles:
                        n += 1; nbytes += len(data)
                        ups.append(up.submit(s3.put_object, Bucket=BUCKET, Key=f'{base}/{style}/{z}/{x}/{y}.jpg', Body=data,
                                             ContentType='image/jpeg', CacheControl='public, max-age=31536000'))
                for u in ups:
                    u.result()
    meta = {'st': st, 'unit': unit, 'bb': bb, 'z0': Z0, 'z1': Z1, 'styles': list(STYLES), 'v': int(time.time()), 'tiles': n, 'failedBlocks': bad}
    s3.put_object(Bucket=BUCKET, Key=f'{base}/meta.json', Body=json.dumps(meta).encode(), ContentType='application/json', CacheControl='no-cache')
    return n, nbytes, bad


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
    meta = built(st, unit)
    if not meta:
        if done >= 3:                                              # a few builds per run keeps each run well under the time limit
            continue
        t0 = time.time()
        n, nb, bad = build(st, unit, [float(v) for v in r['bb']])
        done += 1
        print(f'unit {i}: {n} tiles, {nb / 1e6:.0f} MB, {bad} failed blocks, {(time.time() - t0) / 60:.1f} min')
        meta = built(st, unit)
    else:
        print(f'unit {i}: already built')
    if db is None or not uid or not meta:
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
