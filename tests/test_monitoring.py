import sys, unittest,json
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
from refresh_satellite import choose_pair,BBOX
from shapely.geometry import mapping,box
class TestMonitoring(unittest.TestCase):
 def scene(self,id,date,orbit,platform='sentinel-1c',coverage=None):
  return {'id':id,'geometry':mapping(box(*(coverage or BBOX))),'properties':{'datetime':date,'sat:relative_orbit':orbit,'sat:orbit_state':'descending','platform':platform},'assets':{'vv':{},'vh':{}}}
 def test_same_platform_orbit_coverage_only(self):
  old=self.scene('old','2026-12-12T02:00Z',137);new=self.scene('new','2026-12-24T02:00Z',137);wrong=self.scene('wrong','2026-12-25T02:00Z',13);partial=self.scene('partial','2026-12-26T02:00Z',137,coverage=(-122.5,48.8,-122.4,48.9));other=self.scene('other','2026-12-27T02:00Z',137,'sentinel-1d');a,b=choose_pair([old,new,wrong,partial,other]);self.assertEqual((a['id'],b['id']),('old','new'))
 def test_no_pair(self):
  with self.assertRaises(ValueError):choose_pair([self.scene('single','2026-12-24T02:00Z',137)])
 def test_report_snapshot(self):
  d=json.loads((R/'app/data/recent.json').read_text());self.assertGreaterEqual(d['valid_fraction'],.95);self.assertTrue((R/'app/data'/d['image']).exists());self.assertLess(d['pre_time'],d['post_time']);f=json.loads((R/'app/data/noaa_forecast.json').read_text());ids={s['id'] for s in f['stations']};self.assertEqual(ids,{'NKSW1','NRKW1','NREW1'});self.assertEqual(bool(f['fim_domain_count']),f['fim_domain_intersects']);self.assertGreater(next(s for s in f['stations'] if s['id']=='NKSW1')['thresholds']['minor'],0)
if __name__=='__main__':unittest.main()
