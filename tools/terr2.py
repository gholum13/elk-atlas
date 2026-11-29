import json,subprocess,io,os,numpy as np,tifffile
from scipy import ndimage
from PIL import Image,ImageDraw
from skimage import measure
from matplotlib.path import Path
from concurrent.futures import ThreadPoolExecutor
B="https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
d=json.load(open('elk-atlas/docs/data.json'))
G={}
for ln in d['gmu'].split('\n'):
    u,v=ln.split(':');rings=[]
    for r in v.split('|'):
        x=y=0;pts=[]
        for p in r.split():
            a,b=map(int,p.split(','));x+=a;y+=b;pts.append((-109.1+x*.003,41.05-y*.003))
        rings.append(np.array(pts))
    G[int(u)]=rings
def get(bb,W,H):
    u=f"{B}?bbox={bb[0]},{bb[1]},{bb[2]},{bb[3]}&bboxSR=4326&imageSR=4326&size={W},{H}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&compression=LZW&f=image"
    import time
    for t in range(8):
        r=subprocess.run(["curl","-s","-m","240",u],capture_output=True)
        if t: time.sleep(2*t)
        try:
            a=tifffile.imread(io.BytesIO(r.stdout)).astype(float)
            if a.shape==(H,W): return a
        except Exception: pass
    raise RuntimeError('fail')
stops=[(4000,(214,196,150)),(6000,(201,186,130)),(6500,(176,178,112)),(8000,(140,168,96)),(9500,(86,132,78)),(11000,(52,98,62)),(11500,(128,118,96)),(13000,(150,138,116)),(14500,(168,156,136))]
def tint(ft):
    e=[s[0] for s in stops];return np.stack([np.interp(ft,e,[s[1][k] for s in stops]) for k in range(3)],-1)
def one(u):
    pf=f'data/tp/{u}.json'
    if os.path.exists(pf) and not os.environ.get('FORCE'): return json.load(open(pf))
    try: return _one(u)
    except Exception as e: print('FAIL',u,e,flush=True); return [u,None,None]
def _one(u):
    rings=G[u];allp=np.vstack(rings);x0,y0=allp.min(0);x1,y1=allp.max(0)
    mx=max((x1-x0)*.18,.06);my=max((y1-y0)*.18,.05);bb=[round(x0-mx,4),round(y0-my,4),round(x1+mx,4),round(y1+my,4)]
    kk=np.cos(np.radians((bb[1]+bb[3])/2));ar=(bb[2]-bb[0])*kk/(bb[3]-bb[1])
    W=1300 if ar>=1 else int(1300*ar);H=int(W/ar)
    if H>1300: H=1300;W=int(H*ar)
    z=get(bb,W,H);z[z<-100]=np.nan;z=np.where(np.isnan(z),np.nanmean(z),z)
    mxm=(bb[2]-bb[0])/W*111320*kk;mym=(bb[3]-bb[1])/H*111320
    gy,gx=np.gradient(ndimage.gaussian_filter(z,0.6),mym,mxm)
    slope=np.arctan(np.hypot(gx,gy));asp=np.arctan2(-gx,gy)
    az,alt=np.radians(315),np.radians(42)
    hs=np.clip(np.sin(alt)*np.cos(slope)+np.cos(alt)*np.sin(slope)*np.cos(az-asp),0,1)
    ft=z*3.28084
    rgb=np.clip(tint(ft)*(0.42+0.68*hs[...,None]),0,255).astype(np.uint8)
    im=Image.fromarray(rgb);dr=ImageDraw.Draw(im)
    fs=ndimage.gaussian_filter(ft,1.2)
    step=200 if (bb[2]-bb[0])<0.9 else 250
    for lev in range(int(np.nanmin(fs)//step*step)+step,int(np.nanmax(fs))+1,step):
        idx=lev%1000==0
        for cn in measure.find_contours(fs,lev):
            if len(cn)<8: continue
            dr.line([(p[1],p[0]) for p in cn[::2]],fill=(55,45,34) if idx else (110,98,82),width=1)
    im.save(f'elk-atlas/docs/terrain/t{u}.jpg',quality=74,optimize=True,progressive=True)
    # stats inside unit
    yy,xx=np.mgrid[0:H,0:W];lon=bb[0]+(xx+.5)/W*(bb[2]-bb[0]);la=bb[3]-(yy+.5)/H*(bb[3]-bb[1])
    ins=np.zeros((H,W),bool);P=np.c_[lon.ravel(),la.ravel()]
    for r in rings: ins^=Path(r).contains_points(P).reshape(H,W)
    f2=ft[ins];sl=np.degrees(slope[ins])
    st=[int(f2.min()),int(np.median(f2)),int(f2.max()),round(float((f2>9500).mean()),3),round(float((f2>11500).mean()),3),round(float((sl>30).mean()),3)] if f2.size else None
    json.dump([u,bb,st],open(f'data/tp/{u}.json','w'))
    return u,bb,st
meta={};stats={}
with ThreadPoolExecutor(6) as ex:
    for i,(u,bb,st) in enumerate(ex.map(one,sorted(G))):
        if bb: meta[u]=bb;stats[u]=st
        if i%20==0: print(i,u,st,flush=True)
json.dump({'terr':meta,'terrStats':stats},open('data/terr2.json','w'))
tot=sum(os.path.getsize('elk-atlas/docs/terrain/'+f) for f in os.listdir('elk-atlas/docs/terrain'));print('done',len(meta),tot)
