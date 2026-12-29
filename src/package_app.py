"""Prepare browser map overlays and data. Projected imagery is warped to web Mercator."""
from pathlib import Path
import json,shutil,numpy as np,rasterio
from rasterio.warp import calculate_default_transform,reproject,Resampling,transform_bounds
from PIL import Image
R=Path(__file__).resolve().parents[1];D=R/'data';O=R/'results';A=R/'app'/'data';A.mkdir(exist_ok=True)
meta={}
for name,path,color in [('nasa',D/'nasa_gain.tif',(39,118,181)),('ml',O/'ml_gain.tif',(180,65,150))]:
    if not path.exists():continue
    with rasterio.open(path) as ds:
        t,w,h=calculate_default_transform(ds.crs,'EPSG:3857',ds.width,ds.height,*ds.bounds,resolution=30 if name=='nasa' else 15)
        dst=np.full((h,w),255,'uint8');reproject(ds.read(1),dst,src_transform=ds.transform,src_crs=ds.crs,dst_transform=t,dst_crs='EPSG:3857',src_nodata=255,dst_nodata=255,resampling=Resampling.max)
        out=np.zeros((h,w,4),'uint8');out[dst==1]=[*color,210];Image.fromarray(out).save(A/f'{name}_gain.png',optimize=True)
        bounds=rasterio.transform.array_bounds(h,w,t);left,bottom,right,top=transform_bounds('EPSG:3857','EPSG:4326',*bounds);meta[name]={'bounds':[[bottom,left],[top,right]]}
(A/'map_meta.json').write_text(json.dumps(meta))
for name in ['gauges.json','gauge_names.json','history.json']:
    if (D/name).exists():shutil.copy2(D/name,A/name)
for name in ['access_metrics.json','population.geojson','exposed_roads.geojson','hospitals.geojson']:
    if (O/'nasa'/name).exists():shutil.copy2(O/'nasa'/name,A/name)
    if (O/'ml'/name).exists():
        (A/'ml').mkdir(exist_ok=True);shutil.copy2(O/'ml'/name,A/'ml'/name)
for name in ['metrics.json','event_comparison.json']:
    if (O/name).exists():shutil.copy2(O/name,A/name)
print('web map layers:',list(meta),flush=True)
