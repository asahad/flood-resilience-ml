"""Fetch fixed event manifests and remaining public inputs. Current OSM snapshot varies over time."""
import json,urllib.request,urllib.parse, shutil, concurrent.futures
from pathlib import Path
R=Path(__file__).resolve().parents[1];D=R/'data';D.mkdir(exist_ok=True)
for p in (R/'manifests').glob('*.json'):shutil.copy2(p,D/p.name)
BASE='https://api.waterdata.usgs.gov/ogcapi/v0/collections/'
def query(ep,q):return BASE+ep+'/items?'+urllib.parse.urlencode(q)
urls={'washington.osm.pbf':'https://download.geofabrik.de/north-america/us/washington-latest.osm.pbf','wa_blocks.zip':'https://www2.census.gov/geo/tiger/TIGER2025/TABBLOCK20/tl_2025_53_tabblock20.zip','gauges.json':query('latest-continuous',{'bbox':'-123.2,46.6,-121.4,49.0','parameter_code':'00065','f':'json','limit':1000}),'history.json':query('daily',{'monitoring_location_id':'USGS-12213100','parameter_code':'00065','statistic_id':'00003','datetime':'2025-11-25/2025-12-20','limit':100,'f':'json'}),'gauge_names.json':query('monitoring-locations',{'bbox':'-123.2,48.15,-121.5,49.0','limit':1000,'f':'json'})}
item=json.load(urllib.request.urlopen('https://www.arcgis.com/sharing/rest/content/items/626cb2ca35c64ea1a2ac502c573e3ec9?f=json',timeout=30));u=item['url'].rstrip('/');u=u if u.endswith('/0') else u+'/0';urls['hospitals.geojson']=u+'/query?'+urllib.parse.urlencode({'f':'geojson','where':'1=1','outFields':'*','outSR':'4326'})
def dl(kv):
 n,u=kv;p=D/n
 if p.exists():return
 tmp=p.with_suffix('.part')
 with urllib.request.urlopen(u,timeout=120) as req, tmp.open('wb') as fh:shutil.copyfileobj(req,fh)
 tmp.replace(p);print(n,p.stat().st_size,flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(dl,urls.items()))
