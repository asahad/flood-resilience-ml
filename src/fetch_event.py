"""Read matched same-orbit Sentinel-1 RTC imagery at 10 m for the Nooksack flood case."""
import json, urllib.request, urllib.parse, concurrent.futures
from pathlib import Path
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from rasterio.windows import from_bounds, Window
import fsspec,ssl,os
ROOT=Path(__file__).resolve().parents[1];D=ROOT/'data'
BBOX=(-122.60,48.72,-122.23,49.00)
PRE='20251128T020137';POST='20251210T020137'
# 10 m resolution so model texture features have similar footprint to training.
left,bottom,right,top=transform_bounds('EPSG:4326','EPSG:32610',*BBOX,densify_pts=21)
left,bottom=np.floor(np.array([left,bottom])/10)*10;right,top=np.ceil(np.array([right,top])/10)*10
T=from_origin(left,top,10,10);W=int((right-left)/10);H=int((top-bottom)/10)
def fetch(task):
    name,band,item=task;href=item['assets'][band]['href']; path=D/f'{name}_{band}.tif'
    if path.exists():return
    u='https://planetarycomputer.microsoft.com/api/sas/v1/sign?'+urllib.parse.urlencode({'href':href})
    signed=json.load(urllib.request.urlopen(u,timeout=30))['href']
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='3'):
        fs=fsspec.filesystem("https",client_kwargs={"trust_env":True},ssl=ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE")),block_size=4*1024*1024)
        with rasterio.open(signed,opener=fs) as ds:
            print(name,band,ds.crs,ds.shape,ds.nodata,flush=True)
            dest=np.full((H,W),np.nan,dtype=np.float32)
            bb=transform_bounds("EPSG:32610",ds.crs,left,bottom,right,top,densify_pts=21)
            win=from_bounds(*bb,transform=ds.transform).round_offsets().round_lengths();win=win.intersection(Window(0,0,ds.width,ds.height))
            arr=ds.read(1,window=win); print(name,band,"read",arr.shape,flush=True)
            reproject(arr,dest,src_transform=ds.window_transform(win),src_crs=ds.crs,src_nodata=ds.nodata,dst_transform=T,dst_crs='EPSG:32610',dst_nodata=np.nan,resampling=Resampling.bilinear)
    # RTC asset uses linear power; convert to dB. Mask non-positive values.
    dest=np.where(dest>0,10*np.log10(np.maximum(dest,1e-12)),np.nan).astype('float32')
    with rasterio.open(path,'w',driver='GTiff',width=W,height=H,count=1,dtype='float32',crs='EPSG:32610',transform=T,nodata=np.nan,compress='deflate',tiled=True) as dst:dst.write(dest,1)
    print(name,band,'valid',int(np.isfinite(dest).sum()),'median dB',float(np.nanmedian(dest)),flush=True)
if __name__=='__main__':
    ss=[]
    for name,file,stamp in [('pre','rtc_pre.json',PRE),('post','rtc.json',POST)]:
        f=next(f for f in json.loads((D/file).read_text())['features'] if stamp in f['id']);ss.extend((name,b,f) for b in ['vv','vh'])
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as p:list(p.map(fetch,ss))
