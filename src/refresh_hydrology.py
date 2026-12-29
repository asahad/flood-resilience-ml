"""Refresh official USGS observations and NOAA NWPS forecasts with fail-safe cached snapshots."""
from pathlib import Path
import urllib.request,urllib.parse,json,datetime as dt,concurrent.futures,os
R=Path(__file__).resolve().parents[1];A=R/'app'/'data';A.mkdir(exist_ok=True,parents=True)
BBOX='-123.2,48.15,-121.5,49.0';AREA='-122.60,48.72,-122.23,49.0';NWPS='https://api.water.noaa.gov/nwps/v1/gauges/'
NOAA_DOMAIN='https://maps.water.noaa.gov/server/rest/services/reference/static_public_fim_domain/MapServer/0/query';NOAA_FIM='https://maps.water.noaa.gov/server/rest/services/rfc/rfc_based_5day_max_inundation_extent/FeatureServer/0/query'
def get(u,q=None):
    if q:u+='?'+urllib.parse.urlencode(q)
    return json.load(urllib.request.urlopen(u,timeout=35))
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat()
def save(path,x):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(x,separators=(',',':')));os.replace(tmp,path)
def gauges():
    data=get('https://api.waterdata.usgs.gov/ogcapi/v0/collections/latest-continuous/items',{'bbox':BBOX,'parameter_code':'00065','f':'json','limit':1000});assert data['type']=='FeatureCollection';data['retrieved_utc']=stamp();save(A/'gauges.json',data);print('USGS',len(data['features']),flush=True)
def forecasts():
    q={'where':'1=1','geometry':AREA,'geometryType':'esriGeometryEnvelope','inSR':4326,'f':'json','returnCountOnly':'true'}
    domain=get(NOAA_DOMAIN,q);assert 'count' in domain,domain
    stations=[]
    for id in ('NKSW1','NRKW1','NREW1'):
        m=get(NWPS+id);s=get(NWPS+id+'/stageflow');now=dt.datetime.now(dt.timezone.utc);obs=s.get('observed',{});fc=s.get('forecast',{});assert m['lid']==id
        def clean(points,after):
            return [{'time':p['validTime'],'value':p['primary']} for p in points if isinstance(p.get('primary'),(int,float)) and p['primary']>-9000 and dt.datetime.fromisoformat(p['validTime'].replace('Z','+00:00'))>=after]
        o=clean(obs.get('data',[]),now-dt.timedelta(days=3));f=clean(fc.get('data',[]),now-dt.timedelta(hours=12));thresholds={k:v['stage'] for k,v in m.get('flood',{}).get('categories',{}).items() if v.get('stage',-9999)>-9000};stations.append({'id':id,'name':m['name'],'lon':m['longitude'],'lat':m['latitude'],'units':fc.get('primaryUnits') or obs.get('primaryUnits'),'issued_time':fc.get('issuedTime'),'thresholds':thresholds,'observations':o,'forecast':f,'status':m.get('status',{}),'site_inundation_enabled':m.get('inundation',{}).get('enabled',False)});print(id,m['name'],'forecast points',len(f),'minor stage',thresholds.get('minor'),flush=True)
    response={'retrieved_utc':stamp(),'stations':stations,'fim_domain_intersects':bool(domain['count']),'fim_domain_count':domain['count'],'area':AREA,'message':'No public NOAA FIM domain intersection; river stage cannot be converted into inundation or road impacts here.' if not domain['count'] else 'NOAA experimental forecast inundation available where returned; not verified flood extent.'}
    # Only claim spatial forecast where coverage is actually confirmed. If service returns empty,
    # there are no returned predicted polygons, not proof of safety. Check pagination.
    if domain['count']:
        p=get(NOAA_FIM,{'where':'1=1','geometry':AREA,'geometryType':'esriGeometryEnvelope','inSR':4326,'outSR':4326,'outFields':'*','f':'geojson','returnGeometry':'true','resultRecordCount':1000});assert p['type']=='FeatureCollection';response['forecast_polygon_count']=len(p['features']);response['forecast_polygons_truncated']=bool(p.get('exceededTransferLimit'));save(A/'noaa_fim.geojson',p)
    save(A/'noaa_forecast.json',response)
if __name__=='__main__':
    errors=[]
    for fn in (gauges,forecasts):
        try:fn()
        except Exception as e:errors.append(str(e));print(fn.__name__,'failed; prior snapshot retained:',str(e),flush=True)
    if errors:raise SystemExit(1)
