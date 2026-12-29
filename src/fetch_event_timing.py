"""Retrieve actual 15-minute USGS observations around historical radar acquisition."""
import json,urllib.parse,urllib.request,datetime as dt
from pathlib import Path
R=Path(__file__).resolve().parents[1];A=R/'app'/'data'
q=urllib.parse.urlencode({'monitoring_location_id':'USGS-12213100','parameter_code':'00065','datetime':'2025-12-08T00:00:00Z/2025-12-14T00:00:00Z','limit':1000,'f':'json'});u='https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items?'+q;url=u;pts=[]
while url:
 d=json.load(urllib.request.urlopen(url,timeout=45));pts.extend({'time':f['properties']['time'],'value':float(f['properties']['value'])} for f in d['features'] if f['properties']['value'] is not None);url=next((l['href'] for l in d.get('links',[]) if l['rel']=='next'),None)
pts.sort(key=lambda x:x['time']);at=dt.datetime.fromisoformat('2025-12-10T02:01:49+00:00');nearest=min(pts,key=lambda x:abs((dt.datetime.fromisoformat(x['time'])-at).total_seconds()));peak=max(pts,key=lambda x:x['value']);result={'station':'USGS-12213100','points':pts,'acquisition_utc':at.isoformat(),'nearest_to_acquisition':nearest,'peak_in_window':peak,'window':'December 8–14 UTC 2025','source':u,'retrieved_utc':dt.datetime.now(dt.timezone.utc).isoformat()};(A/'event_gauge_timing.json').write_text(json.dumps(result));print('points',len(pts),'near acquisition',nearest,'peak',peak)
