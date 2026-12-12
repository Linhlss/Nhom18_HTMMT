(function () {
    "use strict";
    const EMPTY = "Chưa có dữ liệu";
    const TERMINAL = ["succeeded", "failed", "cancelled"];
    const ACTIVE = ["queued", "preparing", "running", "cancelling", "finalizing", "recovery_required"];
    const LS = { base: "n18_api_base_url", actor: "n18_actor", activeRun: "n18_active_run_id" };

    const lsGet = (k) => { try { return localStorage.getItem(k); } catch (_) { return null; } };
    const lsSet = (k, v) => { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (_) {} };
    const $ = (id) => document.getElementById(id);
    const esc = (v) => String(v === null || v === undefined ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    const short = (v, n = 12) => (v ? String(v).slice(0, n) : "—");
    const fmt = (v, unit = "", d = 2) => (v === null || v === undefined || !Number.isFinite(Number(v)) ? EMPTY : `${Number(v).toFixed(d)}${unit ? " " + unit : ""}`);
    const describeError = (e) => e && e.status !== undefined
      ? `${e.status || "mạng"} ${e.code}: ${e.message}${e.requestId ? " (request_id " + e.requestId + ")" : ""}`
      : String(e && e.message || e);

    const defaultApiPort = location.port === "8080" ? 18080 : 8080;
    const client = N18Api.createClient({ baseUrl: lsGet(LS.base) || `http://127.0.0.1:${defaultApiPort}/api/v1` });
    const intents = new N18Api.IntentKeys();

    const state = {
      screen: "overview",
      conn: { status: "unconfigured", message: "Chưa nhập token." },
      actor: lsGet(LS.actor) || "operator",
      network: null,
      runs: [], configs: [], operations: [],
      metrics: {}, tv3: {},
      activeRunId: lsGet(LS.activeRun),
      selectedConfigId: null, configInfo: {},
      draft: { template: "smoke-c1-a1.json", flows: 1, validated: null, body: null },
      viewMode: "LIVE", replayRunId: null,
      paused: false, selectedItem: { kind: "link", id: "l1-s1" },
      stream: null, streamStatus: "idle", lastAlive: 0,
      lastOperation: null, busy: {},
      offline: { a: null, b: null },
    };

    // ------------------------------------------------------------------ helpers
    function toast(msg) {
      const el = $("toast");
      el.textContent = msg;
      el.classList.remove("hidden");
      clearTimeout(el._t);
      el._t = setTimeout(() => el.classList.add("hidden"), 4500);
    }
    function requireReady() {
      if (state.conn.status === "ready") return true;
      toast("Chưa kết nối backend. Mở 'Kết nối backend' và nhập token.");
      return false;
    }
    async function guarded(name, fn) {
      if (state.busy[name]) return;
      state.busy[name] = true;
      renderButtons();
      try { await fn(); } finally { state.busy[name] = false; renderButtons(); }
    }
    const runConcurrency = (r) => r && r.payload && r.payload.config ? r.payload.config.workload.concurrency : null;
    const runConfigId = (r) => r && r.payload && r.payload.config ? r.payload.config.config_id : null;
    const activeRun = () => state.runs.find((r) => r.job_id === state.activeRunId) || null;
    const latestSucceeded = () => state.runs.find((r) => r.state === "succeeded") || null;
    function focusRun() { return N18View.resolveRun(state); }
    const metricsData = (r) => { const m = r && state.metrics[r.job_id]; return m && m.data_status === "ready" ? m : null; };

    // ------------------------------------------------------------------ data loading
    async function refreshNetwork() {
      try { state.network = await client.networkStatus(); } catch (e) { state.network = null; handleConnError(e); }
    }
    async function refreshRuns() {
      const res = await client.listRuns();
      state.runs = res.runs;
      const followed = N18View.followRun(state.runs, state.activeRunId);
      if (followed !== state.activeRunId) setActiveRun(followed);
      return res.event_cursor;
    }
    async function refreshConfigs() { state.configs = (await client.listConfigs()).configs; }
    async function refreshOperations() { state.operations = (await client.listOperations()).operations; }

    async function loadMetrics(run, force) {
      if (!run || (!force && state.metrics[run.job_id] && state.metrics[run.job_id].data_status === "ready")) return;
      try { state.metrics[run.job_id] = await client.metrics(run.job_id); }
      catch (e) { state.metrics[run.job_id] = { data_status: "error", error: describeError(e) }; }
    }
    async function loadTv3(run) {
      if (!run) return;
      const out = {};
      for (const kind of ["telemetry", "alerts", "recommendations"]) {
        try { out[kind] = await client[kind](run.job_id); }
        catch (e) { out[kind] = { data_status: "error", reason: describeError(e), data: null }; }
      }
      state.tv3[run.job_id] = out;
    }

    async function loadAll() {
      const cursor = await refreshRuns();
      await Promise.all([refreshNetwork(), refreshConfigs(), refreshOperations()]);
      const recent = state.runs.filter((r) => r.state === "succeeded").slice(0, 10);
      await Promise.all(recent.map((r) => loadMetrics(r)));
      await loadTv3(focusRun());
      state.snapshotAt = Date.now();
      startStream(cursor);
      renderAll();
    }

    function handleConnError(e) {
      if (!e || e.status === undefined) return;
      if (e.status === 401) setConn("unauthorized", "Token sai hoặc thiếu (401).");
      else if (e.status === 403) setConn("forbidden", "Origin/host bị từ chối (403). Thêm origin của trang này vào NHOM18_ORIGINS.");
      else if (e.status === 0) setConn("unreachable", "Không tới được API. Kiểm tra SSH tunnel và dịch vụ nhom18-api.");
    }
    function setConn(status, message) {
      state.conn = { status, message };
      renderConn();
      renderBanner();
    }

    const RECONNECT_MIN_MS = 15000;
    async function connect() {
      // One check at a time; SSE "open" and the periodic retry both come through here.
      if (state.connecting) return;
      state.connecting = true;
      state.lastReconnect = Date.now();
      setConn("checking", "Đang kiểm tra /health/ready...");
      try {
        const ready = await client.ready();
        setConn("ready", `Sẵn sàng. Worker ${short(ready.worker && ready.worker.worker_id, 8)}, cursor ${ready.event_cursor}.`);
        await loadAll();
      } catch (e) {
        if (e.status === 503) {
          // Read-only history still works when the worker is down.
          setConn("degraded", `Backend trả 503 ${e.code}: ${e.message}. Có thể xem lịch sử; thao tác mới sẽ bị từ chối.`);
          try { await loadAll(); } catch (_) {}
        } else {
          handleConnError(e);
          if (!["unauthorized", "forbidden", "unreachable"].includes(state.conn.status)) setConn("error", describeError(e));
        }
      } finally {
        state.connecting = false;
      }
      $("api-check-result").textContent = state.conn.message;
    }
    function reconnectDue() {
      return ["unreachable", "degraded"].includes(state.conn.status) && !state.connecting && Date.now() - (state.lastReconnect || 0) >= RECONNECT_MIN_MS;
    }

    // ------------------------------------------------------------------ SSE
    function startStream(cursor) {
      if (state.stream) state.stream.stop();
      state.stream = client.streamEvents({
        cursor,
        onStatus: (s, err) => {
          state.streamStatus = s;
          if (s === "open" || s === "alive") {
            state.lastAlive = Date.now();
            if (s === "open" && reconnectDue()) connect();
          }
          if (s === "error") handleConnError(err);
          renderBanner();
        },
        onEvent: onEvent,
      });
    }

    let refreshTimer = null;
    function onEvent(ev) {
      const data = ev.data || {};
      const job = data.data && data.data.job_id && data.data.state ? data.data : null;
      if (job) upsertJob(job);
      clearTimeout(refreshTimer);
      refreshTimer = setTimeout(async () => {
        try {
          if (!job) { await refreshRuns(); await refreshOperations(); }
          const kind = job ? job.kind : null;
          if (kind && kind !== "run") { await refreshOperations(); await refreshNetwork(); }
          if (kind === "run" && TERMINAL.includes(job.state)) {
            await loadMetrics(job, true);
            await loadTv3(job);
            await refreshNetwork();
          }
          if (kind === "run" && job.state === "preparing") await refreshNetwork();
        } catch (e) { handleConnError(e); }
        renderAll();
      }, 150);
      renderAll();
    }
    function upsertJob(job) {
      const list = job.kind === "run" ? state.runs : state.operations;
      const i = list.findIndex((j) => j.job_id === job.job_id);
      if (i >= 0) list[i] = Object.assign({}, list[i], job); else list.unshift(job);
      if (job.kind === "run" && !TERMINAL.includes(job.state) && !state.activeRunId) setActiveRun(job.job_id);
      if (state.lastOperation && state.lastOperation.job_id === job.job_id) state.lastOperation = job;
    }
    function setActiveRun(id) { state.activeRunId = id; lsSet(LS.activeRun, id); }

    // ------------------------------------------------------------------ actions
    function networkGuard() {
      const n = state.network;
      if (!n || !n.available) { toast("Testbed chưa chạy. Khởi động testbed ở màn hình Tổng quan."); return null; }
      return { expected_session_id: n.session_id, expected_network_config_hash: n.config_hash };
    }
    async function submitOperation(intent, call, body, label) {
      const key = intents.keyFor(intent, body);
      try {
        const job = await call(body, key);
        intents.settle(intent);
        state.lastOperation = job;
        upsertJob(job);
        toast(`${label}: backend đã ghi nhận (${job.replayed ? "trả lại job cũ" : "job mới"} ${short(job.job_id, 8)}). Theo dõi trạng thái trong nhật ký.`);
      } catch (e) {
        if (!e.outcomeUnknown) intents.settle(intent);
        toast(`${label} bị từ chối — ${describeError(e)}${e.outcomeUnknown ? ". Bấm lại sẽ dùng cùng Idempotency-Key." : ""}`);
        handleConnError(e);
      }
      renderAll();
    }

    const actions = {
      tbStart: () => guarded("tb", async () => {
        if (!requireReady()) return;
        await submitOperation("net-start", client.networkStart, { profile: $("tb-profile").value, actor: state.actor }, "Khởi động testbed");
      }),
      tbStop: () => guarded("tb", async () => {
        if (!requireReady()) return;
        const n = state.network;
        if (!n || !n.available) { toast("Testbed không chạy."); return; }
        const btn = $("btn-tb-stop");
        if (!btn.dataset.armed) {
          btn.dataset.armed = "1"; btn.textContent = "Bấm lần nữa để dừng";
          setTimeout(() => { delete btn.dataset.armed; btn.textContent = "Dừng"; }, 5000);
          return;
        }
        delete btn.dataset.armed; btn.textContent = "Dừng";
        await submitOperation("net-stop", client.networkStop, { expected_session_id: n.session_id, expected_network_config_hash: n.config_hash, actor: state.actor }, "Dừng testbed");
      }),
      decision: (decision) => guarded("op", async () => {
        if (!requireReady()) return;
        const g = networkGuard(); if (!g) return;
        const confirmed = $("op-confirm-chk").checked;
        if (decision === "apply" && !confirmed) { toast("Cần tick xác nhận trước khi Apply."); return; }
        const body = Object.assign({}, g, { actor: state.actor, profile: $("op-target-profile").value, decision, confirmed });
        await submitOperation("decision-" + decision, client.decision, body, decision === "apply" ? "Apply" : "Ignore");
        $("op-confirm-chk").checked = false;
      }),
      verify: () => guarded("op", async () => {
        if (!requireReady()) return;
        const g = networkGuard(); if (!g) return;
        await submitOperation("net-verify", client.networkVerify, Object.assign({}, g, { actor: state.actor }), "Verify mạng");
      }),
      startRun: () => guarded("run", async () => {
        if (!requireReady()) return;
        const g = networkGuard(); if (!g) return;
        if (!state.selectedConfigId) { toast("Chọn một cấu hình đã lưu."); return; }
        const body = Object.assign({ config_record_id: state.selectedConfigId, profile: state.network.profile }, g);
        const key = intents.keyFor("start-run", body);
        try {
          const job = await client.startRun(body, key);
          intents.settle("start-run");
          setActiveRun(job.job_id);
          upsertJob(job);
          toast(job.replayed ? `Yêu cầu trùng: backend trả lại run ${short(job.job_id, 8)} đã có.` : `Đã ghi nhận run ${short(job.job_id, 8)} (HTTP 202).`);
        } catch (e) {
          if (!e.outcomeUnknown) intents.settle("start-run");
          toast(`Start bị từ chối — ${describeError(e)}${e.outcomeUnknown ? ". Bấm lại sẽ dùng cùng Idempotency-Key." : ""}`);
          handleConnError(e);
        }
        renderAll();
      }),
      cancelRun: () => guarded("cancel", async () => {
        const r = activeRun(); if (!r || !requireReady()) return;
        try { upsertJob(await client.cancelRun(r.job_id)); toast("Đã gửi yêu cầu huỷ. Run chỉ thành cancelled sau khi worker dọn xong."); }
        catch (e) { toast("Huỷ thất bại — " + describeError(e)); }
        renderAll();
      }),
      acknowledge: () => guarded("ack", async () => {
        const r = activeRun(); if (!r || !requireReady()) return;
        if (!$("exp-recovery-chk").checked) { toast("Tick xác nhận đã kiểm tra trong VM."); return; }
        try { await client.acknowledgeRecovery(r.job_id, { actor: state.actor, confirmed: true }); toast("Đã gửi xác nhận phục hồi."); await refreshRuns(); }
        catch (e) { toast("Xác nhận thất bại — " + describeError(e)); }
        renderAll();
      }),
    };

    // ---- config draft
    const templateCache = {};
    async function loadTemplate(name) {
      if (templateCache[name]) return JSON.parse(JSON.stringify(templateCache[name]));
      const res = await fetch("../workload/configs/" + encodeURIComponent(name), { cache: "no-store" });
      if (!res.ok) throw new Error(`Không đọc được mẫu ${name} (HTTP ${res.status}). Hãy phục vụ trang từ gốc repo.`);
      templateCache[name] = await res.json();
      return JSON.parse(JSON.stringify(templateCache[name]));
    }
    async function draftBody() {
      const cfg = await loadTemplate(state.draft.template);
      cfg.workload.concurrency = state.draft.flows;
      cfg.config_id = $("new-config-id").value.trim();
      return cfg;
    }
    async function resetDraftId() {
      try {
        const t = await loadTemplate(state.draft.template);
        $("new-config-id").value = `${t.config_id.replace(/_v\d+$/, "")}_c${state.draft.flows}`.slice(0, 64);
      } catch (e) { $("new-validate-result").textContent = e.message; }
      state.draft.validated = null;
      renderDraft();
    }
    function loadLine(v) {
      const o = v.offered_load_app_mbps || {};
      return `c2s ${fmt(o.client_to_server_mbps, "Mbit/s", 3)} • s2c ${fmt(o.server_to_client_mbps, "Mbit/s", 3)}`;
    }
    async function validateDraft() {
      if (!requireReady()) return;
      try {
        const body = await draftBody();
        const v = await client.validateConfig(body);
        state.draft.validated = v; state.draft.body = body;
        $("new-validate-result").innerHTML =
          `<div class="kv"><span>Hợp lệ</span><span>có</span></div>
           <div class="kv"><span>workload hash</span><span>${esc(short(v.workload_config_hash, 16))}</span></div>
           <div class="kv"><span>Tải đưa vào (ứng dụng)</span><span>${esc(loadLine(v))}</span></div>
           <div class="kv"><span>Cửa sổ</span><span>warmup ${esc(body.execution.warmup_sec)} s + đo ${esc(body.execution.duration_sec)} s</span></div>
           <div class="kv"><span>Luồng</span><span>${esc(v.flows.map((f) => f.client.name + "→" + f.server.name).join(", "))}</span></div>`;
      } catch (e) {
        state.draft.validated = null;
        const details = e.details ? (Array.isArray(e.details) ? e.details.map((d) => d.message || d).join("; ") : JSON.stringify(e.details)) : "";
        $("new-validate-result").innerHTML = `<b class="error-text">Không hợp lệ:</b> ${esc(e.message)} ${esc(details)}`;
      }
      renderDraft();
    }
    async function saveDraft() {
      if (!requireReady() || !state.draft.validated) return;
      try {
        const rec = await client.saveConfig(state.draft.body);
        await refreshConfigs();
        state.selectedConfigId = rec.config_record_id;
        toast(`Đã lưu ${rec.config_id} v${rec.version}.`);
        state.draft.validated = null;
        $("new-validate-result").textContent = "Đã lưu. Có thể tạo cấu hình khác.";
      } catch (e) { toast("Lưu thất bại — " + describeError(e)); }
      renderAll();
    }
    async function describeConfig(rec) {
      if (!rec || state.configInfo[rec.config_record_id] || state.conn.status !== "ready") return;
      try { state.configInfo[rec.config_record_id] = await client.validateConfig(rec.config); }
      catch (e) { state.configInfo[rec.config_record_id] = { error: describeError(e) }; }
      renderExperiment();
    }

    // ---- compare
    async function runCompare() {
      if (!requireReady()) return;
      const a = state.runs.find((r) => r.job_id === $("cmp-run-a").value);
      const b = state.runs.find((r) => r.job_id === $("cmp-run-b").value);
      if (!a || !b) { toast("Chọn đủ run A và run B."); return; }
      await Promise.all([loadMetrics(a), loadMetrics(b)]);
      renderCompareTable(a, b);
      const box = $("cmp-tv3");
      box.classList.remove("hidden");
      try {
        const res = await client.compare(a.job_id, b.job_id);
        box.style.backgroundColor = "#edf4f0";
        const note = res.validity?.pair_count === 1
          ? "Đã đối chiếu điều kiện mạng và tải. Kết quả của một cặp A/B."
          : "Đã đối chiếu điều kiện mạng và tải.";
        box.innerHTML = `<b>Kết quả đối chiếu</b><p>${note}</p><details><summary>Xem số liệu và đường đi</summary><pre class="whitespace-pre-wrap">${esc(JSON.stringify(res.data, null, 2))}</pre></details>`;
      } catch (e) {
        box.style.backgroundColor = "#fbf6eb";
        box.innerHTML = e.code === "dependency_unavailable"
          ? `<b>Chưa có kết luận so sánh</b>: ${esc(e.message)}. Bảng dưới chỉ là số đo workload, chưa phải kết luận so sánh.`
          : `<b>Không thể so sánh</b> — ${esc(describeError(e))}`;
      }
    }

    // ---- artifacts
    async function downloadArtifact(runId, artifactId) {
      const r = state.runs.find((x) => x.job_id === runId);
      const art = r && r.artifacts.find((a) => a.artifact_id === artifactId);
      if (!art) return;
      try {
        const res = await client.downloadArtifact(art);
        const out = $("art-" + artifactId);
        if (out) out.innerHTML = res.verified ? `<span class="success-text font-bold">SHA-256 khớp</span>` : `<span class="error-text font-bold">SHA-256 KHÔNG khớp (${esc(short(res.sha256, 16))})</span>`;
        if (!res.verified) { toast("Artifact không khớp manifest; không lưu file."); return; }
        const url = URL.createObjectURL(new Blob([res.buffer], { type: res.mediaType }));
        const a = document.createElement("a");
        a.href = url; a.download = art.name.split("/").pop();
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
      } catch (e) { toast("Tải artifact thất bại — " + describeError(e)); }
    }

    // Presentation only: network actions, HTTP/SSE, intents and artifact verification above are retained.
    const screenUI = N18Screens.create({state, client, $, esc, metricsData, focusRun, runConcurrency,
      runConfigId, loadMetrics, loadTv3, showHistoryDetail, downloadArtifact, openModal, switchScreen,
      tv3Summary: (run) => {
        if (!run) return '<p class="section-note">Chưa có lượt chạy để đánh giá.</p>';
        const data=state.tv3[run.job_id];
        if (!data) return '<p class="section-note">Đang chờ dữ liệu.</p>';
        return [ ['Cảnh báo',data.alerts], ['Khuyến nghị',data.recommendations] ].map(([label,res])=>{
          if (!res || res.data_status!=='ready') return '<p class="section-note"><strong>'+label+'</strong><br>'+esc(N18View.reason(res?.data_status))+(res?.reason?'<br>'+esc(res.reason):'')+'</p>';
          if (!Array.isArray(res.data)) return '<p class="section-note">Dữ liệu chưa đúng định dạng.</p>';
          if (!res.data.length) return '<p class="section-note">'+label+': không có mục cần xử lý.</p>';
          return '<div class="provider-items"><strong>'+label+'</strong>'+res.data.map(item=>'<details class="data-disclosure"><summary>'+esc(item.title||item.message||item.reason||item.code||'Xem chi tiết')+'</summary><pre>'+esc(JSON.stringify(item,null,2))+'</pre></details>').join('')+'</div>';
        }).join('');
      }
    });
    function renderConn(){ screenUI.renderConn(); }
    function renderBanner(){ screenUI.renderBanner(); }
    function renderButtons(){ screenUI.renderButtons(); }
    function renderOverview(){ screenUI.renderOverview(); }
    function renderExperiment(){ screenUI.renderExperiment(); }
    function renderDraft(){ screenUI.renderDraft(); }
    function renderMonitor(){ screenUI.renderMonitor(); }
    function renderCompare(){ screenUI.renderCompare(); }
    function renderCompareTable(a,b){ screenUI.renderCompareTable(a,b); }
    function renderOffline(){ screenUI.renderOffline(); }
    function renderHistory(){ screenUI.renderHistory(); }
    async function showHistoryDetail(id){
      const run=state.runs.find(r=>r.job_id===id); if(!run)return;
      if(['succeeded','failed'].includes(run.state))await loadMetrics(run);
      screenUI.showHistoryDetail(run,state.metrics[run.job_id]);renderHistory();
    }
    function renderAll(){
      renderConn();renderBanner();
      ({overview:renderOverview,experiment:renderExperiment,monitor:renderMonitor,compare:renderCompare,history:renderHistory}[state.screen]||renderOverview)();
      renderButtons();
    }
    function switchScreen(screen){
      if(!['overview','experiment','monitor','compare','history'].includes(screen))screen='overview';
      state.screen=screen;screenUI.closeInspector();
      ['overview','experiment','monitor','compare','history'].forEach(name=>{
        $('screen-'+name).classList.toggle('hidden',name!==screen);
        const button=$('tab-'+name);button.classList.toggle('active',name===screen);
        if(name===screen)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');
      });
      $('btn-ov-pause').style.visibility=screen==='overview'?'visible':'hidden';
      document.title=$('tab-'+screen).getAttribute('aria-label')+' · N18 NetLab';
      if(location.hash.slice(1)!==screen)location.hash=screen;
      renderAll();window.scrollTo({top:0,behavior:'instant'});
    }
    function tick(timestamp){ screenUI.tick(timestamp);requestAnimationFrame(tick); }

    // ------------------------------------------------------------------ modal + events
    function openModal() {
      $("api-base-url").value = client.baseUrl;
      $("api-actor").value = state.actor;
      $("api-check-result").textContent = state.conn.message;
      $("api-modal").classList.remove("hidden");
      $("api-token").focus();
    }
    function setActor(v) {
      v = (v || "").trim().slice(0, 64);
      if (!v) return;
      state.actor = v; lsSet(LS.actor, v);
    }

    document.querySelectorAll(".nav-tab").forEach((b) => b.addEventListener("click", () => switchScreen(b.dataset.screen)));
    $("btn-open-api-modal").addEventListener("click", openModal);
    $("btn-close-api-modal").addEventListener("click", () => $("api-modal").classList.add("hidden"));
    $("api-modal").addEventListener("keydown", (e) => { if (e.key === "Escape") $("api-modal").classList.add("hidden"); });
    $("btn-save-api-cfg").addEventListener("click", async () => {
      const url = $("api-base-url").value.trim();
      client.setBaseUrl(url); lsSet(LS.base, url);
      const tok = $("api-token").value.trim();
      if (tok) client.setToken(tok);
      $("api-token").value = "";
      setActor($("api-actor").value);
      await connect();
      if (state.conn.status === "ready" || state.conn.status === "degraded") $("api-modal").classList.add("hidden");
    });
    $("btn-banner-retry").addEventListener("click", connect);
    $("btn-exit-replay").addEventListener("click", () => { state.viewMode = "LIVE"; state.replayRunId = null; loadTv3(focusRun()).then(renderAll); renderAll(); });
    $("btn-ov-pause").addEventListener("click", () => { state.paused = !state.paused; renderAll(); });
    $("btn-ov-refresh").addEventListener("click", () => (state.conn.status === "unconfigured" ? openModal() : connect()));
    $("btn-tb-start").addEventListener("click", actions.tbStart);
    $("btn-tb-stop").addEventListener("click", actions.tbStop);

    $("exp-config-select").addEventListener("change", (e) => { state.selectedConfigId = e.target.value || null; renderAll(); });
    $("btn-exp-start").addEventListener("click", actions.startRun);
    $("btn-exp-cancel").addEventListener("click", actions.cancelRun);
    $("btn-exp-recovery").addEventListener("click", actions.acknowledge);
    $("new-template").addEventListener("change", (e) => { state.draft.template = e.target.value; resetDraftId(); });
    document.querySelectorAll(".new-flow-btn").forEach((b) => b.addEventListener("click", () => { state.draft.flows = Number(b.dataset.flows); resetDraftId(); }));
    $("new-config-id").addEventListener("input", () => { state.draft.validated = null; renderDraft(); });
    $("btn-new-validate").addEventListener("click", validateDraft);
    $("btn-new-save").addEventListener("click", saveDraft);

    $("op-actor").addEventListener("change", (e) => setActor(e.target.value));
    $("btn-op-apply").addEventListener("click", () => actions.decision("apply"));
    $("btn-op-ignore").addEventListener("click", () => actions.decision("ignore"));
    $("btn-op-verify").addEventListener("click", actions.verify);
    $("btn-cmp-run").addEventListener("click", runCompare);
    ["a", "b"].forEach((side) => {
      $("cmp-file-" + side).addEventListener("change", (ev) => {
        const file = ev.target.files[0]; if (!file) return;
        const reader = new FileReader();
        reader.onload = () => {
          try { state.offline[side] = CsvPreview.parseCsv(String(reader.result), file.name); }
          catch (e) { state.offline[side] = null; toast(e.message); }
          renderOffline();
        };
        reader.readAsText(file);
      });
    });

    $("hist-search").addEventListener("input", renderHistory);
    $("hist-filter-profile").addEventListener("change", renderHistory);
    $("hist-tbody").addEventListener("click", async (e) => {
      const view = e.target.closest(".hist-view-btn"), replay = e.target.closest(".hist-replay-btn");
      if (view) showHistoryDetail(view.dataset.id);
      if (replay) {
        const r = state.runs.find((x) => x.job_id === replay.dataset.id);
        state.viewMode = "REPLAY"; state.replayRunId = r.job_id;
        await Promise.all([loadMetrics(r), loadTv3(r)]);
        switchScreen("overview");
        toast(`Đang phát lại số đo của run ${short(r.job_id, 12)}.`);
      }
    });

    setInterval(() => {
      if (state.screen === "experiment") renderExperiment();
      renderBanner();
      if (client.hasToken && reconnectDue()) connect();
    }, 1000);
    state.paused = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    resetDraftId();
    switchScreen(location.hash.slice(1) || "overview");
    requestAnimationFrame(tick);
    if (state.activeRunId) toast("Có run đang theo dõi từ lần trước. Nhập token để nối lại.");
  })();
