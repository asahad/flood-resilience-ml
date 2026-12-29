"""Extract directed drivable OSM segments in a buffered northwest WA routing region.
Excludes private/no-access, tracks, ferries, service driveways, pedestrian paths.
Current OSM network is used as a scenario, not reconstruction of 2025 conditions.
"""
import osmium, numpy as np, re, json
from pathlib import Path
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/'data'
BBOX=(-123.2,48.15,-121.5,49.01)
SPEED={'motorway':65,'motorway_link':35,'trunk':55,'trunk_link':35,'primary':45,'primary_link':30,'secondary':35,'secondary_link':25,'tertiary':30,'tertiary_link':25,'unclassified':25,'residential':25,'living_street':10,'service':15}
def mph(s,default):
    m=re.fullmatch(r'([0-9.]+)\s*(mph|km/h|kph)?',s or '')
    if not m:return default
    v=float(m[1]);return max(5,min(85,v if m[2]=='mph' else v/1.609344))
class Roads(osmium.SimpleHandler):
    def __init__(self):super().__init__();self.coord={};self.edges=[]
    def way(self,w):
        t=w.tags;h=t.get('highway');
        if h not in SPEED or t.get('motor_vehicle',t.get('vehicle',t.get('access',''))) in ['no','private'] or t.get('service') in ['driveway','parking_aisle']:return
        bridge=t.get('bridge','no') not in ['no','false','0'];direc=t.get('oneway','yes' if h=='motorway' or t.get('junction')=='roundabout' else 'no');s=mph(t.get('maxspeed'),SPEED[h]);
        nodes=list(w.nodes)
        for a,b in zip(nodes,nodes[1:]):
            if not a.location.valid() or not b.location.valid():continue
            x,y=a.lon,a.lat;xx,yy=b.lon,b.lat
            if not all([BBOX[0]<=x<=BBOX[2],BBOX[1]<=y<=BBOX[3],BBOX[0]<=xx<=BBOX[2],BBOX[1]<=yy<=BBOX[3]]):continue
            if a.ref==b.ref:continue
            self.coord[a.ref]=(x,y);self.coord[b.ref]=(xx,yy);self.edges.append((a.ref,b.ref,mph(t.get('maxspeed:forward'),s),mph(t.get('maxspeed:backward'),s),int(bridge),1 if direc in ['yes','1','true'] else -1 if direc=='-1' else 0,w.id))
if __name__=='__main__':
    r=Roads();r.apply_file(str(D/'washington.osm.pbf'),locations=True,idx='flex_mem');ids=np.array(sorted(r.coord));xy=np.asarray([r.coord[int(i)] for i in ids]);p=Transformer.from_crs(4326,32610,always_xy=True);ux,uy=p.transform(*xy.T);utm=np.column_stack([ux,uy]);edges=np.asarray(r.edges);a=np.searchsorted(ids,edges[:,0]);b=np.searchsorted(ids,edges[:,1]);length=np.linalg.norm(utm[a]-utm[b],axis=1);keep=length>0.01
    np.savez_compressed(D/'roads.npz',coords=xy,utm=utm,a=a[keep],b=b[keep],length=length[keep],fwd=edges[keep,2],rev=edges[keep,3],bridge=edges[keep,4].astype(bool),oneway=edges[keep,5],way=edges[keep,6].astype('int64'))
    print('nodes',len(ids),'segments',keep.sum(),flush=True)
