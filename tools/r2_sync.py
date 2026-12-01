#!/usr/bin/env python3
"""Upload the big map/data folders (docs/states, docs/roads, docs/terrain) to the Cloudflare R2 bucket.

Run by .github/workflows/r2-sync.yml with the R2_* repository secrets. Only files whose content changed are uploaded:
the bucket keeps _manifest.json (path -> sha1). Prints totals only, never keys or file lists.

  R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY   (secrets)
  R2_BUCKET                                                (default elk-atlas)
"""
import gzip, hashlib, io, json, mimetypes, os, pathlib, sys
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

ROOT = pathlib.Path(__file__).resolve().parent.parent / 'docs'
DIRS = ['states', 'roads', 'terrain']
BUCKET = os.environ.get('R2_BUCKET', 'elk-atlas')
MAN = '_manifest.json'
GZ = {'.json', '.txt'}  # stored gzip-compressed (r2.dev does not compress on the fly); browsers decompress them
TYPES = {'.json': 'application/json', '.txt': 'text/plain; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.pbf': 'application/x-protobuf'}

for k in ('R2_ACCOUNT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY'):
    if not os.environ.get(k):
        sys.exit(f'missing {k}')
# R2 rejects the newer default S3 checksum headers on some operations
os.environ.setdefault('AWS_REQUEST_CHECKSUM_CALCULATION', 'when_required')
os.environ.setdefault('AWS_RESPONSE_CHECKSUM_VALIDATION', 'when_required')
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'], aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'],
                  region_name='auto', config=Config(retries={'max_attempts': 8, 'mode': 'adaptive'}, max_pool_connections=32))

try:
    old = json.loads(s3.get_object(Bucket=BUCKET, Key=MAN)['Body'].read())
except ClientError as e:
    if e.response.get('Error', {}).get('Code') not in ('NoSuchKey', '404'):
        raise
    old = {}

files = sorted(p for d in DIRS if (ROOT / d).exists() for p in (ROOT / d).rglob('*') if p.is_file() and not p.name.startswith('.'))
new = {p.relative_to(ROOT).as_posix(): hashlib.sha1(p.read_bytes()).hexdigest() + (':gz' if p.suffix.lower() in GZ else '') for p in files}
todo = [k for k, v in new.items() if old.get(k) != v]
nbytes = sum((ROOT / k).stat().st_size for k in todo)


def put(k):
    ct = TYPES.get(pathlib.Path(k).suffix.lower()) or mimetypes.guess_type(k)[0] or 'application/octet-stream'
    # the app asks for every file as path?v=<content hash>, so a long cache life is safe
    extra = {'ContentType': ct, 'CacheControl': 'public, max-age=31536000'}
    if pathlib.Path(k).suffix.lower() in GZ:
        s3.upload_fileobj(io.BytesIO(gzip.compress((ROOT / k).read_bytes(), 9, mtime=0)), BUCKET, k, ExtraArgs={**extra, 'ContentEncoding': 'gzip'})
    else:
        s3.upload_file(str(ROOT / k), BUCKET, k, ExtraArgs=extra)
    return k


done = {k: old[k] for k in old if k in new}
fails = 0
with ThreadPoolExecutor(16) as ex:
    for f in [ex.submit(put, k) for k in todo]:
        try:
            k = f.result(); done[k] = new[k]
        except Exception:
            fails += 1
s3.put_object(Bucket=BUCKET, Key=MAN, Body=json.dumps(done, separators=(',', ':')).encode(), ContentType='application/json', CacheControl='no-cache')
stale = len(set(old) - set(new))
print(f'{len(new)} files in repo · uploaded {len(todo) - fails} ({nbytes / 1e6:.1f} MB) · unchanged {len(new) - len(todo)} · failed {fails} · no longer in repo {stale}')
if fails:
    sys.exit(1)
