#!/usr/bin/env python3
"""One operator cycle through the real API: Run A, Detect, Recommend, Ignore, guarded Apply, Verify, Run B, Compare.

    sudo python3 -B scripts/qa/operator_cycle.py --out /var/tmp/nhom18-qa --confirm-apply
"""
import json, sys, time
from vmapi import RELEASE, arguments, exp, http, net, op, release, run, testbed_at, utc, wait
out=arguments(__doc__).out; out.mkdir(parents=True)
log=[]
def step(name,ok,**d):
    log.append(dict(step=name,ok=bool(ok),utc=utc(),**d)); print('PASS' if ok else 'FAIL',name,json.dumps(d,ensure_ascii=False)[:230],flush=True)
step('testbed at A',True,job=testbed_at('A'))
c=json.loads((RELEASE/'workload/configs/matrix-base.json').read_text()); c['config_id']='demo-f8'; c['workload']['concurrency']=8; c['execution'].update(warmup_sec=10,duration_sec=15)
code,rec=http('/configs',c); rec=rec['config_record_id']
a=run(rec,'A'); step('run A, 8 flows',a['state']=='succeeded',job=a['job_id'])
_,al=http(f'/runs/{a["job_id"]}/alerts'); _,re=http(f'/runs/{a["job_id"]}/recommendations')
step('detect',{(x['link_name'],x['direction'],x['assessment']) for x in al['data']}=={('leaf1-spine1','rx','suspected_bottleneck'),('spine1-leaf2','rx','suspected_bottleneck')},alerts=[(x['link_name'],x['direction'],x['assessment'],round(x['utilization_pct'],1)) for x in al['data']])
step('recommend',[x['suggested_profile'] for x in re['data']]==['B'],reason=re['data'][0]['reason'] if re['data'] else None)
r=op('decisions',**exp(),profile='B',decision='ignore',confirmed=False); m=net(); step('Ignore keeps A',r['state']=='succeeded' and m['profile']=='A',job=r.get('job_id'),profile=m['profile'])
r=op('decisions',**exp(),profile='B',decision='apply',confirmed=False); m=net(); step('Apply without confirmation is refused',r.get('http')==422 and m['profile']=='A',http=r.get('http'),error=r.get('error'))
code,j=http('/runs',dict(exp(),config_record_id=rec,profile='A'))
time.sleep(6); r=op('decisions',**exp(),profile='B',decision='apply',confirmed=True); step('Apply during a run is refused',r.get('http')==409 and net()['profile']=='A',http=r.get('http'),error=r.get('error'))
http(f'/runs/{j["job_id"]}/cancel',{}); e=wait('runs',j); step('cancel cleans up',e['state']=='cancelled',job=j['job_id'],cleanup=e.get('cleanup'))
r=op('decisions',**exp(),profile='B',decision='apply',confirmed=True); step('Apply B with confirmation',r['state']=='succeeded' and net()['profile']=='B',job=r['job_id'])
r=op('verify',**exp()); o=r['result']['outcome']; step('Verify B',o['success'],pings=sum(p['success'] for p in o['pings']),job=r['job_id'])
b=run(rec,'B'); step('run B, same configuration',b['state']=='succeeded',job=b['job_id'])
_,al=http(f'/runs/{b["job_id"]}/alerts'); step('no alert on B',al['data']==[])
_,cmp=http('/compare',{'run_a_id':a['job_id'],'run_b_id':b['job_id']}); step('Compare',cmp.get('data_status')=='ready',application={k:{x:round(v[x],2) for x in('A','B','delta_pct')} for k,v in cmp['data']['application'].items()} if cmp.get('data') else cmp)
success=all(x['ok'] for x in log)
(out/'operator-cycle.json').write_text(json.dumps({'release':release(),'success':success,'steps':log},ensure_ascii=False,indent=1)+'\n')
sys.exit(0 if success else 1)
