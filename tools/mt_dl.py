"""Download ArcGIS layers (geojson, paged) for Montana. Usage: python3 mt_dl.py name"""
import json,urllib.parse,subprocess,sys,time,os
BB='-116.1,44.25,-104.0,49.05'
def dl(url,out,where="1=1",fields="*",off=None,page=500,bbox=True,oid=None,geom=True):
    base={"where":where,"outFields":fields,"returnGeometry":"true" if geom else "false","outSR":"4326","f":"geojson"}
    if off:base["maxAllowableOffset"]=off
    if bbox:base.update({"geometry":BB,"geometryType":"esriGeometryEnvelope","inSR":"4326","spatialRel":"esriSpatialRelIntersects"})
    q=dict(base);q.update({"returnIdsOnly":"true","f":"json"});q.pop("outFields")
    ids=None
    for t in range(6):
        try:ids=json.loads(subprocess.run(["curl","-s","-m","180",url+"/query?"+urllib.parse.urlencode(q)],capture_output=True).stdout)["objectIds"];break
        except Exception as e:time.sleep(3*(t+1))
    ids=sorted(ids or []);feats=[]
    for i in range(0,len(ids),page):
        p=dict(base);p.pop("where");p.pop("geometry",None);p.pop("geometryType",None);p.pop("spatialRel",None);p["objectIds"]=",".join(map(str,ids[i:i+page]))
        for t in range(6):
            r=subprocess.run(["curl","-s","-m","300","-X","POST","--data",urllib.parse.urlencode(p),url+"/query"],capture_output=True)
            try:feats+=json.loads(r.stdout)["features"];break
            except Exception:time.sleep(3*(t+1))
        else:print('FAIL page',i,flush=True)
    json.dump({"type":"FeatureCollection","features":feats},open(out,'w'));print(out,len(ids),len(feats),flush=True)
F="https://fwp-gis.mt.gov/arcgis/rest/services"
E="https://apps.fs.usda.gov/arcx/rest/services/EDW"
O='/home/claude/data/mt/'
J={
 'hd':lambda:dl(F+"/admbnd/huntingDistricts/MapServer/11",O+"hd.geojson",bbox=False,page=20),
 'hdp':lambda:dl(F+"/admbnd/huntingDistricts/MapServer/14",O+"hd_portions.geojson",bbox=False,page=20),
 'hdr':lambda:dl(F+"/admbnd/huntingDistricts/MapServer/15",O+"hd_restricted.geojson",bbox=False,page=20),
 'bma':lambda:dl(F+"/wild/hpNewBMA_MIL/MapServer/5",O+"bma.geojson",off="0.00005",page=100),
 'bmac':lambda:dl(F+"/wild/hpNewBMA_MIL/MapServer/4",O+"bma_closed.geojson",off="0.00005",page=100),
 'acc':lambda:dl(F+"/wild/hpNewAccessPrograms_MIL/MapServer/3",O+"access.geojson",off="0.00005",page=100),
 'elk':lambda:dl(F+"/wild/bigGameDistribution/MapServer/10",O+"elkdist.geojson",off="0.0005",page=50),
 'elkw':lambda:dl(F+"/wild/bigGameDistribution/MapServer/11",O+"elkwinter.geojson",off="0.0005",page=50),
 'elkg':lambda:dl(F+"/wild/bigGameDistribution/MapServer/12",O+"elkgen.geojson",off="0.0005",page=50),
 'wolf':lambda:dl(F+"/wild/bigGameDistribution/MapServer/26",O+"wolf.geojson",off="0.0005",page=50),
 'wma':lambda:dl(F+"/fwplnd/fwpLands/MapServer/8",O+"wma.geojson",off="0.00005",page=100),
 'tprim':lambda:dl("https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Transportation/MapServer/2",O+"tprim.geojson",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'tsec':lambda:dl("https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Transportation/MapServer/6",O+"tsec.geojson",where="MTFCC='S1200'",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'tcty':lambda:dl("https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Transportation/MapServer/8",O+"tcty.geojson",where="RTTYP='C'",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'mvum1':lambda:dl(E+"/EDW_MVUM_02/MapServer/1",O+"mvum1.geojson",off="0.00002",page=500),
 'mvum2':lambda:dl(E+"/EDW_MVUM_02/MapServer/2",O+"mvum2.geojson",off="0.00002",page=500),
 'fstr':lambda:dl(E+"/EDW_TrailNFSPublish_01/MapServer/0",O+"fstrails.geojson",fields="trail_name,trail_no,terra_motorized,allowed_terra_use",off="0.00002",page=500),
 'gtlf':lambda:[dl("https://gis.blm.gov/arcgis/rest/services/transportation/BLM_Natl_GTLF_Public_Display/MapServer/"+str(i),O+f"gtlf{i}.geojson",where="ADMIN_ST='MT'",off="0.00002",page=500) for i in range(6)],
 'rec':lambda:dl(E+"/EDW_RecreationOpportunities_01/MapServer/0",O+"rec.geojson",fields="recareaname,markeractivity,markeractivitygroup,recareaurl,forestname",page=1000),
 'wild':lambda:dl(E+"/EDW_Wilderness_02/MapServer/0",O+"wild.geojson",off="0.0001",page=50),
}
for k in sys.argv[1:]:J[k]()
