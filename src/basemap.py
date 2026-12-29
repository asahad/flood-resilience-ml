"""Create a light, offline map of the modeled OSM road network in the regional view."""
import numpy as np,json
from pathlib import Path
from PIL import Image,ImageDraw
from pyproj import Transformer
R=Path(__file__).resolve().parents[1];A=R/'app'/'data';r=np.load(R/'data'/'roads.npz');ll=r['coords'];a,b=r['a'],r['b'];bbox=(-122.65,48.65,-122.18,49.015);p=Transformer.from_crs(4326,3857,always_xy=True);xmin,ymin=p.transform(*bbox[:2]);xmax,ymax=p.transform(*bbox[2:]);w=1500;h=round(w*(ymax-ymin)/(xmax-xmin));x,y=p.transform(*ll.T);xy=np.column_stack([(x-xmin)/(xmax-xmin)*w,(ymax-y)/(ymax-ymin)*h]);im=Image.new('RGB',(w,h),'#f2f0e9');draw=ImageDraw.Draw(im)
inside=(ll[:,0]>=bbox[0])&(ll[:,0]<=bbox[2])&(ll[:,1]>=bbox[1])&(ll[:,1]<=bbox[3]);sel=inside[a]&inside[b]
for i in np.flatnonzero(sel):draw.line([tuple(xy[a[i]]),tuple(xy[b[i]])],fill='#c6c0b5',width=1)
for i in np.flatnonzero(sel&(r['fwd']>=45)):draw.line([tuple(xy[a[i]]),tuple(xy[b[i]])],fill='#a19b8f',width=2)
im.save(A/'roads_basemap.png',optimize=True);(A/'basemap.json').write_text(json.dumps({'bounds':[[bbox[1],bbox[0]],[bbox[3],bbox[2]]]})); print('offline road segments',int(sel.sum()),flush=True)
