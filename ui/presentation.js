/* Read-only dashboard presentation. No HTTP, storage, timers or control-plane calls. */
(function (root, factory) {
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.N18View=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  'use strict';
  const ACTIVE=['queued','preparing','running','cancelling','finalizing','recovery_required'];
  const NAMES={succeeded:'Hoàn tất',failed:'Thất bại',cancelled:'Đã dừng',queued:'Đã tiếp nhận',preparing:'Chuẩn bị',running:'Đang chạy',cancelling:'Đang dừng',finalizing:'Tổng hợp',recovery_required:'Cần kiểm tra phục hồi'};
  const LINKS=[
    {id:'c1-gw',a:'c1',b:'gw',p:[125,215],q:[255,330],label:[195,255]},
    {id:'c2-gw',a:'c2',b:'gw',p:[125,455],q:[255,345],label:[195,422]},
    {id:'gw-fw',a:'gw',b:'fw',p:[295,338],q:[415,338],label:[355,324]},
    {id:'fw-leaf1',a:'fw',b:'leaf1',p:[465,338],q:[575,338],label:[515,324]},
    {id:'leaf1-spine1',a:'leaf1',b:'spine1',p:[600,322],q:[770,205],label:[684,260]},
    {id:'leaf1-spine2',a:'leaf1',b:'spine2',p:[600,352],q:[770,470],label:[688,438]},
    {id:'spine1-leaf2',a:'spine1',b:'leaf2',p:[815,205],q:[965,322],label:[905,255]},
    {id:'spine2-leaf2',a:'spine2',b:'leaf2',p:[815,470],q:[965,352],label:[895,438]},
    {id:'leaf2-a1',a:'leaf2',b:'a1',p:[1005,325],q:[1100,225],label:[1032,255]},
    {id:'leaf2-a2',a:'leaf2',b:'a2',p:[1005,350],q:[1100,450],label:[1032,422]}
  ];
  const ALIAS={l1:'leaf1',l2:'leaf2',s1:'spine1',s2:'spine2'};
  const canonical=id=>String(id||'').split('-').map(n=>ALIAS[n]||n).join('-');
  const link=id=>LINKS.find(x=>x.id===canonical(id));
  function focusContext(selection){
    const id=canonical(selection?.id);
    const links=selection?.kind==='link'?LINKS.filter(l=>l.id===id):
      selection?.kind==='node'?LINKS.filter(l=>l.a===id||l.b===id):[];
    return {linkIds:links.map(l=>l.id),nodeIds:[...new Set(links.flatMap(l=>[l.a,l.b]))],
      primaryNode:selection?.kind==='node'&&links.length?id:null};
  }
  const numeric=n=>typeof n==='number'&&Number.isFinite(n)?n:null;
  const format=(n,d=1)=>numeric(n)===null?'—':n.toLocaleString('vi-VN',{maximumFractionDigits:d});
  const stateLabel=s=>NAMES[s]||s||'Sẵn sàng';
  const busy=jobs=>Array.isArray(jobs)&&jobs.some(j=>ACTIVE.includes(j.state));
  const followRun=(runs,current)=>runs.find(r=>ACTIVE.includes(r.state))?.job_id||runs.find(r=>r.job_id===current)?.job_id||null;
  function resolveRun(state){
    const runs=state.runs||[];
    if(state.viewMode==='REPLAY')return runs.find(r=>r.job_id===state.replayRunId)||null;
    const selected=runs.find(r=>r.job_id===state.activeRunId);
    return (selected&&ACTIVE.includes(selected.state)?selected:null)||runs.find(r=>ACTIVE.includes(r.state))||
      (selected?.state==='succeeded'?selected:null)||runs.find(r=>r.state==='succeeded')||null;
  }
  function runMatchesNetwork(network,run){
    const payload=run?.payload;
    return Boolean(network?.available&&network.session_id&&network.config_hash&&payload&&
      payload.expected_session_id===network.session_id&&payload.expected_network_config_hash===network.config_hash&&
      payload.profile===network.profile);
  }
  function mapTelemetry(state,response,run){
    if(state.viewMode!=='REPLAY'&&run&&!runMatchesNetwork(state.network,run))
      return {status:'network_mismatch',links:{},samples:[]};
    return telemetry(response,run);
  }
  function animationAllowed(state,run,now=Date.now()){
    if(!run||run.kind!=='run'||state.paused||run.cancel_requested)return false;
    if(state.viewMode==='REPLAY')return run.state==='succeeded'&&['ready','degraded'].includes(state.conn?.status);
    return state.conn?.status==='ready'&&run.state==='running'&&runMatchesNetwork(state.network,run)&&
      state.streamStatus!=='error'&&!!(state.lastAlive||state.snapshotAt)&&now-(state.lastAlive||state.snapshotAt)<=30000;
  }
  function routes(run){
    const cfg=run?.payload?.config,p=run?.payload?.profile;
    if(run?.kind!=='run'||!cfg||!['A','B'].includes(p))return [];
    const clients=cfg.network?.clients,servers=cfg.network?.servers,count=cfg.workload?.concurrency;
    if(!Array.isArray(clients)||!clients.length||!Array.isArray(servers)||!servers.length||
      !Number.isInteger(count)||count<1||count>8||clients.some(c=>!['c1','c2'].includes(c?.name))||servers.some(s=>!['a1','a2'].includes(s?.name)))return [];
    return Array.from({length:count},(_,i)=>{
      const client=clients[i%clients.length].name,server=servers[i%servers.length].name;
      const spine=p==='B'&&client==='c2'?'spine2':'spine1';
      const first=link(client+'-gw'),enter=link('leaf1-'+spine),exit=link(spine+'-leaf2'),last=link('leaf2-'+server);
      return {client,server,spine,points:[first.p,first.q,[272,338],[295,338],[415,338],[465,338],[575,338],enter.p,enter.q,exit.p,exit.q,[982,336],last.p,last.q]};
    });
  }
  function configuredCapacity(network,id){
    const l=link(id),entry=l&&(network?.links||[]).find(x=>Array.isArray(x)&&((x[0]===l.a&&x[1]===l.b)||(x[0]===l.b&&x[1]===l.a)));
    return entry&&numeric(entry[4])>0?entry[4]:null;
  }
  function telemetry(response,run){
    const output={status:response?.data_status||'missing',reason:response?.reason||'',links:{},samples:[]};
    if(output.status!=='ready')return output;
    const expected=run?.result||{},payload=run?.payload||{};
    if(response.data_source!=='real'||response.run_id!==run?.job_id||response.profile!==payload.profile||
      response.network_session_id!==(expected.network_session_id||payload.expected_session_id))
      return {...output,status:'invalid',reason:'Dữ liệu không khớp lượt chạy, profile hoặc phiên mạng.'};
    const rows=Array.isArray(response.data)?response.data:response.data?.link_metrics||response.data?.links;
    if(!Array.isArray(rows))return {...output,status:'unsupported',reason:'Chưa đọc được định dạng số liệu liên kết. Có thể xem dữ liệu gốc.'};
    for(const row of rows){
      const l=link(row.link_name||row.link_id);if(!l)continue;
      const end=Date.parse(row.window_end_utc),start=Date.parse(row.window_start_utc);
      const valid=row.value_status==='ok'&&Number.isFinite(end)&&Number.isFinite(start)&&end>start&&numeric(row.window_s)>0;
      let tx=valid&&numeric(row.tx_mbps)!==null&&row.tx_mbps>=0?row.tx_mbps:null;
      let rx=valid&&numeric(row.rx_mbps)!==null&&row.rx_mbps>=0?row.rx_mbps:null;
      // Counters measured on the second endpoint have the opposite direction.
      const reversed=typeof row.interface==='string'&&row.interface.startsWith(l.b+'-');
      if(reversed)[tx,rx]=[rx,tx];
      const capacity=valid&&numeric(row.capacity_mbps)>0?row.capacity_mbps:null;
      const utilization=tx!==null&&rx!==null&&capacity!==null?Math.max(tx,rx)/capacity*100:null;
      const item={id:l.id,tx,rx,capacity,utilization,window:valid?row.window_s:null,end:Number.isFinite(end)?end:null,
        status:valid&&tx!==null&&rx!==null?'ok':row.value_status||'invalid',interface:row.interface||null,reversed};
      output.samples.push(item);
      const prev=output.links[l.id];
      // A newer invalid/reset window supersedes older valid data; never revive old zeros.
      if(!prev||item.end===null||prev.end===null||item.end>prev.end||
        (item.end===prev.end&&prev.reversed&&!reversed))output.links[l.id]=item;
    }
    return output;
  }
  const reason=status=>({dependency_unavailable:'Nguồn đo chưa sẵn sàng',network_mismatch:'Lượt đo thuộc phiên hoặc cấu hình mạng khác',pending:'Đang chờ dữ liệu',unavailable:'Không có số đo cho lượt này',invalid:'Dữ liệu chưa hợp lệ',unsupported:'Chưa đọc được định dạng',missing:'Chưa có dữ liệu',error:'Không tải được dữ liệu'}[status]||'Chưa có dữ liệu');
  // Averages of a failed run cover only the requests that came back, so they look better than reality.
  function partialNote(run){
    if(!run||run.state==='succeeded'||ACTIVE.includes(run.state))return '';
    const ok=numeric(run.result?.ok_requests),total=numeric(run.result?.total_requests);
    return 'Lượt này không đạt'+(ok!==null&&total!==null?': '+ok+'/'+total+' yêu cầu thành công':'')+
      '. Số liệu chỉ tính trên yêu cầu thành công, không dùng để so sánh A/B.';
  }
  function pairReasons(a,b,ma,mb){
    const out=[];
    if(!a||!b)return ['Chọn đủ hai lượt chạy.'];
    if(a.payload?.profile!=='A'||b.payload?.profile!=='B'||a.state!=='succeeded'||b.state!=='succeeded')out.push('Cần hai lượt thành công theo thứ tự A/B.');
    if(!ma||!mb)out.push('Chưa đủ số liệu hợp lệ.');
    else {
      if(ma.data_source!=='real'||mb.data_source!=='real')out.push('Số liệu chưa được xác nhận là nguồn đo thật.');
      if(!ma.workload_config_hash||ma.workload_config_hash!==mb.workload_config_hash)out.push('Hai lượt khác cấu hình tải.');
      if(!ma.validity?.measurement_window_complete||!mb.validity?.measurement_window_complete)out.push('Cửa sổ đo chưa đầy đủ.');
    }
    if(a.result?.load_sustained!==true||b.result?.load_sustained!==true)out.push('Tải đầu vào chưa được duy trì ở cả hai lượt.');
    return out;
  }
  return Object.freeze({LINKS,ACTIVE,canonical,link,focusContext,numeric,format,stateLabel,busy,followRun,resolveRun,runMatchesNetwork,mapTelemetry,animationAllowed,routes,configuredCapacity,telemetry,reason,partialNote,pairReasons});
});
