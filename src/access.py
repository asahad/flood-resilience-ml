"""Scenario road disruption; population-weighted nearest acute hospital access."""
from pathlib import Path
import json,csv,numpy as np,rasterio
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/'data'; O=ROOT/'results'; O.mkdir(exist_ok=True)
BBOX=(-122.60,48.72,-122.23,49.00)

def graph(a,b,w,n):
    # Deduplicate parallel edges by minimum weight, not sparse sum.
    key=a.astype('int64')*n+b; idx=np.argsort(key); ks=key[idx]; starts=np.r_[0,np.flatnonzero(np.diff(ks))+1]; ws=np.minimum.reduceat(w[idx],starts); k=ks[starts];return coo_matrix((ws,(k//n,k%n)),shape=(n,n)).tocsr()

def exposure(utm,a,b,path):
    with rasterio.open(path) as ds:
        mask=ds.read(1); T=~ds.transform; res=abs(ds.transform.a)
    # Sample at <= half-pixel intervals; cap by segment lengths, never just midpoint.
    aa=utm[a];bb=utm[b]; l=np.linalg.norm(bb-aa,axis=1); n=np.maximum(1,np.ceil(l/(res/2)).astype(int)); out=np.zeros(len(a),bool); valid=np.zeros(len(a),bool)
    for k in range(n.max()+1):
        ids=np.flatnonzero(n>=k);p=aa[ids]+(bb[ids]-aa[ids])*(k/n[ids])[:,None]; col,row=T*(p[:,0],p[:,1]);col=np.floor(col).astype(int);row=np.floor(row).astype(int);inside=(row>=0)&(col>=0)&(row<mask.shape[0])&(col<mask.shape[1]);ids=ids[inside];v=mask[row[inside],col[inside]];out[ids]|=v==1;valid[ids]|=v!=255
    return out,valid

def point(coords,properties):return {'type':'Feature','geometry':{'type':'Point','coordinates':list(map(float,coords))},'properties':properties}
def save_geo(name,features): (O/name).write_text(json.dumps({'type':'FeatureCollection','features':features},separators=(',',':')))

def main(path):
    r=np.load(D/'roads.npz');ll=r['coords'];utm=r['utm'];a,b=r['a'],r['b'];n=len(ll);length=r['length'];fw=length/(r['fwd']*.44704)/60;rv=length/(r['rev']*.44704)/60;one=r['oneway'];bridge=r['bridge'];way=r['way'];tree=cKDTree(utm);p=Transformer.from_crs(4326,32610,always_xy=True)
    hn=[];hosp=[]
    for h in json.loads((D/'hospitals.geojson').read_text())['features']:
        if h['properties'].get('ACUTE')!='Yes':continue
        x,y=h['geometry']['coordinates'][:2];dist,node=tree.query(p.transform(x,y));
        if dist>1500:continue
        hn.append(node); hosp.append(point([x,y],{'name':h['properties']['NAME'],'snap_m':round(dist,1)}))
    assert hn, 'No acute care hospitals snapped';save_geo('hospitals.geojson',hosp)
    pop=[v for v in csv.DictReader((D/'population.csv').open()) if BBOX[0]<=float(v['lon'])<=BBOX[2] and BBOX[1]<=float(v['lat'])<=BBOX[3]];xy=np.array([[float(v['lon']),float(v['lat'])] for v in pop]);weights=np.array([int(v['pop']) for v in pop]);x,y=p.transform(*xy.T);dist,idx=tree.query(np.column_stack([x,y]));connect=dist/(15*.44704)/60
    exp,valid=exposure(utm,a,b,path); exposed=exp&~bridge; print('segments',len(a),'exposed nonbridge',sum(exposed),'bridges intersect',sum(exp&bridge),'hospitals',len(hn),'blocks',len(pop),'population',sum(weights),flush=True)
    def route(block):
        # Reverse directional graph so one multi-source Dijkstra finds travel TO any hospital.
        f=(one!=-1)&~block;v=(one!=1)&~block
        g=graph(np.r_[b[f],a[v]],np.r_[a[f],b[v]],np.r_[fw[f],rv[v]],n)
        d=dijkstra(g,directed=True,indices=np.unique(hn),min_only=True)[idx]+connect;d[dist>1500]=np.inf;return d
    base=route(np.zeros(len(a),bool));normal=route(exposed);worst=route(exp);observed=np.isfinite(base)
    def summarize(d):
        delay=np.zeros_like(d);both=np.isfinite(d)&observed;delay[both]=d[both]-base[both]
        return {'within_15':int(weights[d<=15].sum()),'within_30':int(weights[d<=30].sum()),'within_60':int(weights[d<=60].sum()),'new_unreachable':int(weights[observed&~np.isfinite(d)].sum()),'delay_5min':int(weights[both&(delay>=5)].sum()),'unresolved':int(weights[~np.isfinite(d)].sum()),'mean_delay_min_connected':float(np.average(delay[both],weights=weights[both])) if both.any() else None}
    result={'study_bbox':BBOX,'model_source':str(path.name),'population_2020':int(weights.sum()),'blocks':len(pop),'acute_hospital_destinations':len(hn),'road_segments':len(a),'exposed_nonbridge_segments':int(exposed.sum()),'exposed_bridge_segments':int((exp&bridge).sum()),'baseline':summarize(base),'scenario_nonbridge':summarize(normal),'scenario_all':summarize(worst),'restoration_options':[]}
    # Compare up to 12 most exposed OSM ways (by exposed length): illustrative candidate ranking, not optimum.
    ws,inv=np.unique(way[exposed],return_inverse=True);score=np.bincount(inv,weights=length[exposed]);top=ws[np.argsort(score)[-12:][::-1]]
    for w in top:
        d=route(exposed&(way!=w));both=np.isfinite(d)&np.isfinite(normal);benefit=np.sum(weights[both]*np.maximum(0,normal[both]-d[both])); restored=int(weights[~np.isfinite(normal)&np.isfinite(d)].sum());result['restoration_options'].append({'osm_way_id':int(w),'restored_residents':restored,'resident_minutes_saved':float(benefit),'exposed_km':float(length[exposed&(way==w)].sum()/1000)})
    result['restoration_options'].sort(key=lambda s:(s['restored_residents'],s['resident_minutes_saved']),reverse=True)
    (O/'access_metrics.json').write_text(json.dumps(result,indent=2));print(result,flush=True)
    features=[]
    for i,v in enumerate(pop):features.append(point(xy[i],{'geoid':v['geoid'],'population':int(weights[i]),'baseline_min':round(float(base[i]),2) if np.isfinite(base[i]) else None,'scenario_min':round(float(normal[i]),2) if np.isfinite(normal[i]) else None,'all_min':round(float(worst[i]),2) if np.isfinite(worst[i]) else None}))
    save_geo('population.geojson',features)
    f=[]
    for i in np.flatnonzero(exp):f.append({'type':'Feature','geometry':{'type':'LineString','coordinates':[ll[a[i]].tolist(),ll[b[i]].tolist()]},'properties':{'bridge':bool(bridge[i]),'way':int(way[i]),'length_m':round(float(length[i]),1)}})
    save_geo('exposed_roads.geojson',f)
if __name__=='__main__':
    import sys
    main(Path(sys.argv[1]))
