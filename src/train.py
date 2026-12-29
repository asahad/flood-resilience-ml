"""Event-disjoint water segmentation with threshold baseline and RF spatial features.
Sen1Floods11 hand-labelled target is WATER, not flood-only; flood gain requires pre-event water comparison.
"""
from pathlib import Path
import csv, json, numpy as np, rasterio, joblib
from scipy.ndimage import uniform_filter
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/'data'; O=ROOT/'results';O.mkdir(exist_ok=True)
RNG=np.random.default_rng(42)
def features(vv,vh):
    vv=np.clip(np.nan_to_num(vv,nan=-40),-40,5); vh=np.clip(np.nan_to_num(vh,nan=-45),-45,5)
    f=[vv,vh,vv-vh]
    for x in (vv,vh):
        for w in (3,9):
            mu=uniform_filter(x,size=w); f.extend([mu,np.sqrt(np.maximum(0,uniform_filter(x*x,size=w)-mu*mu))])
    return np.stack(f,axis=-1).astype('float32')
def inputs(row):
    with rasterio.open(D/'S1Hand'/row[0]) as s: x=s.read(); valid=np.all(np.isfinite(x)&(x>-100)&(x<50),axis=0)
    with rasterio.open(D/'LabelHand'/row[1]) as s: y=s.read(1)
    valid&=np.isin(y,[0,1]); return x,y,valid
def event(row):return row[0].split('_')[0]
def split_rows():
    rows=[]
    for s in ['train','valid','test','bolivia']:
        p=D/f'{s}.csv'
        if not p.exists():p=ROOT/'manifests'/f'{s}.csv'
        with p.open() as fh: rows.extend(list(csv.reader(fh)))
    # Entire countries/events are held out; official split is not event-disjoint.
    seen=set(); rows=[r for r in rows if not (r[0] in seen or seen.add(r[0]))]
    return ([r for r in rows if event(r) not in ['USA','Bolivia','Spain']], [r for r in rows if event(r)=='Spain'], [r for r in rows if event(r) in ['USA','Bolivia']])
def sample(rs,cap=1200):
    xx=[]; yy=[]
    for r in rs:
        x,y,m=inputs(r); idx=np.flatnonzero(m)
        if not len(idx):continue
        # Uniform sampling, no sampling of final test labels for model selection.
        idx=RNG.choice(idx,min(cap,len(idx)),replace=False)
        xx.append(features(*x).reshape(-1,11)[idx]); yy.append(y.ravel()[idx])
    return np.concatenate(xx),np.concatenate(yy)
def metrics(cm):
    tn,fp,fn,tp=map(int,cm.ravel());return dict(tn=tn,fp=fp,fn=fn,tp=tp,iou=tp/max(1,tp+fp+fn),precision=tp/max(1,tp+fp),recall=tp/max(1,tp+fn),f1=2*tp/max(1,2*tp+fp+fn))
if __name__=='__main__':
    fit,val,test=split_rows()
    print('chips fit/validation/test',len(fit),len(val),len(test),flush=True)
    X,y=sample(fit);print('fit sampled',X.shape,'water fraction',np.mean(y),flush=True)
    model=RandomForestClassifier(n_estimators=48,max_depth=15,min_samples_leaf=8,n_jobs=6,random_state=42,class_weight='balanced_subsample');model.fit(X,y);joblib.dump(model,O/'water_rf.joblib',compress=3)
    Xv,yv=sample(val,3500); p=model.predict_proba(Xv)[:,1];
    thr=max(np.arange(.20,.91,.05),key=lambda t:metrics(confusion_matrix(yv,p>=t,labels=[0,1]))['iou']);base=max(np.arange(-28,-9,.5),key=lambda t:metrics(confusion_matrix(yv,Xv[:,1]<t,labels=[0,1]))['iou']);print('validation thresholds',thr,base,flush=True)
    (O/'thresholds.json').write_text(json.dumps({'threshold':float(thr),'vh_baseline_db':float(base)}))
    result={'target':'surface water', 'fit_events':sorted(set(map(event,fit))),'validation_event':'Spain','test_events':{},'threshold':float(thr),'vh_baseline_db':float(base),'fit_chips':len(fit),'validation_chips':len(val),'test_chips':len(test)}
    for e in ['USA','Bolivia']:
        sums=[np.zeros((2,2),dtype='int64') for _ in range(2)];count=0
        for r in test:
            if event(r)!=e:continue
            x,y,m=inputs(r); f=features(*x)[m]; p=np.concatenate([model.predict_proba(chunk)[:,1] for chunk in np.array_split(f,max(1,len(f)//30000+1))]);sums[0]+=confusion_matrix(y[m],p>=thr,labels=[0,1]);sums[1]+=confusion_matrix(y[m],f[:,1]<base,labels=[0,1]);count+=1
            if count%10==0: print(e,count,flush=True)
        result['test_events'][e]={'chips':count,'rf':metrics(sums[0]),'vh_threshold':metrics(sums[1])}; print(e,result['test_events'][e],flush=True)
        (O/'metrics.json').write_text(json.dumps(result,indent=2))
