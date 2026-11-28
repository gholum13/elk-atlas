import json,urllib.parse,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
def dl(url,out,where="1=1",fields="*",off_geom="0.0002",page=1000,bbox=True,extra=None,oid="OBJECTID"):
    G='{"xmin":-109.1,"ymin":36.95,"xmax":-104.6,"ymax":41.05,"spatialReference":{"wkid":4326}}'
    base={"where":where,"outFields":fields,"returnGeometry":"true","outSR":"4326","geometryPrecision":"5","f":"json","orderByFields":oid}
    if off_geom: base["maxAllowableOffset"]=off_geom
    if bbox: base.update({"geometry":G,"geometryType":"esriGeometryEnvelope","inSR":"4326","spatialRel":"esriSpatialRelIntersects"})
    if extra: base.update(extra)
    q=dict(base);q.pop("orderByFields");q["returnCountOnly"]="true";q.pop("outFields");q.pop("returnGeometry")
    n=None
    for t in range(8):
        try: n=json.loads(subprocess.run(["curl","-s","-m","120",url+"/query?"+urllib.parse.urlencode(q)],capture_output=True).stdout)["count"];break
        except Exception: time.sleep(4*(t+1))
    if n is None: print('COUNT FAIL',out);return
    def page_(off):
        p=dict(base);p["resultOffset"]=off;p["resultRecordCount"]=page
        for t in range(6):
            r=subprocess.run(["curl","-s","-m","300",url+"/query?"+urllib.parse.urlencode(p)],capture_output=True)
            try:
                d=json.loads(r.stdout)
                if 'features' in d: return d['features']
            except Exception: pass
            time.sleep(3*(t+1))
        print('FAILED page',off,flush=True);return []
    with ThreadPoolExecutor(4) as ex: pages=list(ex.map(page_,range(0,n,page)))
    feats=[f for p in pages for f in p];json.dump(feats,open(out,'w'));print(out,n,len(feats),flush=True)
if __name__=='__main__':
    B="https://gis.blm.gov/coarcgis/rest/services"
    which=sys.argv[1]
    if which=='sma': dl(B+"/lands/BLM_Colorado_Surface_Management_Agency/FeatureServer/1","data/blm/sma.json",fields="adm_manage,adm_name,PUB_ACC",off_geom="0.00015")
    E="https://apps.fs.usda.gov/arcx/rest/services/EDW"
    if which=='fstr': dl(E+"/EDW_TrailNFSPublish_01/MapServer/0","data/blm/fstrails.json",fields="trail_name,trail_no,terra_motorized,allowed_terra_use",off_geom="0.0001",page=1000)
    if which=='wild': dl(E+"/EDW_Wilderness_02/MapServer/0","data/blm/wild.json",fields="*",off_geom="0.0002",page=200)
    if which=='disp': dl(E+"/EDW_RecreationOpportunities_01/MapServer/0","data/blm/disp.json",where="markeractivity like '%Dispersed%' or markeractivity like '%Camping%'",fields="recareaname,markeractivity,recareaurl,forestname",off_geom=None,page=1000)
    if which=='cpwp': dl("https://services5.arcgis.com/ttNGmDvKQA7oeDQ3/arcgis/rest/services/CPWAdminData/FeatureServer/5","data/blm/cpwprop.json",fields="PropName,PropType,Acres",off_geom="0.0002",page=100,oid="FID")
    if which=='blmw': dl(B+"/special_designations/BLM_CO_Wilderness/FeatureServer/0","data/blm/blmwild.json",fields="*",off_geom="0.0002",page=500)
    if which=='gtlf': dl(B+"/transportation/BLM_CO_GTLF/FeatureServer/0","data/blm/gtlf.json",off_geom="0.0001")
