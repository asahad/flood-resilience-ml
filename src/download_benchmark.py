"""Download official Sen1Floods11 v1.1 hand-labelled data and split manifests."""
from pathlib import Path
import csv, urllib.request, concurrent.futures, time
ROOT=Path(__file__).resolve().parents[1]/'data'; ROOT.mkdir(exist_ok=True)
BASE='https://storage.googleapis.com/sen1floods11/v1.1/'
def get(url,path):
    if path.exists() and path.stat().st_size: return
    for i in range(3):
        try:
            d=urllib.request.urlopen(url,timeout=90).read(); tmp=path.with_suffix('.part');tmp.write_bytes(d);tmp.replace(path);return
        except Exception:
            if i==2: raise
            time.sleep(i+1)
files=set()
for split in ('train','valid','test','bolivia'):
    p=ROOT/f'{split}.csv';get(BASE+f'splits/flood_handlabeled/flood_{split}_data.csv',p)
    for row in csv.reader(p.open()):
        for f,folder in zip(row,('S1Hand','LabelHand')): files.add((folder,f))
for folder,_ in files: (ROOT/folder).mkdir(exist_ok=True)
def one(t):
    folder,f=t;get(BASE+f'data/flood_events/HandLabeled/{folder}/{f}',ROOT/folder/f)
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    for i,_ in enumerate(pool.map(one,sorted(files)),1):
        if i%100==0 or i==len(files): print(f'{i}/{len(files)} files',flush=True)
