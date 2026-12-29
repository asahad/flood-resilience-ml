import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from scipy.sparse.csgraph import dijkstra
from access import graph
from train import features,metrics,split_rows,event
class TestFlood(unittest.TestCase):
 def test_features(self):
  a=np.full((8,8),-12,dtype=float);b=np.full((8,8),-20,dtype=float);z=features(a,b);self.assertEqual(z.shape,(8,8,11));self.assertTrue(np.isfinite(z).all());self.assertTrue((z[:,:,2]==8).all())
 def test_metrics(self):
  m=metrics(np.array([[8,2],[3,7]]));self.assertAlmostEqual(m['iou'],7/12);self.assertAlmostEqual(m['recall'],.7)
 def test_parallel_edges_min(self):
  g=graph(np.array([0,0,1]),np.array([1,1,2]),np.array([20.,4.,5.]),3);self.assertEqual(g[0,1],4);self.assertEqual(dijkstra(g,indices=0)[2],9);self.assertTrue(np.isinf(dijkstra(g,indices=2)[0]))
 def test_event_disjoint(self):
  f,v,t=split_rows();groups=[{event(x) for x in a} for a in [f,v,t]];self.assertFalse(groups[0]&groups[1]);self.assertFalse(groups[0]&groups[2]);self.assertFalse(groups[1]&groups[2]);self.assertEqual(len(f)+len(v)+len(t),446)
if __name__=='__main__':unittest.main()
