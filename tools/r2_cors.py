"""Set which websites may load map data from the R2 bucket (CORS).

The app is served from more than one address (gholum13.github.io and rutdex.com); the browser only lets a page read
R2 files when the bucket lists that page's origin. Run by .github/workflows/r2-cors.yml; prints origins only.
Env: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET (default elk-atlas)
"""
import os, boto3
ORIGINS = ['https://gholum13.github.io', 'https://rutdex.com', 'https://www.rutdex.com', 'https://rutdex.pages.dev']
BUCKET = os.environ.get('R2_BUCKET', 'elk-atlas')
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'], aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'], region_name='auto')
try:
    old = s3.get_bucket_cors(Bucket=BUCKET)['CORSRules']
except Exception as e:
    print('no current CORS rules readable:', type(e).__name__); old = []
for r in old: print('before:', r.get('AllowedOrigins'), r.get('AllowedMethods'))
base = old[0] if old else {}
rule = {'AllowedOrigins': sorted(set(ORIGINS) | {o for r in old for o in r.get('AllowedOrigins', [])}),
        'AllowedMethods': base.get('AllowedMethods') or ['GET', 'HEAD'],
        'AllowedHeaders': base.get('AllowedHeaders') or ['*'],
        'MaxAgeSeconds': base.get('MaxAgeSeconds') or 86400}
if base.get('ExposeHeaders'): rule['ExposeHeaders'] = base['ExposeHeaders']
s3.put_bucket_cors(Bucket=BUCKET, CORSConfiguration={'CORSRules': [rule]})
print('after:', s3.get_bucket_cors(Bucket=BUCKET)['CORSRules'][0]['AllowedOrigins'])
