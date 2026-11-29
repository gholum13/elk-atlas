"""Tiled ArcGIS download (geojson) over the Minnesota beta region for big line layers. Usage: python3 mt_tiles_dl.py name"""
import json,subprocess,urllib.parse,sys,time,os
from concurrent.futures import ThreadPoolExecutor
O='/home/claude/data/mn/tiles/';os.makedirs(O,exist_ok=True)
T="https://carto.nationalmap.gov/arcgis/rest/services/transportation/MapServer"
E="https://apps.fs.usda.gov/arcx/rest/services/EDW"
L={'tnmlocal':(T+"/32","mtfcc_code,tnmfrc,source_originator",None),'tnm4wd':(T+"/35","mtfcc_code,source_originator",None),
   'tnmtrail2':(T+"/37","name,trailnumber,trailtype,sourceoriginator,routetype,hikerpedestrian,packsaddle,motorcycle,ohvisorunder50inches,ohvover50inches,seasonopen",None),
   'dnrc':("https://gis.dnrc.mt.gov/arcgis/rest/services/DNRALL/Statewide_Roads/FeatureServer/2","RoadName,RoadType,System,Status,SymbolName,Source,Jurisdict,Surface",None),
   'fsroad':(E+"/EDW_RoadBasic_01/MapServer/0","id,name,oper_maint_level,openforuseto,jurisdiction,route_status",None),
   'fsroadc':(E+"/EDW_RoadBasic_01/MapServer/1","id,name,oper_maint_level,openforuseto,route_status",None)}
def J(u,data=None):
    for t in range(6):
        a=["curl","-s","-m","240",u] if data is None else ["curl","-s","-m","240","-X","POST","--data",data,u]
        r=subprocess.run(a,capture_output=True)
        try:return json.loads(r.stdout)
        except Exception:time.sleep(3*(t+1))
    return None
def tile(args):
    name,x,y=args;fn=f'{O}{name}_{x}_{y}.geojson'
    if os.path.exists(fn):return
    url,fields,_=L[name];g=f"{x},{y},{x+1},{y+0.5}"
    d=J(url+"/query?"+urllib.parse.urlencode({"where":"1=1","geometry":g,"geometryType":"esriGeometryEnvelope","inSR":"4326","spatialRel":"esriSpatialRelIntersects","returnIdsOnly":"true","f":"json"}))
    ids=sorted((d or {}).get('objectIds') or []);feats=[]
    for i in range(0,len(ids),400):
        p={"objectIds":",".join(map(str,ids[i:i+400])),"outFields":fields,"returnGeometry":"true","outSR":"4326","maxAllowableOffset":"0.00002","f":"geojson"}
        r=J(url+"/query",urllib.parse.urlencode(p))
        if r and 'features' in r:feats+=r['features']
        else:print('FAIL',name,x,y,i,flush=True)
    json.dump({"type":"FeatureCollection","features":feats},open(fn,'w'))
names=sys.argv[1:]
jobs=[(n,x,y/2) for n in names for x in range(-95,-92) for y in range(93,97)]
with ThreadPoolExecutor(6) as ex:list(ex.map(tile,jobs))
for n in names:
    c=sum(len(json.load(open(f'{O}{n}_{x}_{y/2}.geojson'))['features']) for _,x,y in [(0,x,y) for x in range(-95,-92) for y in range(93,97)] if os.path.exists(f'{O}{n}_{x}_{y/2}.geojson'))
    print(n,c,flush=True)
