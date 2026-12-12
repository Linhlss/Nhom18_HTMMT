/* DOM/rendering layer for the existing TV2 controller. Receives real API state only. */
(function(root){
  'use strict';
  root.N18Screens={create(ctx){
    const {state,$,esc,metricsData,focusRun,runConcurrency,runConfigId}=ctx,V=root.N18View;
    const all=s=>[...document.querySelectorAll(s)];
    const icon=s=>'<span class="material-symbols-outlined" aria-hidden="true">'+s+'</span>';
    const short=(x,n=12)=>x?String(x).slice(0,n):'—';
    const fmt=V.format,unit=(n,u)=>fmt(n)+(V.numeric(n)===null?'':' '+u);
    const stamp=x=>Number.isFinite(Date.parse(x))?new Intl.DateTimeFormat('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',hour:'2-digit',minute:'2-digit'}).format(new Date(x)):'—';
    const day=x=>Number.isFinite(Date.parse(x))?new Intl.DateTimeFormat('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',day:'2-digit',month:'2-digit',year:'numeric'}).format(new Date(x)):'—';
    const profile=p=>'<span class="tag '+(p==='B'?'profile-b':'')+'">Profile '+esc(p||'—')+'</span>';
    const status=r=>'<span class="status-pill '+esc(r.state)+'">'+esc(V.stateLabel(r.state))+'</span>';
    const rows=(items)=>items.map(([k,v])=>'<div class="kv"><span>'+esc(k)+'</span><span>'+esc(v)+'</span></div>').join('');
    const details=(value,label='Dữ liệu gốc')=>'<details class="data-disclosure"><summary>'+esc(label)+'</summary><pre>'+esc(JSON.stringify(value,null,2))+'</pre></details>';
    const partialNote=run=>{const text=V.partialNote(run);return text?'<p class="section-note error-text">'+esc(text)+'</p>':'';};
    const pending=(response)=>'<div class="provider-empty">'+esc(V.reason(response?.data_status))+(response?.reason?'<small>'+esc(response.reason)+'</small>':'')+'</div>';
    state.chartMetric='latency';state.monitorRunId=null;
    let packets=[],prevTs=0,routeKey='',latChart=null,goodputChart=null,p95Chart=null;
    let inspectorPinned=false,inspectorOpen=false,inspectorCloseTimer=null;
    const svg=$('ov-svg'),wrap=svg.closest('.diagram-wrap'),tooltip=$('link-inspector');
    const svgEl=(tag,attrs)=>{const x=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(attrs).forEach(([k,v])=>x.setAttribute(k,String(v)));return x;};
    const nodeInfo={c1:'10.18.1.10/24 · Client',c2:'10.18.2.10/24 · Client',gw:'Gateway · 10.18.1.1, 10.18.2.1',fw:'Firewall · TCP/8000',leaf1:'Open vSwitch · Leaf 1',leaf2:'Open vSwitch · Leaf 2',spine1:'Open vSwitch · Spine 1',spine2:'Open vSwitch · Spine 2',a1:'10.18.3.11:8000 · Server',a2:'10.18.3.12:8000 · Server'};
    function monitorRun(){return state.runs.find(r=>r.job_id===state.monitorRunId)||focusRun();}
    function telemetryResponse(run){return run&&state.tv3[run.job_id]?.telemetry;}
    function telFor(run){return V.telemetry(telemetryResponse(run),run);}
    function mapTelemetry(run){return V.mapTelemetry(state,telemetryResponse(run),run);}
    function viewProfile(run){return state.viewMode==='REPLAY'?run?.payload?.profile:state.network?.available?state.network.profile:null;}

    function renderConn(){
      const labels={ready:'Đã kết nối',degraded:'Backend 503',checking:'Đang kết nối',unauthorized:'Token sai · 401',forbidden:'Bị chặn · 403',unreachable:'Mất kết nối',error:'Lỗi kết nối',unconfigured:'Chưa kết nối'};
      const b=$('hdr-conn-badge');b.textContent=labels[state.conn.status]||labels.error;b.dataset.status=state.conn.status;b.title=state.conn.message;
    }
    function renderBanner(){
      const b=$('global-banner'),retry=$('btn-banner-retry'),exit=$('btn-exit-replay'),run=V.resolveRun(state);
      const replay=state.viewMode==='REPLAY';exit.classList.toggle('hidden',!replay);retry.classList.add('hidden');
      let text='',color='#edf2f7';
      if(['unauthorized','forbidden','unreachable','error','degraded'].includes(state.conn.status)){
        text=state.conn.message+' Dữ liệu đã tải có thể chưa cập nhật.';color=state.conn.status==='degraded'?'#fbf6eb':'#faf0ef';retry.classList.remove('hidden');
      }else if(state.streamStatus==='error'){text='Luồng cập nhật bị ngắt, đang nối lại.';color='#fbf6eb';retry.classList.remove('hidden');}
      else if(run?.state==='running'&&(state.lastAlive||state.snapshotAt)&&Date.now()-(state.lastAlive||state.snapshotAt)>30000){text='Chưa nhận cập nhật mới trong 30 giây. Hoạt họa đã dừng.';color='#fbf6eb';retry.classList.remove('hidden');}
      else if(replay){text='Phát lại · '+short(state.replayRunId)+' · Profile '+(run?.payload?.profile||'—')+' · không phải trạng thái mạng hiện tại.';color='#f1eef7';}
      b.classList.toggle('hidden',!text);$('global-banner-text').textContent=text;b.style.backgroundColor=color;
    }
    function renderButtons(){
      const ready=state.conn.status==='ready',net=!!state.network?.available;
      const run=state.runs.find(r=>r.job_id===state.activeRunId),active=V.busy(state.runs)||V.busy(state.operations);
      $('btn-tb-start').disabled=!ready||net||!!state.busy.tb||active;
      $('btn-tb-stop').disabled=!ready||!net||!!state.busy.tb||active;
      $('btn-exp-start').disabled=!ready||!net||active||!state.selectedConfigId||!!state.busy.run;
      $('exp-config-help').textContent=!ready?'Kết nối backend để bắt đầu.':!net?'Mở Điều khiển testbed để khởi động mạng.':active?'Chờ lượt chạy hoặc thao tác hiện tại kết thúc.':'Cấu hình đã lưu được giữ nguyên cho mỗi lượt chạy.';
      $('btn-exp-cancel').disabled=!ready||!run||!['queued','preparing','running'].includes(run.state)||!!run.cancel_requested||!!state.busy.cancel;
      $('btn-exp-cancel').classList.toggle('hidden',!run||!V.ACTIVE.includes(run.state));
      $('btn-exp-start').classList.toggle('hidden',!!run&&V.ACTIVE.includes(run.state));
      $('btn-op-apply').disabled=!ready||!net||active||!!state.busy.op||!$('op-confirm-chk').checked;
      $('btn-op-verify').disabled=!ready||!net||active||!!state.busy.op;
      $('btn-op-ignore').disabled=!ready||!net||!!state.busy.op;
      $('btn-new-validate').disabled=!ready;$('btn-new-save').disabled=!ready||!state.draft.validated;
      $('btn-cmp-run').disabled=!ready||!$('cmp-run-a').value||!$('cmp-run-b').value;
      $('op-guard-message').classList.toggle('hidden',!active);$('op-guard-message').textContent=active?'Có lượt chạy hoặc thao tác chưa kết thúc. Chờ hoàn tất trước khi Apply.':'';
    }
    function renderOverview(){
      const n=state.network,run=focusRun(),m=metricsData(run),d=m?.data;
      $('ov-net-state').textContent=n?.available?(n.datapath_ok===false?'Cần khởi động lại':'Đang chạy'):'Chưa chạy';$('ov-session').textContent=n?.session_id||'—';$('ov-profile').textContent=n?.profile||'—';$('ov-net-hash').textContent=n?.config_hash||'—';$('ov-active-cmds').textContent=n?.active_commands??'—';$('ov-view-mode').textContent=state.viewMode;
      $('ov-kpi-app').textContent=d?unit(d.app_response_mean_ms,'ms')+' / '+unit(d.app_response_p95_ms,'ms'):'—';$('ov-kpi-res').textContent=unit(d?.network_residual_est_mean_ms,'ms');$('ov-kpi-gp').textContent=d?unit(d.goodput?.resp_s2c_mbps,'Mbps')+' / '+unit(d.goodput?.req_c2s_mbps,'Mbps'):'—';
      const telemetry=mapTelemetry(run),linkStatus=$('ov-kpi-util');
      const linkReason=V.reason(telemetry.status);
      linkStatus.textContent=({ready:'Có dữ liệu',network_mismatch:'Lượt đo không khớp',dependency_unavailable:'Chưa có nguồn đo'})[telemetry.status]||linkReason;
      linkStatus.title=telemetry.status==='ready'?'':linkReason;
      $('ov-kpi-src').textContent=run?'Lượt '+run.job_id+' · '+runConcurrency(run)+' luồng · '+V.stateLabel(run.state):'Chưa có lượt chạy.';$('ov-updated-at').textContent=run?.updated_utc||'—';$('ov-focus-run').textContent=run?.job_id||'—';$('ov-tv3-alert').innerHTML=ctx.tv3Summary(run);
      const profile = viewProfile(run);
      $('view-profile').textContent = (state.viewMode === 'REPLAY' ? 'Phát lại' : 'Sơ đồ') + ' · Profile ' + (profile || '—');
      $('view-run').textContent = run
        ? (run.state==='succeeded'?'Lượt đã lưu ':'Lượt ')+short(run.job_id)+
          ' · Profile '+(run.payload?.profile||'—')+' · '+runConcurrency(run)+' luồng'
        : 'Chưa có lượt chạy.';
      $('view-updated').textContent = run?.updated_utc ? 'Cập nhật lượt chạy · ' + day(run.updated_utc) + ' ' + stamp(run.updated_utc) : '';
      const notice=$('ov-overlay'),button=$('btn-overlay-action');let title='',description='',action=null;
      if(!['ready','degraded'].includes(state.conn.status)){title='Chưa kết nối backend';description='Kết nối để xem trạng thái và số liệu thật.';action=['Kết nối',ctx.openModal];}
      else if(!n?.available&&state.viewMode!=='REPLAY'){title='Testbed chưa chạy';description='Chọn profile và khởi động để bắt đầu.';action=['Điều khiển testbed',()=>openDialog('testbed-dialog')];}
      else if(n?.datapath_ok===false&&state.viewMode!=='REPLAY'){title='Testbed cần khởi động lại';description='Open vSwitch đã mất luật chuyển tiếp hoặc giới hạn băng thông. Dừng rồi khởi động lại testbed trước khi đo.';action=['Điều khiển testbed',()=>openDialog('testbed-dialog')];}
      notice.classList.toggle('hidden',!title);$('ov-overlay-title').textContent=title;$('ov-overlay-desc').textContent=description;button.classList.toggle('hidden',!action);if(action){button.textContent=action[0];button.onclick=action[1];}
      drawTopology();renderInspector();
    }
    $('map-layer').addEventListener('change', drawTopology);
    function drawTopology(){
      const run=focusRun(),p=viewProfile(run),telemetry=mapTelemetry(run),animate=V.animationAllowed(state,run);
      svg.dataset.profile=p||'';svg.dataset.animating=String(animate);
      $('ov-anim-badge').textContent=state.viewMode==='REPLAY'?'Phát lại đường đi cấu hình':animate?'Đang chạy':state.paused?'Đã tạm dừng':'Không có lượt chạy đang hoạt động';
      $('btn-ov-pause').innerHTML=icon(state.paused?'play_arrow':'pause');$('btn-ov-pause').setAttribute('aria-pressed',String(state.paused));$('btn-ov-pause').setAttribute('aria-label',state.paused?'Phát hoạt họa':'Tạm dừng hoạt họa');
      const showLoad = $('map-layer').value === 'load';
      const levels = Object.values(telemetry.links).filter(link => Number.isFinite(link.utilization));
      const peak = levels.reduce((best, link) => !best || best.utilization < link.utilization ? link : best, null);
      $('map-note').textContent = showLoad
        ? (peak ? 'Cao nhất trong các cửa sổ đo gần nhất: ' + peak.id + ' · ' + unit(peak.utilization,'%') : (telemetry.status==='network_mismatch'?V.reason(telemetry.status):'Chưa có cửa sổ đo hợp lệ.'))
        : 'Nét đứt: nhánh profile này không dùng, hoặc chưa xác định profile.';
      const ranking = levels.slice().sort((a,b) => b.utilization-a.utilization);
      const list = $('rank-list');
      if (!ranking.length) list.textContent = 'Chưa có số đo hợp lệ để xếp hạng.';
      else list.replaceChildren(...ranking.map(link => {
        const button = document.createElement('button');
        button.className = 'button';
        button.textContent = link.id + ' · ' + unit(link.utilization,'%');
        button.onclick = event => {
          event.stopPropagation();
          const target = $('ov-targets').querySelector('[data-link="'+link.id+'"]');
          target.focus();
          selectItem({kind:'link',id:link.id},true);
        };
        return button;
      }));
      const paths=$('ov-links');
      if(!paths.children.length){
        V.LINKS.forEach(l=>{const line=svgEl('line',{x1:l.p[0],y1:l.p[1],x2:l.q[0],y2:l.q[1],'data-path':l.id,'stroke-linecap':'round'});paths.appendChild(line);});
      }
      V.LINKS.forEach(l=>{
        const line=paths.querySelector('[data-path="'+l.id+'"]'),sp=l.id.includes('spine'),isB=l.id.includes('spine2'),used=sp&&!!p&&(!isB||p==='B');
        line.setAttribute('stroke',used?(isB?'#8b7caf':'#3e759a'):'#65758b');line.setAttribute('stroke-width',used?9:sp?5.6:6.8);
        if(showLoad){
          const u = telemetry.links[l.id]?.utilization;
          const measured = Number.isFinite(u);
          line.setAttribute('stroke', measured ? (u >= 90 ? '#b83f2d' : u >= 70 ? '#ac721b' : '#127d72') : '#98aaac');
          line.setAttribute('stroke-width', measured ? 5 + Math.min(u,100)/14 : 4);
        }
        if(sp&&(!p||isB&&p==='A'))line.setAttribute('stroke-dasharray','7 6');else line.removeAttribute('stroke-dasharray');
      });
      const labels=$('ov-labels');labels.replaceChildren();
      V.LINKS.forEach(l=>{
        const value=telemetry.links[l.id],known=value?.tx!==null&&value?.tx!==undefined;
        const text=svgEl('text',{x:l.label[0],y:l.label[1],'data-link':l.id,'text-anchor':'middle','font-family':"'Spline Sans Mono',monospace",'font-size':12,'font-weight':500,fill:'#2c3b4d'});
        text.textContent=showLoad ? unit(value?.utilization,'%') : known ? unit(value.tx,'Mbps') : '—';labels.appendChild(text);
      });
      const routes=V.routes(run),key=JSON.stringify([run?.job_id,p,animate,state.viewMode,routes.map(x=>[x.client,x.server,x.spine])]);
      if(key!==routeKey){routeKey=key;packets=[];$('ov-packets').replaceChildren();if(animate)routes.forEach((r,i)=>{const color=r.client==='c1'?'#2563eb':'#8b5cc5';for(const reverse of [false,true]){const el=svgEl('circle',{r:reverse?4.5:5.4,fill:reverse?'#f8fafc':color,stroke:color,'stroke-width':reverse?2:1,'data-spine':r.spine,'data-client':r.client,class:'flow-dot'});$('ov-packets').appendChild(el);packets.push({el,route:reverse?r.points.slice().reverse():r.points,t:(i/routes.length+(reverse?.4:0))%1,speed:.22});}});}
    }
    function renderFocus(selection){
      const focus=V.focusContext(selection);
      svg.classList.toggle('has-focus',!!focus.linkIds.length);
      all('#ov-links line').forEach(el=>el.classList.toggle('link-focused',focus.linkIds.includes(el.dataset.path)));
      all('#ov-labels text').forEach(el=>el.classList.toggle('label-focused',focus.linkIds.includes(el.dataset.link)));
      all('#ov-nodes [data-node]').forEach(n=>{
        const primary=focus.primaryNode?n.dataset.node===focus.primaryNode:focus.nodeIds.includes(n.dataset.node);
        n.classList.toggle('node-focused',primary);n.classList.toggle('node-related',!primary&&focus.nodeIds.includes(n.dataset.node));
      });
    }
    function selectItem(item,pinned=false){clearTimeout(inspectorCloseTimer);state.selectedItem=item;inspectorOpen=true;inspectorPinned=pinned;renderInspector();}
    function closeInspector(){clearTimeout(inspectorCloseTimer);inspectorOpen=false;inspectorPinned=false;tooltip.classList.add('hidden');renderFocus(null);}
    function leaveItem(){if(!inspectorPinned){clearTimeout(inspectorCloseTimer);inspectorCloseTimer=setTimeout(closeInspector,140);}}
    function positionInspector(){
      if(!inspectorOpen)return;
      const selected=state.selectedItem;let anchor;
      if(selected.kind==='node')anchor=svg.querySelector('[data-node="'+V.canonical(selected.id)+'"]')?.getBoundingClientRect();
      else anchor=$('ov-targets').querySelector('[data-link="'+V.canonical(selected.id)+'"]')?.getBoundingClientRect();
      if(!anchor)return;
      const base=wrap.getBoundingClientRect(),w=tooltip.offsetWidth,h=tooltip.offsetHeight;
      const x=anchor.left+anchor.width/2-base.left,y=anchor.top+anchor.height/2-base.top;
      const maxTop=innerHeight-base.top-h-8;
      const visibleTop=Math.max((matchMedia('(min-width:1140px)').matches ? 8 : document.querySelector('.topbar').getBoundingClientRect().bottom+10),$('screen-overview').getBoundingClientRect().top+8)-base.top;
      const minTop=Math.max(visibleTop,Math.min(8,maxTop));
      const left=Math.max(8,8-base.left),right=Math.max(left,Math.min(base.width-w-8,innerWidth-base.left-w-8));
      const obstacles=all('#ov-nodes [data-node]').map(n=>n.getBoundingClientRect()),high=Math.min(...obstacles.map(n=>n.top))-base.top;
      const candidates=[[x-w/2,y-h-22],[x-w/2,high-h-18],[x-w/2,y+24],[x-w-24,y-h/2],[x+24,y-h/2]].map(([xx,yy])=>[Math.max(left,Math.min(xx,right)),Math.max(minTop,Math.min(yy,maxTop))]);
      const point=candidates.find(([xx,yy])=>!obstacles.some(n=>xx+base.left<n.right+10&&xx+base.left+w>n.left-10&&yy+base.top<n.bottom+10&&yy+base.top+h>n.top-10))||candidates[1];
      tooltip.style.left=point[0]+'px';tooltip.style.top=point[1]+'px';
    }
    function renderInspector(){
      if(!inspectorOpen)return;
      const selected=state.selectedItem,run=focusRun(),telemetry=mapTelemetry(run),isLink=selected.kind==='link';
      const id=V.canonical(selected.id),l=V.link(id),metric=isLink?telemetry.links[id]:null;
      $('insp-title').textContent=isLink&&l?l.a+' → '+l.b:id;
      $('insp-link-metrics').classList.toggle('hidden',!isLink);$('insp-util-wrap').classList.toggle('hidden',!isLink);
      $('insp-tx').textContent=fmt(metric?.tx);$('insp-rx').textContent=fmt(metric?.rx);$('insp-util').textContent=unit(metric?.utilization,'%');
      $('insp-meter').hidden=V.numeric(metric?.utilization)===null;$('insp-meter').value=Math.min(100,metric?.utilization||0);
      const capacity=V.numeric(metric?.capacity)!==null?metric.capacity:V.configuredCapacity(state.network,id);
      $('insp-cap-label').textContent=isLink?(metric?.capacity?'Capacity':'Cấu hình'):'Thiết bị';
      $('insp-cap').textContent=isLink?unit(capacity,'Mbps')+(metric?.window?' · '+fmt(metric.window)+' s':''):id;
      $('insp-subtitle').textContent=isLink?(metric?.status==='ok'?'':metric?'Cửa sổ đo: '+metric.status:V.reason(telemetry.status)):nodeInfo[id]||'';
      $('insp-rows').innerHTML=rows([['Lượt chạy',run?.job_id||'—'],['Chế độ',state.viewMode==='REPLAY'?'Phát lại':run?.state==='succeeded'?'Lượt đo đã lưu':'Sơ đồ hiện tại'],['Interface đo',metric?.interface||'—'],['Nguồn',telemetry.status==='ready'?'TV3 · đã đối chiếu provenance':V.reason(telemetry.status)],['Session',run?.result?.network_session_id||run?.payload?.expected_session_id||'—']]);
      if(isLink && Number.isFinite(metric?.end)){
        $('insp-subtitle').textContent += ' · Cuối cửa sổ đo: ' + new Date(metric.end).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}) + ' (UTC+7)';
      }
      renderFocus(selected);
      tooltip.classList.remove('hidden');positionInspector();
    }
    V.LINKS.forEach(l=>{
      const target=svgEl('line',{x1:l.p[0],y1:l.p[1],x2:l.q[0],y2:l.q[1],stroke:'transparent','stroke-width':34,tabindex:0,role:'button','aria-label':'Liên kết '+l.a+' → '+l.b,'data-link':l.id,class:'link-target'});
      target.addEventListener('pointerleave',leaveItem);
      target.addEventListener('blur',leaveItem);
      target.addEventListener('pointerenter',()=>selectItem({kind:'link',id:l.id},inspectorPinned));target.addEventListener('focus',()=>selectItem({kind:'link',id:l.id},inspectorPinned));target.addEventListener('click',()=>selectItem({kind:'link',id:l.id},true));target.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();selectItem({kind:'link',id:l.id},true);}});$('ov-targets').appendChild(target);
    });
    all('#ov-nodes [data-node]').forEach(n=>{n.setAttribute('role','button');n.setAttribute('tabindex','0');n.setAttribute('aria-label','Thiết bị '+n.dataset.node);n.addEventListener('pointerenter',()=>selectItem({kind:'node',id:n.dataset.node},inspectorPinned));n.addEventListener('click',()=>selectItem({kind:'node',id:n.dataset.node},true));n.addEventListener('focus',()=>selectItem({kind:'node',id:n.dataset.node}));n.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();selectItem({kind:'node',id:n.dataset.node},true);}});});
    all('#ov-nodes [data-node]').forEach(n=>n.addEventListener('pointerleave',leaveItem));
    tooltip.addEventListener('pointerenter',()=>clearTimeout(inspectorCloseTimer));tooltip.addEventListener('pointerleave',leaveItem);
    wrap.addEventListener('pointerleave',()=>{if(!inspectorPinned)closeInspector();});$('screen-overview').addEventListener('scroll',positionInspector);window.addEventListener('resize',positionInspector);tooltip.addEventListener('toggle',positionInspector,true);
    document.addEventListener('keydown',e=>{if(e.key==='Escape')closeInspector();});document.addEventListener('click',e=>{if(!e.target.closest('.link-target,[data-node],#link-inspector'))closeInspector();});

    function renderExperiment(){
      const selected=$('exp-config-select');selected.innerHTML=state.configs.length?state.configs.map(c=>'<option value="'+esc(c.config_record_id)+'">'+esc(c.config_id)+' · v'+esc(c.version)+'</option>').join(''):'<option value="">Chưa có cấu hình trên server</option>';
      if(!state.configs.some(c=>c.config_record_id===state.selectedConfigId))state.selectedConfigId=state.configs[0]?.config_record_id||null;
      selected.value=state.selectedConfigId||'';const c=state.configs.find(c=>c.config_record_id===state.selectedConfigId),w=c?.config?.workload,x=c?.config?.execution;
      const facts=w?[['Số luồng',w.concurrency+' luồng'],['Thời lượng đo',x.duration_sec+' s'],['Request / Response',fmt(w.req_size_bytes/1024)+' / '+fmt(w.resp_size_bytes/1024)+' KiB'],['Tốc độ mỗi luồng',w.rate_rps_per_flow+' req/s'],['Khởi động',x.warmup_sec+' s'],['Độ trễ xử lý',w.service_delay_ms+' ms']]:[];
      $('exp-config-detail').innerHTML=facts.length?facts.map(([k,v])=>'<div><span class="fact-label">'+k+'</span><span class="fact-value">'+esc(v)+'</span></div>').join(''):'<span class="empty-facts">Chọn Tạo cấu hình để bắt đầu.</span>';
      if(c){$('exp-config-detail').innerHTML+='<details class="technical-details"><summary>Thông tin cấu hình</summary>'+rows([['Bản ghi',c.config_record_id],['Workload hash',c.workload_config_hash],['Loại',c.config.run_kind]])+'</details>';}
      $('exp-profile-badge').textContent='Profile '+(state.network?.profile||'—');
      const run=state.runs.find(r=>r.job_id===state.activeRunId)||state.runs.find(r=>V.ACTIVE.includes(r.state));
      const terminal=run&&['succeeded','failed','cancelled','recovery_required'].includes(run.state),order=['queued','preparing','running','finalizing','terminal'];
      const step=run?(terminal?4:run.state==='cancelling'?2:order.indexOf(run.state)):-1;
      all('.state-box').forEach((el,i)=>{el.classList.toggle('done',i<step);el.classList.toggle('current',i===step);});
      $('exp-status-pill').textContent=run?V.stateLabel(run.state):'Sẵn sàng';$('exp-status-pill').className='status '+(run?.state||'');$('exp-terminal-label').textContent=terminal?V.stateLabel(run.state):'Kết quả';
      $('exp-run-id-label').textContent=run?run.job_id+' · Profile '+run.payload.profile+' · '+runConcurrency(run)+' luồng · '+runConfigId(run):'Chưa có lượt chạy.';
      $('exp-elapsed').textContent=run?(terminal?stamp(run.created_utc)+' – '+stamp(run.updated_utc):Math.max(0,Math.round((Date.now()-Date.parse(run.created_utc))/1000))+' s'):'—';
      $('exp-progress-caption').textContent=run?V.stateLabel(run.state)+(run.cancel_requested?' · đã yêu cầu dừng':''):'Chưa bắt đầu';
      if(run&&!terminal)$('exp-progress').removeAttribute('value');else $('exp-progress').value=run?.state==='succeeded'?1:0;
      $('exp-recovery').classList.toggle('hidden',run?.state!=='recovery_required');
      const m=run&&state.metrics[run.job_id],d=m?.data_status==='ready'?m.data:null;
      $('exp-result-card').innerHTML=run?(d?partialNote(run)+metricSummary(d):'<p>'+esc(terminal?(run.error?.message||V.reason(m?.data_status)):'Trạng thái được cập nhật từ backend. Bạn có thể chuyển trang trong khi chờ.')+'</p>'):'Chọn cấu hình bên trái để bắt đầu. Kết quả xuất hiện sau khi hoàn tất.';
      if(run&&terminal)$('exp-result-card').innerHTML+='<details class="result-details"><summary>Chi tiết kết quả</summary>'+rows([['Kết quả runner',run.result?.status||'—'],['Tải được duy trì',String(run.result?.load_sustained??'—')],['Request OK / Tổng',String(run.result?.ok_requests??'—')+' / '+String(run.result?.total_requests??'—')],['Cleanup xác minh',String(run.cleanup?.verified??'—')],['Artifacts',String(run.artifacts?.length||0)],['Mã lỗi',run.error?.code||'—']])+'</details>';
      $('exp-recent-runs').innerHTML=state.runs.slice(0,3).map(r=>'<li class="recent-item"><div><button class="inline-link" data-detail-run="'+esc(r.job_id)+'">'+esc(runConfigId(r))+'</button><div class="recent-meta">'+stamp(r.created_utc)+' · '+runConcurrency(r)+' luồng · '+profile(r.payload.profile)+'</div></div>'+status(r)+'</li>').join('')||'<li class="section-note">Chưa có lượt chạy.</li>';
    }
    function metricSummary(d){return '<div class="metric-card-grid"><div><div class="metric-label">Goodput ứng dụng</div><div class="metric-value">'+fmt(d.goodput?.resp_s2c_mbps)+'<small>Mbps</small></div></div><div><div class="metric-label">Phản hồi P95</div><div class="metric-value">'+fmt(d.app_response_p95_ms)+'<small>ms</small></div></div><div><div class="metric-label">Phần dư mean</div><div class="metric-value">'+fmt(d.network_residual_est_mean_ms)+'<small>ms</small></div></div></div>';}
    function renderDraft(){all('.new-flow-btn').forEach(b=>{const on=Number(b.dataset.flows)===state.draft.flows;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});$('new-template').value=state.draft.template;renderButtons();}
    function renderMonitor(){
      const prev=$('mon-select-run').value;const selected=monitorRun();$('mon-select-run').innerHTML=state.runs.map(r=>'<option value="'+esc(r.job_id)+'">'+stamp(r.created_utc)+' · '+esc(runConfigId(r))+' · '+runConcurrency(r)+' luồng · '+r.payload.profile+'</option>').join('')||'<option value="">Chưa có lượt chạy</option>';
      if(selected)$('mon-select-run').value=selected.job_id;else if(prev)$('mon-select-run').value=prev;
      const run=monitorRun(),m=metricsData(run),d=m?.data,telemetry=telFor(run);
      $('mon-profile').textContent='Profile '+(run?.payload?.profile||'—');$('mon-run').textContent=run?run.job_id+' · '+V.stateLabel(run.state):'Chưa có lượt chạy.';
      $('mon-live-stats').textContent=run?V.stateLabel(run.state)+' · '+runConcurrency(run)+' luồng · số đo tổng hợp sau warm-up':'Chưa có dữ liệu.';
      $('mon-app-summary').innerHTML=d?partialNote(run)+'<div class="metric-label">Phản hồi P95</div><div class="metric-value">'+fmt(d.app_response_p95_ms)+'<small>ms</small></div><p class="section-note">Phần dư mean: '+unit(d.network_residual_est_mean_ms,'ms')+'</p>':pending(m);
      renderLatencyChart();
      $('mon-telemetry').innerHTML=telemetry.status==='ready'?'<table><thead><tr><th>Liên kết</th><th>TX</th><th>RX</th><th>Capacity</th><th>Mức sử dụng</th></tr></thead><tbody>'+V.LINKS.map(l=>{const v=telemetry.links[l.id];return '<tr><td class="mono metric-small">'+l.a+' → '+l.b+'</td><td class="mono metric-small">'+unit(v?.tx,'Mbps')+'</td><td class="mono metric-small">'+unit(v?.rx,'Mbps')+'</td><td class="mono metric-small">'+unit(v?.capacity,'Mbps')+'</td><td><div class="util-cell">'+(V.numeric(v?.utilization)!==null?'<progress value="'+Math.min(v.utilization,100)+'" max="100" aria-label="Mức sử dụng '+l.id+'"></progress>':'')+'<span class="mono">'+unit(v?.utilization,'%')+'</span></div></td></tr>';}).join('')+'</tbody></table>':pending({data_status:telemetry.status,reason:telemetry.reason});
      $('mon-telemetry-raw').textContent=JSON.stringify(run&&state.tv3[run.job_id]?.telemetry||null,null,2);
      $('mon-alert-detail').innerHTML=ctx.tv3Summary(run);
      // Keep the original flow-plan ribbon available in details, without duplicating Overview.
      $('mon-ribbons').replaceChildren();$('mon-boxes').replaceChildren();
      const counts={c1:0,c2:0,spine1:0,spine2:0,a1:0,a2:0};V.routes(run).forEach(r=>{counts[r.client]++;counts[r.server]++;counts[r.spine]++;});
      [['c1',30,65],['c2',30,170],['spine1',390,65],['spine2',390,170],['a1',765,65],['a2',765,170]].forEach(([name,x,y])=>{const g=svgEl('g',{transform:'translate('+x+','+y+')'});g.appendChild(svgEl('rect',{width:210,height:60,rx:7,fill:'#f8fafc',stroke:'#d8e0e8'}));const title=svgEl('text',{x:12,y:23,fill:'#344a5d','font-size':13});title.textContent=name;g.appendChild(title);const sub=svgEl('text',{x:12,y:43,fill:'#627284','font-size':11});sub.textContent=run?counts[name]+' luồng được gán':'Chưa có dữ liệu';g.appendChild(sub);$('mon-boxes').appendChild(g);});
    }
    function chartOptions(unitName){return {responsive:true,maintainAspectRatio:false,animation:false,plugins:{legend:{position:'bottom',labels:{color:'#627284',boxWidth:13,font:{family:'Instrument Sans',size:11}}}},scales:{x:{grid:{display:false},ticks:{color:'#627284',font:{family:'Spline Sans Mono',size:10}}},y:{beginAtZero:true,title:{display:true,text:unitName,color:'#627284'},grid:{color:'#e8edf2'},ticks:{color:'#627284',font:{family:'Spline Sans Mono',size:10}}}}};}
    function renderLatencyChart(){
      const series=state.runs.filter(r=>r.state==='succeeded'&&metricsData(r)&&['app_response_p95_ms','network_residual_est_mean_ms'].some(k=>V.numeric(metricsData(r).data?.[k])!==null)).slice(0,10).reverse(),gp=state.chartMetric==='goodput';
      all('[data-chart-metric]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.chartMetric===state.chartMetric)));
      $('mon-chart-title').textContent=gp?'Goodput ứng dụng theo lượt chạy':'Phản hồi ứng dụng theo lượt chạy';$('mon-chart-unit').textContent=gp?'Mbps':'ms';
      $('chart-latency-empty').classList.toggle('hidden',!!series.length&&!!root.Chart);
      $('chart-latency-empty').textContent=series.length&&!root.Chart?'Chưa tải được thư viện biểu đồ. Số liệu vẫn có trong Lịch sử.':'Chưa có số liệu của lượt chạy thành công.';
      if(latChart){latChart.destroy();latChart=null;}if(!series.length||!root.Chart)return;
      const pick=(r,k)=>V.numeric(metricsData(r)?.data?.[k]);
      latChart=new root.Chart($('chart-latency'),{type:'bar',data:{labels:series.map(r=>stamp(r.created_utc)+' '+r.payload.profile+'/'+runConcurrency(r)),datasets:gp?[{label:'Goodput s2c',data:series.map(r=>V.numeric(metricsData(r).data.goodput?.resp_s2c_mbps)),backgroundColor:'#65879f'},{label:'Goodput c2s',data:series.map(r=>V.numeric(metricsData(r).data.goodput?.req_c2s_mbps)),backgroundColor:'#a293b9'}]:[{label:'Phản hồi P95',data:series.map(r=>pick(r,'app_response_p95_ms')),backgroundColor:'#65879f'},{label:'Phần dư mean',data:series.map(r=>pick(r,'network_residual_est_mean_ms')),backgroundColor:'#a293b9'}]},options:chartOptions(gp?'Mbps':'ms')});
    }
    function renderCompare(){
      const n=state.network;$('op-current').textContent=n?.available?'Profile '+n.profile+' · phiên '+short(n.session_id):'Testbed chưa chạy.';$('op-actor').value=state.actor;
      $('op-audit-cnt').textContent=state.operations.length+' bản ghi';$('op-audit-list').innerHTML=state.operations.map(o=>'<div class="op-log-item">'+status(o)+' <strong>'+esc(o.kind)+'</strong><div>'+esc(o.payload?.actor||'—')+(o.payload?.profile?' · Profile '+esc(o.payload.profile):'')+'</div><div class="mono">'+esc(o.created_utc)+' · '+esc(o.job_id)+'</div>'+(o.result?.before||o.result?.after?'<div>Trước '+esc(o.result?.before?.profile||'—')+' → sau '+esc(o.result?.after?.profile||'—')+'</div>':'')+(o.error?'<p class="reason-error">'+esc(o.error.code)+': '+esc(o.error.message)+'</p>':'')+details(o,'Chi tiết thao tác')+'</div>').join('')||'<p class="section-note">Chưa có thao tác.</p>';
      if(state.lastOperation)$('op-last').textContent='Thao tác gần nhất: '+state.lastOperation.kind+' · '+V.stateLabel(state.lastOperation.state)+' · '+short(state.lastOperation.job_id);
      for(const [id,p]of [['cmp-run-a','A'],['cmp-run-b','B']]){const sel=$(id),prev=sel.value,list=state.runs.filter(r=>r.state==='succeeded'&&r.payload.profile===p);sel.innerHTML=list.map(r=>'<option value="'+esc(r.job_id)+'">'+stamp(r.created_utc)+' · '+esc(runConfigId(r))+' · '+runConcurrency(r)+' luồng</option>').join('')||'<option value="">Chưa có lượt Profile '+p+' thành công</option>';if(list.some(r=>r.job_id===prev))sel.value=prev;}
      renderCompareTable(state.runs.find(r=>r.job_id===$('cmp-run-a').value),state.runs.find(r=>r.job_id===$('cmp-run-b').value));
    }
    function comparisonChart(id,a,b,unitName,existing){
      if(existing)existing.destroy();const canvas=$(id),empty=[a,b].every(x=>V.numeric(x)===null);let msg=canvas.parentElement.querySelector('.chart-placeholder');if(!msg){msg=document.createElement('div');msg.className='chart-placeholder';msg.textContent='Chưa đủ số liệu để vẽ biểu đồ.';canvas.parentElement.appendChild(msg);}msg.classList.toggle('hidden',!empty&&!!root.Chart);if(empty||!root.Chart)return null;
      return new root.Chart(canvas,{type:'bar',data:{labels:['Profile A','Profile B'],datasets:[{label:unitName,data:[V.numeric(a),V.numeric(b)],backgroundColor:['#65879f','#a293b9'],borderRadius:4,barPercentage:.5}]},options:{...chartOptions(unitName),plugins:{legend:{display:false}}}});
    }
    function renderCompareTable(a,b){
      const ma=metricsData(a),mb=metricsData(b),reasons=V.pairReasons(a,b,ma,mb);$('cmp-pair-banner').classList.remove('hidden');$('cmp-pair-banner').classList.toggle('reason-error',!!reasons.length);$('cmp-pair-banner').textContent=reasons.length?reasons.join(' '):'Cùng cấu hình và tải đầu vào.';
      const x=ma?.data||{},y=mb?.data||{};
      const data=[['Phản hồi mean (ms)',x.app_response_mean_ms,y.app_response_mean_ms],['Phản hồi P95 (ms)',x.app_response_p95_ms,y.app_response_p95_ms],['Xử lý server mean (ms)',x.server_service_mean_ms,y.server_service_mean_ms],['Phần dư ước lượng mean (ms)',x.network_residual_est_mean_ms,y.network_residual_est_mean_ms],['Goodput s2c (Mbps)',x.goodput?.resp_s2c_mbps,y.goodput?.resp_s2c_mbps],['Goodput c2s (Mbps)',x.goodput?.req_c2s_mbps,y.goodput?.req_c2s_mbps],['Mẫu hợp lệ',ma?.validity?.sample_count,mb?.validity?.sample_count]];
      $('cmp-tbody').innerHTML=data.map(([k,a,b])=>'<tr><td>'+k+'</td><td class="mono metric-small">'+fmt(a)+'</td><td class="mono metric-small">'+fmt(b)+'</td><td class="mono metric-small">'+(V.numeric(a)!==null&&V.numeric(b)!==null?(b-a>0?'+':'')+fmt(b-a):'—')+'</td></tr>').join('');
      goodputChart=comparisonChart('cmp-goodput-chart',x.goodput?.resp_s2c_mbps,y.goodput?.resp_s2c_mbps,'Mbps',goodputChart);p95Chart=comparisonChart('cmp-p95-chart',x.app_response_p95_ms,y.app_response_p95_ms,'ms',p95Chart);
      for(const [id,a,b]of [['cmp-goodput-delta',x.goodput?.resp_s2c_mbps,y.goodput?.resp_s2c_mbps],['cmp-p95-delta',x.app_response_p95_ms,y.app_response_p95_ms]]){const valid=!reasons.length&&V.numeric(a)!==null&&a!==0&&V.numeric(b)!==null;$(id).textContent=valid?((b-a)/a>0?'+':'')+fmt((b-a)/a*100)+'%':'—';}
    }
    function renderOffline(){
      for(const side of ['a','b']){const value=state.offline[side];$('cmp-meta-'+side).textContent=value?value.label+' · '+value.profile+' · '+value.concurrency+' luồng · Ngoại tuyến':'Chưa chọn file.';}
      const fields=[['Phản hồi mean (ms)','avg_app_rtt_ms'],['Phần dư mean (ms)','avg_net_rtt_ms'],['Phần dư P95 (ms)','p95_net_rtt_ms'],['Xử lý mean (ms)','avg_service_ms'],['Goodput s2c ước lượng (Mbps)','throughput_mbps'],['Goodput c2s ước lượng (Mbps)','req_c2s_mbps'],['Request OK (%)','ok_rate_pct']];
      $('cmp-offline-tbody').innerHTML=state.offline.a||state.offline.b?fields.map(([name,key])=>'<tr><td>'+name+'</td><td>'+fmt(state.offline.a?.[key])+'</td><td>'+fmt(state.offline.b?.[key])+'</td></tr>').join(''):'';
    }
    function renderHistory(){
      const query=$('hist-search').value.trim().toLowerCase(),p=$('hist-filter-profile').value,s=$('hist-filter-state').value;
      const list=state.runs.filter(r=>(p==='ALL'||r.payload.profile===p)&&(s==='ALL'||r.state===s)&&(!query||(r.job_id+' '+runConfigId(r)).toLowerCase().includes(query)));
      $('hist-total').textContent=state.runs.length+' lượt chạy';$('hist-count').textContent=list.length+' kết quả';
      $('hist-tbody').innerHTML=list.length?list.map(r=>{const d=metricsData(r)?.data;return '<tr><td><span class="mono metric-small">'+stamp(r.created_utc)+'</span><span class="subtext">'+day(r.created_utc)+'</span></td><td><span class="config-name">'+esc(runConfigId(r))+'</span><span class="subtext">'+esc(r.payload.config?.execution?.duration_sec??'—')+' giây</span></td><td class="mono">'+runConcurrency(r)+'</td><td>'+profile(r.payload.profile)+'</td><td>'+status(r)+'</td><td class="mono metric-small">'+unit(d?.goodput?.resp_s2c_mbps,'Mbps')+'</td><td class="mono metric-small">'+unit(d?.app_response_p95_ms,'ms')+'</td><td><div class="inline-actions"><button class="hist-view-btn button ghost row-action" data-id="'+esc(r.job_id)+'">Chi tiết</button><button class="hist-replay-btn button ghost row-action" data-id="'+esc(r.job_id)+'" '+(r.state==='succeeded'?'':'disabled')+'>Phát lại</button></div></td></tr>';}).join(''):'<tr><td colspan="8" class="empty-cell">'+(state.conn.status==='ready'||state.conn.status==='degraded'?'Không có lượt chạy phù hợp.':'Chưa kết nối backend.')+'</td></tr>';
    }
    function showHistoryDetail(run,m){
      const box=$('hist-detail-box');box.classList.remove('hidden');box.innerHTML='<div class="inline-actions" style="justify-content:space-between;margin-bottom:22px">'+profile(run.payload.profile)+status(run)+'</div><h3 class="history-detail-heading">'+esc(runConfigId(run))+'</h3><dl class="detail-list"><dt>Thời gian</dt><dd>'+stamp(run.created_utc)+' · '+day(run.created_utc)+'</dd><dt>Số luồng</dt><dd>'+runConcurrency(run)+'</dd><dt>Thời lượng đo</dt><dd>'+esc(run.payload.config?.execution?.duration_sec??'—')+' s</dd><dt>Tải được duy trì</dt><dd>'+esc(String(run.result?.load_sustained??'—'))+'</dd></dl><hr class="detail-divider">'+(m?.data_status==='ready'?partialNote(run)+metricSummary(m.data):pending(m))+'<div class="detail-actions"><button class="button" data-detail-replay="'+esc(run.job_id)+'" '+(run.state==='succeeded'?'':'disabled')+'>'+icon('play_arrow')+'Phát lại sơ đồ</button></div><hr class="detail-divider"><h3 class="detail-title">Artifacts</h3>'+((run.artifacts||[]).map(a=>'<div class="artifact-item"><strong>'+esc(a.name)+'</strong><br><small>'+esc(a.size_bytes)+' B · '+esc(a.status)+'<br>SHA-256 '+esc(a.sha256)+'</small><div class="inline-actions"><button class="art-dl-btn button small" data-run="'+esc(run.job_id)+'" data-art="'+esc(a.artifact_id)+'">Tải và kiểm SHA</button><span id="art-'+esc(a.artifact_id)+'"></span></div></div>').join('')||'<p class="section-note">Không có artifact.</p>')+details(run,'JSON của lượt chạy')+details(m||null,'Metrics và provenance');
      box.querySelectorAll('.art-dl-btn').forEach(b=>b.addEventListener('click',()=>ctx.downloadArtifact(b.dataset.run,b.dataset.art)));openDialog('history-detail-dialog');
    }
    function sample(pts,t){let total=0;const seg=pts.slice(1).map((p,i)=>{const a=pts[i],len=Math.hypot(p[0]-a[0],p[1]-a[1]);total+=len;return {a,p,len};});let d=t*total;for(const s of seg){if(d<=s.len||s===seg[seg.length-1]){const x=s.len?d/s.len:0;return [s.a[0]+(s.p[0]-s.a[0])*x,s.a[1]+(s.p[1]-s.a[1])*x];}d-=s.len;}return pts[0];}
    function tick(ts){const dt=prevTs?Math.min(.05,(ts-prevTs)/1000):0;prevTs=ts;const moving=state.screen==='overview'&&V.animationAllowed(state,focusRun());if(moving&&!packets.length)drawTopology();$('ov-packets').style.visibility=moving?'visible':'hidden';svg.dataset.animating=String(moving);if(moving)packets.forEach(p=>{p.t=(p.t+p.speed*dt)%1;const [x,y]=sample(p.route,p.t);p.el.setAttribute('cx',x.toFixed(1));p.el.setAttribute('cy',y.toFixed(1));});}
    function openDialog(id){const dialog=$(id);if(!dialog.open)dialog.showModal();}
    all('[data-close]').forEach(b=>b.addEventListener('click',()=>$(b.dataset.close).close()));
    $('btn-testbed-dialog').addEventListener('click',()=>{renderOverview();openDialog('testbed-dialog');});$('btn-new-config-dialog').addEventListener('click',()=>openDialog('new-config-dialog'));$('btn-network-dialog').addEventListener('click',()=>{renderCompare();renderButtons();openDialog('network-dialog');});$('btn-audit-dialog').addEventListener('click',()=>{renderCompare();openDialog('audit-dialog');});
    $('op-confirm-chk').addEventListener('change',renderButtons);$('hist-filter-state').addEventListener('change',renderHistory);
    for(const id of ['cmp-run-a','cmp-run-b'])$(id).addEventListener('change',()=>{renderButtons();$('cmp-tv3').classList.add('hidden');const a=state.runs.find(r=>r.job_id===$('cmp-run-a').value),b=state.runs.find(r=>r.job_id===$('cmp-run-b').value);renderCompareTable(a,b);});
    $('mon-select-run').addEventListener('change',async e=>{state.monitorRunId=e.target.value;const run=monitorRun();await Promise.all([ctx.loadMetrics(run),ctx.loadTv3(run)]);renderMonitor();});$('btn-mon-refresh').addEventListener('click',async()=>{const run=monitorRun();await Promise.all([ctx.loadMetrics(run,true),ctx.loadTv3(run)]);renderMonitor();});
    all('[data-chart-metric]').forEach(b=>b.addEventListener('click',()=>{state.chartMetric=b.dataset.chartMetric;renderLatencyChart();}));
    document.addEventListener('click',async e=>{const go=e.target.closest('[data-go]');if(go)ctx.switchScreen(go.dataset.go);const detail=e.target.closest('[data-detail-run]');if(detail)ctx.showHistoryDetail(detail.dataset.detailRun);const replay=e.target.closest('[data-detail-replay]');if(replay){const r=state.runs.find(x=>x.job_id===replay.dataset.detailReplay);if(!r||r.state!=='succeeded')return;state.viewMode='REPLAY';state.replayRunId=r.job_id;await Promise.all([ctx.loadMetrics(r),ctx.loadTv3(r)]);$('history-detail-dialog').close();ctx.switchScreen('overview');}});
    window.addEventListener('hashchange',()=>{const value=location.hash.slice(1);if(['overview','experiment','monitor','compare','history'].includes(value)&&value!==state.screen)ctx.switchScreen(value);});
    return {renderConn,renderBanner,renderButtons,renderOverview,renderExperiment,renderDraft,renderMonitor,renderCompare,renderCompareTable,renderOffline,renderHistory,showHistoryDetail,tick,closeInspector};
  }};
})(window);
