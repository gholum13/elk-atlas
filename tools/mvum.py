import json, urllib.parse, subprocess, sys, re
B="https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_MVUM_02/MapServer"
G='{"xmin":-109.1,"ymin":36.95,"xmax":-104.6,"ymax":41.05,"spatialReference":{"wkid":4326}}'
def q(L,off):
    p={"where":"1=1","geometry":G,"geometryType":"esriGeometryEnvelope","spatialRel":"esriSpatialRelIntersects","outFields":"*","returnGeometry":"true","outSR":"4326","maxAllowableOffset":"0.0002","geometryPrecision":"5","resultOffset":str(off),"resultRecordCount":"1000","orderByFields":"objectid","f":"json"}
    u=B+f"/{L}/query?"+urllib.parse.urlencode(p)
    for t in range(4):
        r=subprocess.run(["curl","-s","-m","180",u],capture_output=True)
        try: return json.loads(r.stdout)
        except Exception: pass
    raise SystemExit("fail")
out={}
for L in (1,2):
    feats=[];off=0
    while True:
        d=q(L,off);fs=d.get('features',[]);feats+=fs;print(L,off,len(fs),flush=True)
        if len(fs)<1000 and not d.get('exceededTransferLimit'): break
        off+=len(fs)
        if not fs: break
    out[L]=feats
json.dump(out,open('/home/claude/data/mvum_raw.json','w'))
