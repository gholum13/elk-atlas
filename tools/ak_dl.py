"""Download Alaska layers (geojson, paged) into /home/claude/data/ak/. Usage: python3 ak_dl.py name ..."""
import json, urllib.parse, subprocess, sys, time, os
O = '/home/claude/data/ak/'; os.makedirs(O, exist_ok=True)
BB = "-179.3,51.1,-129.9,71.5"
def dl(url, out, where="1=1", fields="*", off=None, page=500, bbox=False):
    base = {"where": where, "outFields": fields, "returnGeometry": "true", "outSR": "4326", "f": "geojson"}
    if off: base["maxAllowableOffset"] = off
    q = {"where": where, "returnIdsOnly": "true", "f": "json"}
    if bbox: q.update({"geometry": BB, "geometryType": "esriGeometryEnvelope", "inSR": "4326", "spatialRel": "esriSpatialRelIntersects"})
    ids = None
    for t in range(6):
        try: ids = json.loads(subprocess.run(["curl", "-s", "-m", "300", url + "/query?" + urllib.parse.urlencode(q)], capture_output=True).stdout)["objectIds"]; break
        except Exception: time.sleep(3 * (t + 1))
    ids = sorted(ids or []); feats = []
    for i in range(0, len(ids), page):
        p = dict(base); p.pop("where"); p["objectIds"] = ",".join(map(str, ids[i:i + page]))
        for t in range(6):
            r = subprocess.run(["curl", "-s", "-m", "300", "-X", "POST", "--data", urllib.parse.urlencode(p), url + "/query"], capture_output=True)
            try: feats += json.loads(r.stdout)["features"]; break
            except Exception: time.sleep(3 * (t + 1))
        else: print('FAIL page', i, flush=True)
    json.dump({"type": "FeatureCollection", "features": feats}, open(out, 'w')); print(out, len(ids), len(feats), flush=True)
A = "https://gis.adfg.alaska.gov/ags/rest/services"
TW = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb"
def esri(url, out, where):
    q = {"where": where, "outFields": "NAME,INTPTLON,INTPTLAT", "returnGeometry": "false", "f": "json"}
    r = subprocess.run(["curl", "-s", "-m", "180", url + "/query?" + urllib.parse.urlencode(q)], capture_output=True); open(out, 'wb').write(r.stdout); print(out, len(json.loads(r.stdout).get('features', [])))
J = {
 'gmu': lambda: dl(A + "/wc_public/GMUSubunits/FeatureServer/4", O + "gmu.geojson", off="0.001", page=10),
 'closed': lambda: dl(A + "/wc_public/SpecialAreas/MapServer/0", O + "closed.geojson", off="0.001", page=20),
 'cua': lambda: dl(A + "/wc_public/SpecialAreas/MapServer/2", O + "cua.geojson", off="0.001", page=20),
 'mgmt': lambda: dl(A + "/wc_public/SpecialAreas/MapServer/3", O + "mgmt.geojson", off="0.001", page=20),
 # BLM's generalized surface land status (via USFWS Region 7): State, federal agencies, Native corporation and other private land
 'land': lambda: dl("https://services.arcgis.com/QVENGdaPbd4LUkLV/ArcGIS/rest/services/FWS_R7_Realty_BLM_Land_Status_feature_layer/FeatureServer/0",
                    O + "land.geojson", fields="STATUS_TYP", off="0.002", page=1000),
 'state': lambda: dl(TW + "/State_County/MapServer/0", O + "state.geojson", where="STUSAB='AK'", off="0.002", page=5),
 'places': lambda: [esri(TW + "/Places_CouSub_ConCity_SubMCD/MapServer/4", O + "places.json", "STATE='02'"), esri(TW + "/Places_CouSub_ConCity_SubMCD/MapServer/5", O + "cdp.json", "STATE='02'")],
 'tprim': lambda: dl(TW + "/Transportation/MapServer/2", O + "tprim.geojson", fields="NAME,RTTYP,MTFCC", off="0.0001", page=500, bbox=True),
 'tsec': lambda: dl(TW + "/Transportation/MapServer/6", O + "tsec.geojson", where="MTFCC='S1200'", fields="NAME,RTTYP,MTFCC", off="0.0001", page=500, bbox=True),
 'nps': lambda: dl("https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/NPS_Land_Resources_Division_Boundary_and_Tract_Data_Service/FeatureServer/2", O + "nps.geojson", where="STATE='AK'", fields="UNIT_CODE,UNIT_NAME,UNIT_TYPE", off="0.002", page=5),
 'moose': lambda: dl(A + "/homeranges/LandMammals_layers/MapServer/6", O + "moose.geojson", off="0.002", page=5),
 'caribou': lambda: dl(A + "/homeranges/LandMammals_layers/MapServer/2", O + "caribou.geojson", off="0.002", page=5),
}
for k in sys.argv[1:]: J[k]()
