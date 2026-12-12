/* Contract fixtures for display logic; these values are not network measurements. */
const test=require('node:test'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const V=require('../ui/presentation.js');
const run=(profile='A',count=2)=>({job_id:'unit-run',kind:'run',state:'running',payload:{profile,expected_session_id:'unit-session',expected_network_config_hash:'unit-hash',config:{network:{clients:[{name:'c1'},{name:'c2'}],servers:[{name:'a1'},{name:'a2'}]},workload:{concurrency:count}}}});
const response=(rows)=>({data_status:'ready',data_source:'real',run_id:'unit-run',profile:'A',network_session_id:'unit-session',data:{link_metrics:rows}});
const row=(more={})=>({link_name:'leaf1-spine1',interface:'leaf1-eth2',window_start_utc:'2026-01-01T00:00:00Z',window_end_utc:'2026-01-01T00:00:01Z',window_s:1,value_status:'ok',tx_mbps:19.5,rx_mbps:.8,capacity_mbps:25,...more});
const liveState=()=>({conn:{status:'ready'},network:{available:true,session_id:'unit-session',config_hash:'unit-hash',profile:'A'},viewMode:'LIVE',streamStatus:'open',lastAlive:1000});

test('layout inventory matches the real topology model, including link ordering',()=>{
  const expected=JSON.parse(execFileSync('python3',['-c','import json;from topology.model import LINKS;print(json.dumps([a+"-"+b for a,b,*rest in LINKS]))'],{encoding:'utf8'}));
  assert.deepEqual(V.LINKS.map(x=>x.id),expected);assert.equal(V.canonical('l1-s1'),'leaf1-spine1');
});
test('numeric display distinguishes measured zero from missing/nonfinite/string values',()=>{
  assert.equal(V.format(0),'0');for(const value of [null,undefined,NaN,Infinity,'0',false])assert.equal(V.format(value),'—');
});
test('link focus isolates exactly that edge and both of its devices, including aliases',()=>{
  assert.deepEqual(V.focusContext({kind:'link',id:'l1-s1'}),{
    linkIds:['leaf1-spine1'],nodeIds:['leaf1','spine1'],primaryNode:null});
});
test('device focus includes incident edges and neighbors without selecting the entire route',()=>{
  const focus=V.focusContext({kind:'node',id:'l1'});
  assert.equal(focus.primaryNode,'leaf1');
  assert.deepEqual(focus.linkIds,['fw-leaf1','leaf1-spine1','leaf1-spine2']);
  assert.deepEqual(new Set(focus.nodeIds),new Set(['fw','leaf1','spine1','spine2']));
  assert.ok(!focus.nodeIds.includes('leaf2'));
  for(const value of [null,{kind:'node',id:'unknown'},{kind:'link',id:'missing'},{kind:'other',id:'c1'}])
    assert.deepEqual(V.focusContext(value),{linkIds:[],nodeIds:[],primaryNode:null});
});
test('A/B routing respects source client, endpoint order and subsets',()=>{
  assert.deepEqual(V.routes(run()).map(r=>r.spine),['spine1','spine1']);
  assert.deepEqual(V.routes(run('B',4)).map(r=>r.spine),['spine1','spine2','spine1','spine2']);
  const r=run('B',1);r.payload.config.network.clients=[{name:'c2'}];r.payload.config.network.servers=[{name:'a2'}];
  assert.deepEqual(V.routes(r).map(r=>[r.client,r.server,r.spine]),[['c2','a2','spine2']]);
});
test('invalid route contexts never fall back to a fabricated A topology',()=>{
  for(const r of [null,{...run(),kind:'decision'},run('unknown'),run('A',0)])assert.deepEqual(V.routes(r),[]);
  const r=run();r.payload.config.network.clients=[{name:'not-a-client'}];assert.deepEqual(V.routes(r),[]);
});
test('live animation requires matching session/hash/profile and current state',()=>{
  assert.equal(V.animationAllowed(liveState(),run(),2000),true);
  for(const field of ['session_id','config_hash','profile']){const s=liveState();s.network[field]='other';assert.equal(V.animationAllowed(s,run(),2000),false);}
  for(const state of ['queued','preparing','finalizing','failed','cancelled','recovery_required'])assert.equal(V.animationAllowed(liveState(),{...run(),state},2000),false);
});
test('stale/failed streams, cancellation, pause and missing freshness stop motion',()=>{
  assert.equal(V.animationAllowed(liveState(),run(),32000),false);
  for(const patch of [{paused:true},{streamStatus:'error'},{lastAlive:0}])assert.equal(V.animationAllowed({...liveState(),...patch},run(),2000),false);
  assert.equal(V.animationAllowed(liveState(),{...run(),cancel_requested:true},2000),false);
  assert.equal(V.animationAllowed({...liveState(),lastAlive:0,snapshotAt:1000},run(),2000),true);
});
test('playback is separate from live session and only replays completed runs',()=>{
  const s={...liveState(),viewMode:'REPLAY',network:null,conn:{status:'degraded'}};
  assert.equal(V.animationAllowed(s,{...run(),state:'succeeded'},2000),true);
  assert.equal(V.animationAllowed(s,run(),2000),false);assert.equal(V.animationAllowed({...s,conn:{status:'unreachable'}},{...run(),state:'succeeded'},2000),false);
});
test('an active/recovery job is followed after reload without inventing a new run',()=>{
  const old={...run(),job_id:'old',state:'succeeded'},recovery={...run(),job_id:'recover',state:'recovery_required'};
  assert.equal(V.followRun([old,recovery],'old'),'recover');assert.equal(V.followRun([old],null),null);
  assert.equal(V.resolveRun({runs:[old,recovery],activeRunId:'old',viewMode:'LIVE'}).job_id,'recover');
  assert.equal(V.resolveRun({runs:[old,recovery],viewMode:'REPLAY',replayRunId:'old'}).job_id,'old');
});
test('provider status/provenance gates per-link data; no global goodput fallback',()=>{
  for(const data_status of ['pending','invalid','dependency_unavailable'])assert.deepEqual(V.telemetry({...response([row()]),data_status},run()).links,{});
  for(const patch of [{data_source:'simulated'},{run_id:'other'},{profile:'B'},{network_session_id:'other'}])assert.equal(V.telemetry({...response([row()]),...patch},run()).status,'invalid');
  assert.equal(V.telemetry(response([]),run()).status,'ready');
  assert.equal(V.telemetry({...response([]),data:{goodput:{resp_s2c_mbps:99}}},run()).status,'unsupported');
});
test('telemetry uses actual valid window and larger direction, not TX+RX',()=>{
  const data=V.telemetry(response([row()]),run()).links['leaf1-spine1'];
  assert.equal(data.tx,19.5);assert.equal(data.rx,.8);assert.equal(data.utilization,78);assert.equal(data.window,1);
  assert.equal(V.telemetry(response([row({tx_mbps:0,rx_mbps:0})]),run()).links[data.id].utilization,0);
});
test('new invalid/counter-reset windows supersede old measurements',()=>{
  const x=V.telemetry(response([row(),row({value_status:'counter_reset',window_start_utc:'2026-01-01T00:00:01Z',window_end_utc:'2026-01-01T00:00:02Z'})]),run()).links['leaf1-spine1'];
  assert.equal(x.tx,null);assert.equal(x.utilization,null);assert.equal(x.status,'counter_reset');
  assert.equal(V.telemetry(response([row({window_s:0})]),run()).links['leaf1-spine1'].tx,null);
});
test('reverse-endpoint counters are normalized, and canonical endpoint wins ties',()=>{
  const reverse=row({interface:'spine1-eth1',tx_mbps:2,rx_mbps:8});
  const data=V.telemetry(response([reverse]),run()).links['leaf1-spine1'];assert.equal(data.tx,8);assert.equal(data.rx,2);
  assert.equal(V.telemetry(response([reverse,row()]),run()).links['leaf1-spine1'].tx,19.5);
});
test('configured capacity comes only from topology inventory, never OVS speed',()=>{
  assert.equal(V.configuredCapacity({links:[['leaf1','spine1',2,1,25,'1ms',100]],speed:10000},'leaf1-spine1'),25);
  assert.equal(V.configuredCapacity({ports:{speed:10000}},'leaf1-spine1'),null);
  const x=V.telemetry(response([row({capacity_mbps:null})]),run()).links['leaf1-spine1'];assert.equal(x.capacity,null);assert.equal(x.utilization,null);
});
test('comparison does not hide mismatched load or incomplete windows',()=>{
  const a={...run(),state:'succeeded',result:{load_sustained:true}},b={...run('B'),state:'succeeded',result:{load_sustained:true}};
  const m={data_source:'real',workload_config_hash:'unit-workload',validity:{measurement_window_complete:true}};
  assert.deepEqual(V.pairReasons(a,b,m,m),[]);assert.ok(V.pairReasons(a,b,m,{...m,workload_config_hash:'other'}).length);
  assert.ok(V.pairReasons(a,{...b,result:{load_sustained:false}},m,m).length);assert.ok(V.pairReasons(a,b,null,m).length);
  assert.ok(V.pairReasons(a,b,m,{...m,data_source:'simulated'}).length);
});

test('overview never overlays another profile or session with saved link metrics',()=>{
  const saved={...run(),state:'succeeded'};
  const payload=response([row()]);
  assert.equal(V.mapTelemetry(liveState(),payload,saved).links['leaf1-spine1'].utilization,78);
  for(const field of ['session_id','config_hash','profile']){
    const state=liveState();
    state.network[field]='other';
    assert.deepEqual(V.mapTelemetry(state,payload,saved),{status:'network_mismatch',links:{},samples:[]});
  }
  const replay={...liveState(),viewMode:'REPLAY',network:null};
  assert.equal(V.mapTelemetry(replay,payload,saved).links['leaf1-spine1'].utilization,78);
});

test('failed runs say their averages cover only successful requests',()=>{
  const failed={...run(),state:'failed',result:{ok_requests:494,total_requests:1360}};
  assert.match(V.partialNote(failed),/494\/1360/);
  assert.match(V.partialNote({...run(),state:'failed'}),/không đạt/);
  for(const state of ['succeeded','running','queued'])assert.equal(V.partialNote({...run(),state}),'');
  assert.equal(V.partialNote(null),'');
  assert.equal(V.reason('unavailable'),'Không có số đo cho lượt này');
});
