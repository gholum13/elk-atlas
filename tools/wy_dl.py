"""Download ArcGIS layers (geojson, paged) for Wyoming. Usage: python3 wy_dl.py name"""
import json,urllib.parse,subprocess,sys,time,os
ST=os.environ.get('ST','WY')
BB='-117.3,41.95,-111.0,49.05' if ST=='ID' else '-111.1,40.95,-104.0,45.05'
SA,FIPS=('ID','16') if ST=='ID' else ('WY','56')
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
W="https://services6.arcgis.com/cWzdqIyxbijuhPLw/ArcGIS/rest/services"
E="https://apps.fs.usda.gov/arcx/rest/services/EDW"
TW="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb"
O='/home/claude/data/id/' if ST=='ID' else '/home/claude/data/wy/';os.makedirs(O,exist_ok=True)
def esri(url,out,where):
    import urllib.parse
    q={"where":where,"outFields":"NAME,INTPTLON,INTPTLAT","returnGeometry":"false","f":"json"}
    r=subprocess.run(["curl","-s","-m","180",url+"/query?"+urllib.parse.urlencode(q)],capture_output=True);open(out,'wb').write(r.stdout);print(out,len(json.loads(r.stdout).get('features',[])))
J={
 'dha':lambda:dl(W+"/2026_Deer_Hunt_Areas/FeatureServer/0",O+"dha.geojson",bbox=False,page=50),
 'dreg':lambda:dl(W+"/DeerNonresidentRegions/FeatureServer/0",O+"dreg.geojson",bbox=False,off="0.0005",page=50),
 'mdr':lambda:dl(W+"/MuleDeerSeasonalRange/FeatureServer/0",O+"mdrange.geojson",bbox=False,off="0.0005",page=50),
 'ha':lambda:dl(W+"/ElkHuntAreas/FeatureServer/0",O+"ha.geojson",bbox=False,page=50),
 'elkr':lambda:dl(W+"/Elk_Seasonal_Range/FeatureServer/0",O+"elkrange.geojson",bbox=False,off="0.0005",page=50),
 'wolf':lambda:dl(W+"/Wolf_Hunt_Areas/FeatureServer/0",O+"wolf.geojson",bbox=False,off="0.0005",page=50),
 'wih':lambda:dl(W+"/WalkInHuntingBoundaries/FeatureServer/0",O+"wih.geojson",bbox=False,off="0.00005",page=100),
 'hma':lambda:dl(W+"/HunterManagementAreaBoundaries/FeatureServer/0",O+"hma.geojson",bbox=False,off="0.00005",page=100),
 'whma':lambda:dl(W+"/WildlifeHabitatManagementAreaBoundaries/FeatureServer/0",O+"whma.geojson",bbox=False,off="0.00005",page=100),
 'paa':lambda:dl(W+"/PublicAccessAreaBoundaries/FeatureServer/0",O+"paa.geojson",bbox=False,off="0.00005",page=100),
 'state':lambda:dl(TW+"/State_County/MapServer/0",O+"state.geojson",where=f"STUSAB='{SA}'",bbox=False,off="0.0002",page=5),
 'places':lambda:[esri(TW+"/Places_CouSub_ConCity_SubMCD/MapServer/4",O+"places.json",f"STATE='{FIPS}'"),esri(TW+"/Places_CouSub_ConCity_SubMCD/MapServer/5",O+"cdp.json",f"STATE='{FIPS}'")],
 'tprim':lambda:dl(TW+"/Transportation/MapServer/2",O+"tprim.geojson",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'tsec':lambda:dl(TW+"/Transportation/MapServer/6",O+"tsec.geojson",where="MTFCC='S1200'",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'tcty':lambda:dl(TW+"/Transportation/MapServer/8",O+"tcty.geojson",where="RTTYP='C'",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'mvum1':lambda:dl(E+"/EDW_MVUM_02/MapServer/1",O+"mvum1.geojson",off="0.00002",page=500),
 'mvum2':lambda:dl(E+"/EDW_MVUM_02/MapServer/2",O+"mvum2.geojson",off="0.00002",page=500),
 'gtlf':lambda:[dl("https://gis.blm.gov/arcgis/rest/services/transportation/BLM_Natl_GTLF_Public_Display/MapServer/"+str(i),O+f"gtlf{i}.geojson",where=f"ADMIN_ST='{SA}'",off="0.00002",page=500) for i in range(6)],
 'rec':lambda:dl(E+"/EDW_RecreationOpportunities_01/MapServer/0",O+"rec.geojson",fields="recareaname,markeractivity,markeractivitygroup,recareaurl,forestname",page=1000),
 'wild':lambda:dl(E+"/EDW_Wilderness_02/MapServer/0",O+"wild.geojson",off="0.0001",page=50),
}
IF="https://services.arcgis.com/FjJI5xHF2dUPVrgK/ArcGIS/rest/services";IG="https://gisportal-idfg.idaho.gov/hosting/rest/services"
J.update({
 'idgmu':lambda:dl(IF+"/GameManagementUnits/FeatureServer/0",O+"gmu.geojson",bbox=False,page=20),
 'idzone':lambda:dl(IG+"/Hunting/MapServer/1",O+"zones.geojson",bbox=False,off="0.0005",page=20),
 'idch':lambda:dl(IG+"/Hunting/MapServer/4",O+"chunts.geojson",where="BigGame='Elk'",bbox=False,off="0.0005",page=20),
 'idclosed':lambda:dl(IG+"/Hunting/MapServer/5",O+"closed.geojson",bbox=False,off="0.0002",page=50),
 'idmvr':lambda:dl(IG+"/Hunting/MapServer/11",O+"mvr.geojson",bbox=False,off="0.0005",page=20),
 'ay':lambda:dl(IG+"/Access/Access/MapServer/1",O+"ay.geojson",bbox=False,off="0.00005",page=100),
 'tracts':lambda:dl(IG+"/Access/Large_Tracts_Access_Agreements/MapServer/1",O+"tracts.geojson",bbox=False,off="0.00005",page=50),
 'wha':lambda:dl(IG+"/Access/Wildlife_Habitat_Areas/MapServer/0",O+"wha.geojson",bbox=False,off="0.00005",page=50),
 'tribal':lambda:dl(IG+"/Reference/MapServer/6",O+"tribal.geojson",bbox=False,off="0.0002",page=20),
})
for k in sys.argv[1:]:J[k]()
