"""Download ArcGIS layers (geojson, paged) for a deer state. Usage: ST=ND python3 deer_dl.py name ..."""
import json,urllib.parse,subprocess,sys,time,os
ST=os.environ.get('ST','ND')
CFG={'ND':dict(bb='-104.1,45.9,-96.5,49.05',fips='38',ab='ND',nb="'ND','MN','SD','MT'"),
     'SD':dict(bb='-104.1,42.45,-96.4,46.0',fips='46',ab='SD',nb="'SD','ND','MN','IA','NE','WY','MT'"),
     'IA':dict(bb='-96.65,40.35,-90.1,43.55',fips='19',ab='IA',nb="'IA','MN','SD','NE','MO','IL','WI'"),
     'WI':dict(bb='-92.95,42.45,-86.75,47.1',fips='55',ab='WI',nb="'WI','MN','IA','IL','MI'")}[ST]
BB=CFG['bb']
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
O=f'/home/claude/data/{ST.lower()}/';os.makedirs(O,exist_ok=True)
def esri(url,out,where):
    import urllib.parse
    q={"where":where,"outFields":"NAME,INTPTLON,INTPTLAT","returnGeometry":"false","f":"json"}
    r=subprocess.run(["curl","-s","-m","180",url+"/query?"+urllib.parse.urlencode(q)],capture_output=True);open(out,'wb').write(r.stdout);print(out,len(json.loads(r.stdout).get('features',[])))
def ihap():
    u="https://programs.iowadnr.gov/geospatial/rest/services/Recreation/Recreation/MapServer/9"
    dl(u,O+"hunt.geojson",fields="AREA_NAME,MANAGE,OWNER,DEER,Acres,NOTES,County",off="0.00005",page=200,bbox=False)
    d=json.load(open(O+"hunt.geojson"));f=[x for x in d['features'] if (x['properties'].get('AREA_NAME') or '').startswith('IHAP')]
    for x in f:x['properties']['NAME']=x['properties']['AREA_NAME'].title().replace('Ihap','IHAP')
    json.dump({"type":"FeatureCollection","features":f},open(O+"ihap.geojson",'w'));print('ihap',len(f))
J={
 'padus':lambda:dl("https://services.arcgis.com/v01gqwM5QqNysAAi/ArcGIS/rest/services/Manager_Name_PADUS/FeatureServer/0",O+"padus.geojson",fields="Mang_Type,Mang_Name,Unit_Nm,Pub_Access,Des_Tp,FeatClass",off="0.00005",page=50),
 'units_nd':lambda:dl("https://ndgishub.nd.gov/ArcGIS/rest/services/Applications/GNF_GeneralInformation/MapServer/33",O+"units.geojson",off="0.0001",page=20,bbox=False),
 'plots':lambda:dl("https://services1.arcgis.com/GOcSXpzwBHyk2nog/ArcGIS/rest/services/NDGISHUB_PLOTS_Lands/FeatureServer/0",O+"plots.geojson",fields="Unit_Name,Unit_Type,County_Name,Access_Acres,Total_Acres,StartDate,EndDate,Status,Review_Year",off="0.00005",page=500,bbox=False),
 'counties':lambda:dl(TW+"/State_County/MapServer/1",O+"counties.geojson",where=f"STATE='{CFG['fips']}'",fields="BASENAME,COUNTY,NAME",bbox=False,off="0.0002",page=20),
 'units_ia':lambda:dl(TW+"/State_County/MapServer/1",O+"units.geojson",where="STATE='19'",fields="BASENAME,COUNTY,NAME",bbox=False,off="0.0002",page=20),
 'ihap':lambda:ihap(),
 'vpa':lambda:dl("https://dnrmaps.wi.gov/arcgis/rest/services/WM_VPA/WM_VPA_HUNT_LEASE_LAND_WTM/MapServer/0",O+"vpa.geojson",fields="COUNTY_NAME,PROPERTY_ACRE_AMT,PROGRAM,PAL_AREA,PDF_MAP",off="0.00005",page=200,bbox=False),
 'dnrl':lambda:dl("https://dnrmaps.wi.gov/arcgis/rest/services/LF_DML/LF_AGOL_STAGING_WTM_Ext/MapServer/0",O+"dnrl.geojson",where="TRANS_TYPE IN (1,2) AND PROGRAM IN ('WM','NF','SF','FM','NA','WR')",fields="PROP_NAME,PROP_CODE,PROP_ACRES,TRANS_TYPE,PROGRAM",off="0.00005",page=100,bbox=False),
 'cfor':lambda:dl("https://dnrmaps.wi.gov/arcgis/rest/services/LF_DML/LF_DNR_PUBLIC_LAND_WTM_Ext/MapServer/0",O+"cfor.geojson",fields="FR_PROP_NAME",off="0.00005",page=100,bbox=False),
 'units_wi':lambda:dl("https://dnrmaps.wi.gov/arcgis/rest/services/WM_CWD/WM_DMU_MSU_DMZ_Ext/MapServer/2",O+"unitsraw.geojson",fields="DEER_MANAGEMENT_ZONE,DEER_MGMT_UNIT_ID,METRO_SUBUNIT_NAME",off="0.0001",page=20,bbox=False),
 'state':lambda:dl(TW+"/State_County/MapServer/0",O+"state.geojson",where=f"STUSAB='{CFG['ab']}'",bbox=False,off="0.0002",page=5),
 'places':lambda:[esri(TW+"/Places_CouSub_ConCity_SubMCD/MapServer/4",O+"places.json",f"STATE='{CFG['fips']}'"),esri(TW+"/Places_CouSub_ConCity_SubMCD/MapServer/5",O+"cdp.json",f"STATE='{CFG['fips']}'")],
 'tprim':lambda:dl(TW+"/Transportation/MapServer/2",O+"tprim.geojson",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'tsec':lambda:dl(TW+"/Transportation/MapServer/6",O+"tsec.geojson",where="MTFCC='S1200'",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'tcty':lambda:dl(TW+"/Transportation/MapServer/8",O+"tcty.geojson",where="RTTYP='C'",fields="NAME,RTTYP,MTFCC",off="0.00002",page=500),
 'mvum1':lambda:dl(E+"/EDW_MVUM_02/MapServer/1",O+"mvum1.geojson",off="0.00002",page=500),
 'mvum2':lambda:dl(E+"/EDW_MVUM_02/MapServer/2",O+"mvum2.geojson",off="0.00002",page=500),
 'rec':lambda:dl(E+"/EDW_RecreationOpportunities_01/MapServer/0",O+"rec.geojson",fields="recareaname,markeractivity,markeractivitygroup,recareaurl,forestname",page=1000),
 'urban':lambda:dl(TW+"/Urban/MapServer/0",O+"urban.geojson",fields="NAME,UA,AREALAND",off="0.0003",page=20),
 'hosp':lambda:dl("https://services.arcgis.com/XG15cJAlne2vxtgt/ArcGIS/rest/services/Hospitals_hifld/FeatureServer/0",O+"hosp.geojson",where=f"STATE IN ({CFG['nb']})",fields="NAME,CITY,STATE,TYPE,STATUS,TRAUMA,HELIPAD",page=500),
 'wild':lambda:dl(E+"/EDW_Wilderness_02/MapServer/0",O+"wild.geojson",off="0.0001",page=50),
}
for k in sys.argv[1:]:J[k]()
