import json,numpy as np
from rasterio import features
from rasterio.transform import from_origin
from shapely.geometry import shape,Polygon,MultiPolygon,mapping
from PIL import Image
CS=.001;NX,NY=4500,4100;T=from_origin(-109.1,41.05,CS,CS)
def geoms(path,cond=lambda a:True):
    out=[]
    for f in json.load(open(path)):
        g=f.get('geometry');a=f['attributes']
        if not g or 'rings' not in g or not cond(a):continue
        rings=[r for r in g['rings'] if len(r)>=4]
        if rings: out.append(({'type':'Polygon','coordinates':rings},a))
    return out
sma=geoms('data/blm/sma.json')
cls={'BLM':1,'USFS':2,'USFS_NG':2,'USFS_LU':2,'STA':4,'LOCAL':4,'OTHER':4,'BOR':4,'NPS':5,'USFW':5,'DOD':5,'BIA':5}
order=[4,5,1,2]
shapes=[]
for k in order:
    shapes+=[(g,k) for g,a in sma if cls.get(a['adm_manage'])==k]
ras=features.rasterize(shapes,out_shape=(NY,NX),transform=T,fill=0,dtype='uint8',all_touched=False)
# wilderness over federal
wild=[g for g,a in geoms('data/blm/wild.json')]+[g for g,a in geoms('data/blm/blmwild.json')]
wm=features.rasterize([(g,1) for g in wild],out_shape=(NY,NX),transform=T,fill=0,dtype='uint8')
ras[(wm==1)&((ras==1)|(ras==2))]=3
# outside Colorado
lon=-109.1+(np.arange(NX)+.5)*CS;lat=41.05-(np.arange(NY)+.5)*CS;LO,LA=np.meshgrid(lon,lat)
outside=(LO<-109.05)|(LA>41.0)|(LA<37.0)
ras[outside]=6
cp=geoms('data/blm/cpwprop.json')
cm=features.rasterize([(g,1) for g,a in cp],out_shape=(NY,NX),transform=T,fill=0,dtype='uint8')
ras=ras|(cm.astype(np.uint8)<<3)
Image.fromarray(ras,'L').save('app/own.png',optimize=True)
import collections;print(collections.Counter((ras&7).ravel().tolist()),(ras>>3).mean(),len(sma),len(wild),len(cp))
json.dump([[a['PropName'],a['PropType'],a['Acres'],*[round(sum(p[0] for p in g['coordinates'][0])/len(g['coordinates'][0]),4),round(sum(p[1] for p in g['coordinates'][0])/len(g['coordinates'][0]),4)]] for g,a in cp],open('data/cpwlab2.json','w'))
