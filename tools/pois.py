import json,urllib.parse,subprocess,csv,io
B="https://services5.arcgis.com/ttNGmDvKQA7oeDQ3/arcgis/rest/services"
def q(url,where="1=1",fields="*"):
    out=[];off=0
    while True:
        p={"where":where,"geometry":'{"xmin":-109.1,"ymin":36.95,"xmax":-104.6,"ymax":41.05,"spatialReference":{"wkid":4326}}',"geometryType":"esriGeometryEnvelope","inSR":"4326","outFields":fields,"outSR":"4326","resultOffset":off,"resultRecordCount":1000,"f":"json"}
        d=json.loads(subprocess.run(["curl","-s","-m","120",url+"/query?"+urllib.parse.urlencode(p)],capture_output=True).stdout)
        fs=d.get('features',[]);out+=fs
        if not d.get('exceededTransferLimit') or not fs:break
        off+=len(fs)
    return out
off=q(B+"/CPWAdminData/FeatureServer/28")
print(len(off),off[0]['attributes'] if off else None)
th=q(B+"/COTREX_Trailheads_June_2025/FeatureServer/0",fields="name,type,manager")
print(len(th),[f['attributes'] for f in th[:3]])
import collections;print(collections.Counter(f['attributes']['manager'] for f in th).most_common(12))
json.dump({'off':off,'th':th},open('data/cpwpois.json','w'))
