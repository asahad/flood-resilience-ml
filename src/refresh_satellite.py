"""Discover and process the latest full-coverage same-orbit Sentinel-1 RTC pair.
Recent water gain is change detection, NOT verified flooding or a routing warning.
Writes current products atomically; does not overwrite historical event or publish on failure.
"""
from pathlib import Path
import json,datetime as dt,urllib.request,urllib.parse,concurrent.futures,shutil,os
import numpy as np,rasterio,joblib
from rasterio.warp import calculate_default_transform,reproject,Resampling,transform_bounds
from PIL import Image
from scipy.ndimage import label
from shapely.geometry import shape,box
import fetch_event
from train import features
R=Path(__file__).resolve().parents[1];D=R/'data'/'recent';D.mkdir(parents=True,exist_ok=True);O=R/'results';A=R/'app'/'data';BBOX=fetch_event.BBOX
STAC='https://planetarycomputer.microsoft.com/api/stac/v1/search'
def choose_pair(items):
    area=box(*BBOX);good=[x for x in items if x.get('geometry') and shape(x['geometry']).intersection(area).area/area.area>=.999 and all(b in x.get('assets',{}) for b in ('vv','vh'))]
    good.sort(key=lambda x:x['properties']['datetime'],reverse=True)
    for post in good:
        filters=('sat:relative_orbit','sat:orbit_state','platform')
        for pre in good:
            p,q=post['properties'],pre['properties']
            if q['datetime']<p['datetime'] and all(p.get(k)==q.get(k) and p.get(k) is not None for k in filters):
                return pre,post
    raise ValueError('No matched same-sensor same-orbit full-coverage pair found')
def stac():
    now=dt.datetime.now(dt.timezone.utc);start=now-dt.timedelta(days=60);q=urllib.parse.urlencode({'collections':'sentinel-1-rtc','bbox':','.join(map(str,BBOX)),'datetime':start.isoformat().replace('+00:00','Z')+'/'+now.isoformat().replace('+00:00','Z'),'limit':100});return json.load(urllib.request.urlopen(STAC+'?'+q,timeout=60))['features']
def atom_json(path,data):
    t=path.with_suffix('.tmp');t.write_text(json.dumps(data,indent=2));os.replace(t,path)
def classify(model,threshold,name):
    with rasterio.open(D/f'{name}_vv.tif') as ds:a=ds.read(1);prof=ds.profile
    with rasterio.open(D/f'{name}_vh.tif') as ds:b=ds.read(1)
    valid=np.isfinite(a)&np.isfinite(b);pred=np.full(a.shape,255,'uint8')
    for i in range(0,len(a),256):
        lo=max(0,i-4);hi=min(len(a),i+260);f=features(a[lo:hi],b[lo:hi])[i-lo:min(i+256,len(a))-lo];m=valid[i:i+256];pred[i:i+256][m]=(model.predict_proba(f[m])[:,1]>=threshold).astype('uint8')
    return pred,prof
if __name__=='__main__':
 pre,post=choose_pair(stac());p=pre['properties'];q=post['properties'];print('Matched',pre['id'],post['id'],flush=True)
 current=A/'recent.json'
 if current.exists() and json.loads(current.read_text()).get('post_id')==post['id']:
    print('UNCHANGED; no reprocessing',flush=True);raise SystemExit(0)
 key=post['id'];fetch_event.D=D
 # Isolate temporary pair, avoid reusing earlier date raster files.
 prev=D/'pair.json';ids=[pre['id'],post['id']]
 if not prev.exists() or json.loads(prev.read_text())!=ids:
    for f in D.glob('*.tif'):f.unlink()
    atom_json(prev,ids)
 tasks=[(name,b,item) for name,item in [('pre',pre),('post',post)] for b in ('vv','vh')]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch_event.fetch,tasks))
 model=joblib.load(O/'water_rf.joblib');model.n_jobs=6;threshold=json.loads((O/'thresholds.json').read_text())['threshold'];a,prof=classify(model,threshold,'pre');b,_=classify(model,threshold,'post');valid=(a!=255)&(b!=255);frac=float(valid.mean())
 if frac<.95:raise ValueError(f'Insufficient comparable valid pixel coverage: {frac:.3f}')
 gain=valid&(a==0)&(b==1);labs,n=label(gain);counts=np.bincount(labs.ravel());gain&=counts[labs]>=9;mask=np.where(valid,gain.astype('uint8'),255).astype('uint8');prof.update(dtype='uint8',nodata=255)
 outfile=O/'recent_gain.tif';tmp=O/'recent_gain.tmp.tif'
 with rasterio.open(tmp,'w',**prof) as dst:dst.write(mask,1)
 os.replace(tmp,outfile)
 with rasterio.open(outfile) as ds:
    t,w,h=calculate_default_transform(ds.crs,'EPSG:3857',ds.width,ds.height,*ds.bounds,resolution=15);out=np.full((h,w),255,'uint8');reproject(ds.read(1),out,src_transform=ds.transform,src_crs=ds.crs,dst_transform=t,dst_crs='EPSG:3857',src_nodata=255,dst_nodata=255,resampling=Resampling.max);rgba=np.zeros((h,w,4),'uint8');rgba[out==1]=[219,128,35,210];bb=rasterio.transform.array_bounds(h,w,t);left,bottom,right,top=transform_bounds('EPSG:3857','EPSG:4326',*bb)
 # Version filename avoids stale browser cache and half-replaced manifest.
 fname='recent_'+q['datetime'][:10]+'.png';tmp=A/(fname+'.tmp');Image.fromarray(rgba).save(tmp,format='PNG',optimize=True);os.replace(tmp,A/fname)
 result={'processed_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'pre_id':pre['id'],'post_id':post['id'],'pre_time':p['datetime'],'post_time':q['datetime'],'relative_orbit':q['sat:relative_orbit'],'valid_fraction':frac,'gain_km2':float(gain.sum()/10000),'bounds':[[bottom,left],[top,right]],'image':fname,'label':'Experimental recent water gain (not confirmed flood extent)'};atom_json(current,result);print(result,flush=True)
