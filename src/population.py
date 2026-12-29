"""Extract Whatcom and Skagit populated Census block internal points; run with GDAL Python bindings."""
from osgeo import ogr
from pathlib import Path
import zipfile,csv
D=Path(__file__).resolve().parents[1]/'data';p=D/'blocks';p.mkdir(exist_ok=True)
with zipfile.ZipFile(D/'wa_blocks.zip') as z:z.extractall(p)
s=ogr.Open(str(p/'tl_2025_53_tabblock20.shp'));l=s.GetLayer();l.SetAttributeFilter("POP20 > 0 AND COUNTYFP20 IN ('073','057')")
with (D/'population.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['geoid','lon','lat','pop'])
 for x in l:
  a,b=float(x['INTPTLON20']),float(x['INTPTLAT20'])
  if -123.2<=a<=-121.5 and 48.15<=b<=49.01:w.writerow([x['GEOID20'],a,b,x['POP20']])
