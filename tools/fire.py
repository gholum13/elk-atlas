import json,urllib.parse,subprocess
G='{"xmin":-109.1,"ymin":36.95,"xmax":-104.6,"ymax":41.05,"spatialReference":{"wkid":4326}}'
def fetch(url,where,fields):
    out=[];off=0
    while True:
        p={"where":where,"geometry":G,"geometryType":"esriGeometryEnvelope","inSR":"4326","outFields":fields,"outSR":"4326","geometryPrecision":"4","maxAllowableOffset":"0.0008","resultOffset":off,"resultRecordCount":500,"f":"json"}
        r=subprocess.run(["curl","-s","-m","240",url+"/query?"+urllib.parse.urlencode(p)],capture_output=True);d=json.loads(r.stdout)
        fs=d.get('features',[]);out+=fs
        if not d.get('exceededTransferLimit') or not fs:break
        off+=len(fs)
    return out
H="https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/InterAgencyFirePerimeterHistory_All_Years_View/FeatureServer/0"
W="https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters/FeatureServer/0"
h=fetch(H,"FIRE_YEAR_INT>=2000 AND FIRE_YEAR_INT<=2026 AND GIS_ACRES>=200","INCIDENT,FIRE_YEAR_INT,GIS_ACRES")
fl=json.loads(subprocess.run(["curl","-s","-m","60",W+"?f=json"],capture_output=True).stdout)
names=[f['name'] for f in fl['fields']];print([n for n in names if 'Acre' in n or 'Name' in n or 'Discovery' in n][:12])
w=fetch(W,"poly_GISAcres>=200","poly_IncidentName,attr_FireDiscoveryDateTime,poly_GISAcres")
print(len(h),len(w))
recs={}
for f in h:
    a=f['attributes'];g=f.get('geometry')
    if not g:continue
    k=((a['INCIDENT'] or '').strip().upper(),a['FIRE_YEAR_INT'])
    if k not in recs or a['GIS_ACRES']>recs[k][2]: recs[k]=[(a['INCIDENT'] or 'Unnamed').strip().title(),a['FIRE_YEAR_INT'],a['GIS_ACRES'],g['rings']]
import datetime
for f in w:
    a=f['attributes'];g=f.get('geometry')
    if not g or not a['attr_FireDiscoveryDateTime']:continue
    y=datetime.datetime.utcfromtimestamp(a['attr_FireDiscoveryDateTime']/1000).year
    k=((a['poly_IncidentName'] or '').strip().upper(),y)
    if k not in recs or a['poly_GISAcres']>recs[k][2]: recs[k]=[(a['poly_IncidentName'] or 'Unnamed').strip().title(),y,a['poly_GISAcres'],g['rings']]
enc=[]
for nm,y,ac,rings in recs.values():
    rs=[]
    for r in rings:
        pts=[(round((x+109.1)*1e3),round((41.05-yy)*1e3)) for x,yy in r]
        if len(pts)<4:continue
        s=[f"{pts[0][0]},{pts[0][1]}"];px,py=pts[0]
        for X,Y in pts[1:]:
            if (X,Y)!=(px,py):s.append(f"{X-px},{Y-py}");px,py=X,Y
        if len(s)>=4: rs.append(' '.join(s))
    if rs: enc.append(f"{nm.replace('|','/')}|{y}|{round(ac)}|"+';'.join(rs))
json.dump({'fires':'\n'.join(enc)},open('data/fires.json','w'))
import collections;print(len(enc),collections.Counter(int(e.split('|')[1])//5*5 for e in enc))
