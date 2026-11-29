"""Rasterize BLM national SMA per agency for a state grid via MapServer export (EPSG:4326 pixels).
Usage: python3 mt_sma.py OUTDIR x0 y0 w h cs"""
import sys,subprocess,io,os,numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
out,x0,y0,w,h,cs=sys.argv[1],*map(float,sys.argv[2:7])
NX,NY=round(w/cs),round(h/cs);TW,TH=1210,1200
U="https://gis.blm.gov/arcgis/rest/services/lands/BLM_Natl_SMA_LimitedScale/MapServer/export"
LAY={'DOD':21,'BLM':22,'NPS':23,'USFS':24,'USFW':25,'BOR':26,'BIA':27,'OFED':28,'STATE':29,'LOCAL':30}
def tile(a):
    k,tx,ty=a;fn=f'{out}/{k}_{tx}_{ty}.png'
    if os.path.exists(fn):return
    bx0=x0+tx*cs;by1=y0-ty*cs;bw=min(TW,NX-tx);bh=min(TH,NY-ty)
    u=f"{U}?bbox={bx0},{by1-bh*cs},{bx0+bw*cs},{by1}&bboxSR=4326&imageSR=4326&size={bw},{bh}&format=png32&transparent=true&layers=show:{LAY[k]}&dpi=3&f=image"
    for t in range(6):
        r=subprocess.run(["curl","-s","-m","180",u],capture_output=True)
        try:
            im=Image.open(io.BytesIO(r.stdout));im.load()
            if im.size==(bw,bh):open(fn,'wb').write(r.stdout);return
        except Exception:pass
    print('FAIL',fn,flush=True)
jobs=[(k,tx,ty) for k in LAY for ty in range(0,NY,TH) for tx in range(0,NX,TW)]
with ThreadPoolExecutor(6) as ex:list(ex.map(tile,jobs))
for k in LAY:
    m=np.zeros((NY,NX),bool)
    for ty in range(0,NY,TH):
        for tx in range(0,NX,TW):
            a=np.array(Image.open(f'{out}/{k}_{tx}_{ty}.png').convert('RGBA'))
            m[ty:ty+a.shape[0],tx:tx+a.shape[1]]=a[...,3]>40
    np.save(f'{out}/{k}.npy',m);print(k,round(m.mean(),4),flush=True)
