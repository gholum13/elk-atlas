import tifffile,numpy as np
from PIL import Image
a=tifffile.imread('dl/nlcd5070.tif')
X0,Y1,px=-1152090.0,2079810.0,90.0
# GRS80 Albers EPSG:5070
A=6378137.0;f=1/298.257222101;e2=2*f-f*f;e=np.sqrt(e2)
r=np.radians;lat1,lat2,lat0,lon0=r(29.5),r(45.5),r(23.0),r(-96.0)
m=lambda p:np.cos(p)/np.sqrt(1-e2*np.sin(p)**2)
q=lambda p:(1-e2)*(np.sin(p)/(1-e2*np.sin(p)**2)-1/(2*e)*np.log((1-e*np.sin(p))/(1+e*np.sin(p))))
m1,m2=m(lat1),m(lat2);q1,q2,q0=q(lat1),q(lat2),q(lat0)
n=(m1**2-m2**2)/(q2-q1);C=m1**2+n*q1;rho0=A*np.sqrt(C-n*q0)/n
CS=0.002;NX=int(round(4.5/CS));NY=int(round(4.1/CS))
lon=-109.1+(np.arange(NX)+.5)*CS;lat=41.05-(np.arange(NY)+.5)*CS
LO,LA=np.meshgrid(r(lon),r(lat))
rho=A*np.sqrt(C-n*q(LA))/n;th=n*(LO-lon0)
x=rho*np.sin(th);y=rho0-rho*np.cos(th)
j=np.clip(((x-X0)/px).astype(int),0,a.shape[1]-1);i=np.clip(((Y1-y)/px).astype(int),0,a.shape[0]-1)
v=a[i,j]
lut=np.zeros(256,np.uint8)
for k,c in {11:1,12:3,21:2,22:2,23:2,24:2,31:3,41:4,42:5,43:6,52:7,71:8,81:9,82:9,90:10,95:10}.items():lut[k]=c
out=lut[v]
Image.fromarray(out,'L').save('app/veg.png',optimize=True)
import collections;print(collections.Counter(out.ravel().tolist()))
# sanity: Grand Mesa top (-108.0,39.05) should be evergreen/deciduous; Grand Junction (-108.55,39.07) developed
for lo,la in [(-108.0,39.05),(-108.55,39.07),(-105.0,39.74),(-107.3,39.0)]:
    print(lo,la,out[int((41.05-la)/CS),int((lo+109.1)/CS)])
