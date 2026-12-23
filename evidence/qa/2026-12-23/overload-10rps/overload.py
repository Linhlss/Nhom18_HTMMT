import csv, json, sys, shutil, collections
from pathlib import Path
sys.path.insert(0,'/home/ubuntu/Nhom18_HTMMT/scripts/qa')
import vmapi as v
out=Path('/var/tmp/nhom18-overload-10rps'); out.mkdir()
cfg=json.loads(Path('/home/ubuntu/Nhom18_HTMMT/workload/configs/example-benchmark-4flow.json').read_text())
cfg['config_id']='overload_10rps_f8'; cfg['description']='Phep thu qua tai: 8 luong x 10 yeu cau/s'; cfg['workload']['concurrency']=8
code,rec=v.http('/configs',cfg); assert code in(200,201),(code,rec)
res=[]
for rep,order in ((1,'AB'),(2,'BA'),(3,'AB')):
    for p in order:
        v.testbed_at(p); r=v.run(rec['config_record_id'],p); rid=r.get('job_id')
        d=Path('/var/lib/nhom18-worker/runs')/str(rid); f=next(iter(d.rglob('requests.csv')),None)
        c=collections.Counter()
        if f:
            shutil.copy(f,out/f'r{rep}-{p}-requests.csv')
            for row in csv.DictReader(open(f)): c[(row.get('phase'),row.get('status'))]+=1
        x=dict(rep=rep,profile=p,run_id=rid,state=r['state'],counts={str(k):n for k,n in c.items()},header=None if not f else open(f).readline().strip()[:300])
        res.append(x); print(json.dumps(x),flush=True)
(out/'report.json').write_text(json.dumps(dict(release=v.release(),boot=v.boot_id(),at=v.utc(),config=cfg,runs=res),indent=1))
