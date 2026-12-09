(() => {
  const get = id => document.getElementById(id);
  const dialog = get('route-lab');
  const rail = get('lab-time');
  const play = get('lab-play');
  let tracks = [], frame = 0, previous = 0;

  function pause() {
    cancelAnimationFrame(frame);
    frame = previous = 0;
    play.textContent = 'Phát hành trình';
  }
  function display() {
    const progress = Number(rail.value) / 1000;
    for (const t of tracks) {
      const step = Math.min(progress * 6, t.limit);
      const i = Math.floor(step), next = Math.min(i+1,6);
      const x = t.x[i] + (t.x[next]-t.x[i]) * (step-i);
      t.dot.setAttribute('cx',x);
      const blocked = t.limit < 6 && step >= t.limit;
      t.dot.setAttribute('fill',blocked ? '#ff856a' : '#d0ff86');
      t.status.textContent = blocked ? 'Dừng trước '+t.fault+' · tuyến cấu hình bị gián đoạn' :
        step === 6 ? 'Đã đến '+t.nodes[6] : 'Từ '+t.nodes[i]+' tới '+t.nodes[next];
    }
  }
  function rebuild() {
    pause();
    rail.value = 0;
    const client=get('lab-client').value, server=get('lab-server').value;
    const fault=get('lab-fault').value;
    tracks=[];
    const planes=get('lab-planes');
    planes.replaceChildren();
    for (const profile of ['A','B']) {
      const cfg={network:{clients:[{name:client}],servers:[{name:server}]},workload:{concurrency:1}};
      const [route]=N18View.routes({kind:'run',payload:{config:cfg,profile}});
      const nodes=[client,'gw','fw','leaf1',route.spine,'leaf2',server];
      if(get('lab-dir').value==='back')nodes.reverse();
      const x=nodes.map((_,i)=>32+i*96);
      const panel=document.createElement('section');
      panel.className='lab-plane';
      const symbols=nodes.map((node,i)=>{
        const color=node===fault?'#ff9279':node===route.spine?'#aedfc7':'#dfecdf';
        return '<g transform="translate('+x[i]+' 44)"><path d="M-17 -6 0 -14 17 -6 0 2Z" fill="'+color+'"/><path d="M-17 -6 0 2 0 10 -17 2Z" fill="#6e9e8b"/><path d="M0 2 17 -6 17 2 0 10Z" fill="#42917b"/><text y="33" text-anchor="middle" fill="white" font-family="monospace" font-size="14">'+node+'</text></g>';
      }).join('');
      panel.innerHTML='<strong>PROFILE '+profile+'</strong><svg viewBox="0 0 640 90" role="img" aria-label="Tuyến '+nodes.join(' → ')+'"><path d="M32 44H608" stroke="#76ba9e" stroke-width="3" stroke-dasharray="5 3"/>'+symbols+'<circle r="6" cy="44" stroke="#183a2e" stroke-width="2"/></svg><output></output>';
      planes.append(panel);
      const index=nodes.indexOf(fault);
      tracks.push({nodes,x,fault,limit:index<0?6:index-0.22,dot:panel.querySelector('circle'),status:panel.querySelector('output')});
    }
    get('lab-explain').textContent=client==='c2'?'Với c2, profile B chuyển tuyến qua spine2. Kéo thanh để so sánh cùng một chặng.':'Với c1, cả hai profile đều đi qua spine1. Chọn c2 để thấy sự khác biệt.';
    display();
  }
  function animate(now) {
    if(previous) rail.value = Math.min(1000,Number(rail.value)+(now-previous)/7);
    previous=now;
    display();
    if(Number(rail.value)>=1000)pause();
    else frame=requestAnimationFrame(animate);
  }
  get('open-lab').onclick=()=>{rebuild();dialog.showModal();};
  get('lab-close').onclick=()=>dialog.close();
  dialog.addEventListener('close',pause);
  dialog.querySelectorAll('select').forEach(s=>s.onchange=rebuild);
  rail.oninput=()=>{pause();display();};
  play.onclick=()=>{
    if(frame){pause();return;}
    if(Number(rail.value)>=1000)rail.value=0;
    play.textContent='Tạm dừng';
    frame=requestAnimationFrame(animate);
  };
})();
