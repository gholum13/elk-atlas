import json,numpy as np
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage
from PIL import Image
CS=.001;NX,NY=4500,4100;T=from_origin(-109.1,41.05,CS,CS)
a=np.array(Image.open("app/own.png"))&15;c=a&7;cp=(a>>3)&1
pub=((c>=1)&(c<=3))|(cp==1)
r=json.load(open('app/roads.json'))
lines=[]
for l in r['ln'].split('\n'):
    t=l.split(' ');cl,i,x,y=map(int,t[0].split(','))
    if cl in(5,6):continue
    p=[(-109.1+x/1e4,41.05-y/1e4)]
    for q in t[1:]:
        dx,dy=map(int,q.split(','));x+=dx;y+=dy;p.append((-109.1+x/1e4,41.05-y/1e4))
    if len(p)>1:lines.append(({'type':'LineString','coordinates':p},1))
rd=features.rasterize(lines,out_shape=(NY,NX),transform=T,fill=0,all_touched=True,dtype='uint8')
# trailheads / campgrounds
d=json.load(open('app/data.json'));e=json.load(open('app/extra.json'))
pts=[]
for ln in d['pts'].split('\n'):
    import re;m=re.match(r'^(\w)(\d+),(\d+),',ln);pts.append((-109.1+int(m.group(2))*.002,41.05-int(m.group(3))*.002))
pts+=[(p[2],p[3]) for p in e['th2']]
for lo,la in pts:
    x=int((lo+109.1)/CS);y=int((41.05-la)/CS)
    if 0<=x<NX and 0<=y<NY: rd[max(0,y-2):y+3,max(0,x-2):x+3]=1
lab,n=ndimage.label(pub)   # 4-connectivity: corner-only contact = separate
acc=np.zeros(n+1,bool);acc[np.unique(lab[(rd==1)&pub])]=True;acc[0]=True
# parcels touching the state edge or outside: treat as accessible from neighbour state
edge=np.unique(np.concatenate([lab[0],lab[-1],lab[:,0],lab[:,-1]]));acc[edge]=True
sz=np.bincount(lab.ravel(),minlength=n+1)
ll=(~acc)&(sz>=40)
mask=ll[lab]
print('components',n,'landlocked',ll.sum(),'cells',mask.sum(),'acres~',int(mask.sum()*2.36))
a2=a|(mask.astype(np.uint8)<<4)
Image.fromarray(a2,'L').save('app/own.png',optimize=True)
