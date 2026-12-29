"""Retrieve NASA's rendered water-gain reference map for same date pair (Dec 10-Nov 28)."""
from pathlib import Path
import urllib.request,urllib.parse,json,base64,io
from PIL import Image
from rasterio.warp import transform_bounds
from rasterio.transform import from_bounds
import rasterio,numpy as np
from fetch_event import BBOX
D=Path(__file__).resolve().parents[1]/'data'; url='https://gis.earthdata.nasa.gov/portal/rest/services/DISASTERS_202512_FLOOD_WA/2512_opera_dswx_s1/MapServer/'
left,bottom,right,top=transform_bounds(4326,32610,*BBOX,densify_pts=21); left,bottom=np.floor(np.array([left,bottom])/30)*30;right,top=np.ceil(np.array([right,top])/30)*30;w=int((right-left)/30);h=int((top-bottom)/30)
q=urllib.parse.urlencode(dict(bbox=f'{left},{bottom},{right},{top}',bboxSR=32610,imageSR=32610,size=f'{w},{h}',format='png32',transparent='true',layers='show:4',dpi=96,f='image'))
b=urllib.request.urlopen(url+'export?'+q,timeout=120).read();(D/'nasa_gain.png').write_bytes(b);im=np.array(Image.open(io.BytesIO(b)).convert('RGBA'));print('raster',im.shape,'target',h,w,flush=True)
legend=json.loads((D/'nasa_legend.json').read_text()); layer=next(l for l in legend['layers'] if l['layerId']==4)
colors=[]
for item in layer['legend']:
    a=np.array(Image.open(io.BytesIO(base64.b64decode(item['imageData']))).convert('RGBA')); colors.append(a[a.shape[0]//2,a.shape[1]//2]); print(item['label'],colors[-1])
print('most common RGB', sorted(zip(*np.unique(im.reshape(-1,4),axis=0,return_counts=True)),key=lambda v:-v[1])[:8],flush=True)
# Exact legend RGB matches for an opaque rendered map. All other pixels are nodata, not absence of flood.
out=np.full((h,w),255,dtype='uint8')
for i,c in enumerate(colors):out[(np.max(np.abs(im[:,:,:3].astype(int)-c[:3].astype(int)),axis=2)==0)&(im[:,:,3]>0)]=i
with rasterio.open(D/'nasa_gain.tif','w',driver='GTiff',width=w,height=h,count=1,dtype='uint8',crs='EPSG:32610',transform=from_bounds(left,bottom,right,top,w,h),nodata=255,compress='deflate') as ds:ds.write(out,1)
print('reference cells',np.unique(out,return_counts=True))
