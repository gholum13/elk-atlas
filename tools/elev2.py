import subprocess,io,numpy as np,tifffile
from PIL import Image
B="https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
u=f"{B}?bbox=-109.1,36.95,-104.6,41.05&bboxSR=4326&imageSR=4326&size=1800,1640&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&compression=LZW&f=image"
r=subprocess.run(["curl","-s","-m","300",u],capture_output=True);a=tifffile.imread(io.BytesIO(r.stdout)).astype(float)
print(a.shape,np.nanmin(a),np.nanmax(a))
ft=np.clip(np.round(a*3.28084),0,65535).astype(np.uint16)
rgb=np.zeros(a.shape+(3,),np.uint8);rgb[...,0]=ft>>8;rgb[...,1]=ft&255
Image.fromarray(rgb,'RGB').save('app/elev2.png',optimize=True)
for lo,la in [(-105.6156,40.2549),(-106.1817,39.1178),(-108.55,39.07)]:
    print(lo,la,ft[int((41.05-la)/.0025),int((lo+109.1)/.0025)])
