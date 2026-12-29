"""Apply held-out model to a matched Washington Sentinel-1 pair, separate water gain from existing water."""
import numpy as np, json, rasterio, joblib,time
from scipy.ndimage import label
from rasterio.warp import reproject, Resampling
from pathlib import Path
from train import features
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/'data'; O=ROOT/'results'
model=joblib.load(O/'water_rf.joblib'); model.n_jobs=6
# Threshold was fixed on Spain before seeing USA/Bolivia or Washington.
M=json.loads((O/'thresholds.json').read_text()) if (O/'thresholds.json').exists() else json.loads((O/'metrics.json').read_text())
thr=M['threshold']
def run(tag):
    with rasterio.open(D/f'{tag}_vv.tif') as ds: a=ds.read(1);profile=ds.profile
    with rasterio.open(D/f'{tag}_vh.tif') as ds:b=ds.read(1)
    valid=np.isfinite(a)&np.isfinite(b); p=np.full(a.shape,np.nan,dtype='float32')
    for i in range(0,a.shape[0],256):
        lo=max(0,i-4);hi=min(a.shape[0],i+256+4);f=features(a[lo:hi],b[lo:hi])[i-lo:min(i+256,a.shape[0])-lo]; m=valid[i:i+256]; q=f[m]; p[i:i+256][m]=model.predict_proba(q)[:,1].astype('float32')
        print(tag,i,'/',a.shape[0],flush=True)
    with rasterio.open(O/f'{tag}_water_probability.tif','w',**profile) as ds:ds.write(p,1)
    return p,profile
pre,profile=run('pre');post,_=run('post'); valid=np.isfinite(pre)&np.isfinite(post);gain=valid&(post>=thr)&(pre<thr)
# Predeclared connected component noise filter: >=9 10m pixels (900 m²).
labels,n=label(gain);counts=np.bincount(labels.ravel());gain&=counts[labels]>=9
out=np.where(valid,gain.astype('uint8'),255).astype('uint8');profile.update(dtype='uint8',nodata=255)
with rasterio.open(O/'ml_gain.tif','w',**profile) as ds:ds.write(out,1)
with rasterio.open(D/'nasa_gain.tif') as ds:
    ref=ds.read(1);ref_profile=ds.profile;ml=np.zeros(ref.shape,dtype='uint8');reproject(out,ml,src_transform=profile['transform'],src_crs=profile['crs'],src_nodata=255,dst_transform=ds.transform,dst_crs=ds.crs,dst_nodata=255,resampling=Resampling.max)
    compare=(ref==1)&(ml!=255); hit=int(((ml==1)&compare).sum()); n=int(compare.sum()); result={'model_threshold':thr,'valid_10m_cells':int(valid.sum()),'model_gain_10m_cells':int(gain.sum()),'model_gain_km2':float(gain.sum()/10000),'nasa_positive_cells_comparable':n,'nasa_positive_cells_intersected':hit,'positive_map_overlap_fraction':hit/n if n else None,'note':'NASA rendered map transparent background is not verified negative. Overlap fraction only, not precision or IoU; different resolution and source algorithm.'};(O/'event_comparison.json').write_text(json.dumps(result,indent=2));print(result,flush=True)
