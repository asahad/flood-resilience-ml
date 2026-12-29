"""Positive-only named-road event spot checks from dated published reports.
Not a complete closure log; no verified open-road labels. No precision or recall claimed.
"""
import json, re, csv
from pathlib import Path
import numpy as np,osmium,rasterio
from shapely.geometry import LineString,Point,box,shape,mapping
from shapely.ops import unary_union,nearest_points,transform
from pyproj import Transformer
R=Path(__file__).resolve().parents[1];D=R/'data';A=R/'app'/'data'
NEWS='https://whatcom-news.com/wednesday-whatcom-county-road-closures-announced_233296/'
COUNTY='https://www.whatcomcounty.us/m/newsflash/home/detail/5266'
PHOTO='https://www.whatcomcounty.us/m/newsflash/home/detail/5264'
# Dated, named intersections only; label advisory vs closure vs observed water correctly.
# The article reports 12:30 PST Dec 10, roughly 18.5 h after the RTC observation.
CASES=[('Barrett Road','Paradise Road','water advisory','2025-12-10 12:30 PST',NEWS),('Lampman Road','South Church Road','water advisory','2025-12-10 12:30 PST',NEWS),('Douglas Road','Olson Road','water advisory','2025-12-10 12:30 PST',NEWS),('West Smith Road','Northwest Drive','water advisory','2025-12-10 12:30 PST',NEWS),('Kelly Road','Yellow Brick Road','water advisory','2025-12-10 12:30 PST',NEWS),('Deeter Road','Kale Street','water advisory','2025-12-10 12:30 PST',NEWS),('Flynn Road','River Road','water advisory','2025-12-10 12:30 PST',NEWS),('Iowa Street','Moore Street','I-5 ramp closure vicinity','2025-12-10 around 13:00 PST',NEWS),('Iowa Street','Lincoln Street','water advisory','2025-12-10 around 11:40 PST',NEWS),('Badger Road','Van Buren Road','water over road; Sumas crossing closed','2025-12-11 report',COUNTY),('Emerson Road','Main Street','county photo location; flood impact','2025-12-10 around 10:00 PST',PHOTO)]
CORRIDORS=[('Polinder Road','Hannegan Road','Bylsma Road','reported closure','2025-12-10 12:30 PST',NEWS),('Dewey Road','East Bakerview Road','Van Wyck Road','reported closure','2025-12-10 12:30 PST',NEWS),('Marine Drive','Lummi Shore Road','Rural Avenue','reported closure','2025-12-10 12:30 PST',NEWS)]
def norm(s):
 s=s.lower();s=re.sub(r'\b(rd)\b','road',s);s=re.sub(r'\b(st)\b','street',s);s=re.sub(r'\b(dr)\b','drive',s);s=re.sub(r'\b(w)\b','west',s);s=re.sub(r'\b(e)\b','east',s);s=re.sub(r'\b(s)\b','south',s);s=re.sub(r'\b(n)\b','north',s);return re.sub(r'[^a-z0-9 ]','',s).strip()
def match(s,t):
 s,t=norm(s),norm(t)
 # Badger and Main have east/west sections; exact intersection with other named road resolves location.
 return s==t or (t in ['badger road','main street'] and s in ['east '+t,'west '+t])
roadnames=sorted({x for c in CASES for x in c[:2]}|{x for c in CORRIDORS for x in c[:3]});p=Transformer.from_crs(4326,32610,always_xy=True).transform;unproj=Transformer.from_crs(32610,4326,always_xy=True).transform
LOOKUP={norm(name):name for name in roadnames}
for t in ['badger road','main street']:
 for side in ['east','west']:LOOKUP[side+' '+t]=LOOKUP[t]
class Named(osmium.SimpleHandler):
 def __init__(self,way_ids): super().__init__();self.way_ids=way_ids;self.ids={n:[] for n in roadnames}
 def way(self,w):
  if w.id not in self.way_ids:return
  name=LOOKUP.get(norm(w.tags.get('name','')))
  if name:self.ids[name].append(w.id)
def point_for(a,b,roads):
 if roads[a].is_empty or roads[b].is_empty:return None,'missing named road'
 ga,gb=roads[a],roads[b];x,y=nearest_points(ga,gb)
 if x.distance(y)>25:return None,f'nearest names separated by {x.distance(y):.1f} m'
 return Point((x.x+y.x)/2,(x.y+y.y)/2),None
if __name__=='__main__':
 r=np.load(D/'roads.npz');way=r['way'];utm=r['utm'];a,b=r['a'],r['b'];n=Named(set(way.tolist()));n.apply_file(str(D/'washington.osm.pbf'),locations=False);roads={k:unary_union([LineString([utm[a[i]],utm[b[i]]]) for i in np.flatnonzero(np.isin(way,v))]) for k,v in n.ids.items()};print({k:len(v) for k,v in n.ids.items()},flush=True)
 exposed={}
 for key in ('nasa','ml'):
  data=json.loads((R/'results'/key/'exposed_roads.geojson').read_text());exposed[key]=unary_union([transform(p,shape(f['geometry'])) for f in data['features']])
 maskdomain=transform(p,box(-122.60,48.72,-122.23,49.0));rows=[];features=[]
 def add(label,kind,when,url,g,err):
  info={'name':label,'reported_status':kind,'report_time':when,'source':url,'location_method':'OSM shared-road intersection or named corridor clip','location_issue':err}
  if g is not None:
   geo=transform(unproj,g);inside=maskdomain.intersects(g);info['in_study_area']=inside
   if inside:
    for key,e in exposed.items():
     d=float(g.distance(e));info[key+'_distance_m']=round(d,1);info[key+'_near_100m']=d<=100;info[key+'_near_250m']=d<=250
   features.append({'type':'Feature','geometry':mapping(geo),'properties':info})
  else:info['in_study_area']=False
  rows.append(info)
 for a,b,status,when,url in CASES:
  g,err=point_for(a,b,roads);add(f'{a} / {b}',status,when,url,g,err)
 for a,b,c,status,when,url in CORRIDORS:
  start,e1=point_for(a,b,roads);end,e2=point_for(a,c,roads)
  if start is None or end is None:g=None;err=e1 or e2
  else:
   # Clip named road to bounding rectangle of two intersections plus 25m tolerance;
   # may include extra portions on bends; label approximate corridor, not closure geometry.
   g=roads[a].intersection(box(min(start.x,end.x)-25,min(start.y,end.y)-25,max(start.x,end.x)+25,max(start.y,end.y)+25));err='approximate corridor between named intersections';
  add(f'{a}: {b} to {c}',status,when,url,g,err)
 included=[r for r in rows if r['in_study_area']];summary={'sample_count':len(rows),'located_in_study_area':len(included),'nasa_within_100m':sum(r['nasa_near_100m'] for r in included),'ml_within_100m':sum(r['ml_near_100m'] for r in included),'nasa_within_250m':sum(r['nasa_near_250m'] for r in included),'ml_within_250m':sum(r['ml_near_250m'] for r in included),'notes':'Positive-only convenience sample: dated closure, advisory, or flood photo reports. Named corridors approximated from current OSM. Model image timestamp 2025-12-10 02:01 UTC (Dec 9 18:01 PST); reported impacts are later Dec 10-11, not synchronized. No verified absence data and no exhaustive inventory; proximity is exploratory, not recall or precision. NASA map date shown as Dec 10 6PM PST; may not be exactly coincident with model acquisition. No route status inferred from absence.','records':rows}
 (A/'closure_validation.json').write_text(json.dumps(summary,indent=2));(A/'closure_evidence.geojson').write_text(json.dumps({'type':'FeatureCollection','features':features}));print(summary,flush=True)
