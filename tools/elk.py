import json,urllib.parse,subprocess
from PIL import Image,ImageDraw,ImageChops
import numpy as np
B="https://services5.arcgis.com/ttNGmDvKQA7oeDQ3/arcgis/rest/services/CPWSpeciesData/FeatureServer"
def fetch(L):
    feats=[];off=0
    while True:
        p={"where":"1=1","outFields":"FID","returnGeometry":"true","outSR":"4326","geometryPrecision":"5","maxAllowableOffset":"0.0005","resultOffset":off,"resultRecordCount":1000,"f":"json"}
        r=subprocess.run(["curl","-s","-m","180",B+f"/{L}/query?"+urllib.parse.urlencode(p)],capture_output=True);d=json.loads(r.stdout)
        fs=d.get('features',[]);feats+=fs
        if not d.get('exceededTransferLimit') or not fs:break
        off+=len(fs)
    return feats
CS=.0025;NX=int(round(4.5/CS));NY=int(round(4.1/CS))
bits={36:0,35:1,37:2,43:3,41:4,42:5,40:6,39:7}
acc=np.zeros((NY,NX),np.uint8)
for L,b in bits.items():
    fs=fetch(L);lay=np.zeros((NY,NX),bool)
    for f in fs:
        im=Image.new('1',(NX,NY),0)
        for ring in f['geometry'].get('rings',[]):
            r=Image.new('1',(NX,NY),0);ImageDraw.Draw(r).polygon([((x+109.1)/CS,(41.05-y)/CS) for x,y in ring],fill=1,outline=1)
            im=ImageChops.logical_xor(im,r)
        lay|=np.array(im,bool)
    acc|=(lay.astype(np.uint8)<<b);print(L,len(fs),lay.mean(),flush=True)
Image.fromarray(acc,'L').save('app/elkrange.png',optimize=True)
fs=fetch(33);enc=[]
for f in fs:
    for p in f['geometry']['paths']:
        pts=[(round((x+109.1)*1e3),round((41.05-y)*1e3)) for x,y in p if -109.3<x<-104.4 and 36.9<y<41.1]
        if len(pts)<2:continue
        s=[f"{pts[0][0]},{pts[0][1]}"];px,py=pts[0]
        for X,Y in pts[1:]:
            if (X,Y)!=(px,py):s.append(f"{X-px},{Y-py}");px,py=X,Y
        enc.append(' '.join(s))
json.dump({'mig':'\n'.join(enc)},open('data/elkmig.json','w'));print('mig',len(fs),len(enc))
