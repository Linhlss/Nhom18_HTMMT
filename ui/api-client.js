/* HTTP/SSE client for the TV2 web backend (/api/v1). Shared by he_thong/index.html and Node tests.
   The token is passed in memory by the caller; this module never persists or logs it. */
(function (root) {
  "use strict";

  class ApiError extends Error {
    constructor(status, code, message, requestId, details) {
      super(message || code || "HTTP " + status);
      this.name = "ApiError";
      this.status = status;          // 0 means the request never got an HTTP response
      this.code = code || (status ? "http_" + status : "network_error");
      this.requestId = requestId || null;
      this.details = details === undefined ? null : details;
    }
    // A retry with the same Idempotency-Key is safe and useful only when the outcome is unknown.
    get outcomeUnknown() { return this.status === 0 || this.status >= 500; }
  }

  function webCrypto() {
    if (root.crypto && root.crypto.subtle) return root.crypto;
    return require("node:crypto").webcrypto;
  }

  function newKey() {
    const c = webCrypto();
    if (c.randomUUID) return c.randomUUID();
    return Date.now().toString(16) + "-" + Math.random().toString(16).slice(2);
  }

  async function sha256Hex(buffer) {
    const digest = await webCrypto().subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
  }

  /* One Idempotency-Key per user intent: retrying the same intent (same name + payload) after an
     unknown outcome reuses the key, so the backend returns the original job instead of a new one. */
  class IntentKeys {
    constructor() { this.pending = new Map(); }
    keyFor(intent, payload) {
      const body = JSON.stringify(payload);
      const prior = this.pending.get(intent);
      if (prior && prior.body === body) return prior.key;
      const key = newKey();
      this.pending.set(intent, { key, body });
      return key;
    }
    settle(intent) { this.pending.delete(intent); }
  }

  /* Incremental text/event-stream parser. Returns complete events and the unparsed remainder. */
  function parseSse(buffer) {
    const events = [];
    const normalized = buffer.replace(/\r\n?/g, "\n");
    const blocks = normalized.split("\n\n");
    const rest = blocks.pop();
    for (const block of blocks) {
      let id = null, type = "message";
      const data = [];
      for (const line of block.split("\n")) {
        if (!line || line.startsWith(":")) continue;
        const colon = line.indexOf(":");
        const field = colon < 0 ? line : line.slice(0, colon);
        let value = colon < 0 ? "" : line.slice(colon + 1);
        if (value.startsWith(" ")) value = value.slice(1);
        if (field === "id") id = value;
        else if (field === "event") type = value;
        else if (field === "data") data.push(value);
      }
      if (id === null && !data.length) continue;  // heartbeat comment only
      events.push({ id, type, data: data.join("\n") });
    }
    return { events, rest };
  }

  function createClient(options) {
    options = options || {};
    const fetchImpl = options.fetch || root.fetch.bind(root);
    let baseUrl = (options.baseUrl || "").replace(/\/+$/, "");
    let token = options.token || "";

    function headers() {
      const h = {};
      if (token) h.Authorization = "Bearer " + token;
      return h;
    }

    async function failure(response) {
      let body = null;
      try { body = await response.json(); } catch (_) { /* non-JSON error body */ }
      const e = body && body.error ? body.error : {};
      return new ApiError(response.status, e.code, e.message, e.request_id || response.headers.get("X-Request-ID"), e.details);
    }

    async function request(method, path, opts) {
      opts = opts || {};
      const init = { method, headers: headers(), signal: opts.signal };
      if (opts.body !== undefined) {
        init.body = JSON.stringify(opts.body);
        init.headers["Content-Type"] = "application/json";
      }
      if (opts.idempotencyKey) init.headers["Idempotency-Key"] = opts.idempotencyKey;
      let response;
      try {
        response = await fetchImpl(baseUrl + path, init);
      } catch (error) {
        if (error && error.name === "AbortError") throw error;
        throw new ApiError(0, "network_error", "Không kết nối được tới backend (" + ((error && error.message) || error) + ")");
      }
      if (!response.ok) throw await failure(response);
      if (opts.raw) return response;
      return response.status === 204 ? null : response.json();
    }

    const enc = encodeURIComponent;
    return {
      ApiError,
      setBaseUrl(url) { baseUrl = (url || "").replace(/\/+$/, ""); },
      setToken(value) { token = value || ""; },
      get baseUrl() { return baseUrl; },
      get hasToken() { return Boolean(token); },
      request,

      live: () => request("GET", "/health/live"),
      ready: () => request("GET", "/health/ready"),
      networkStatus: () => request("GET", "/network/status"),
      topology: () => request("GET", "/topology"),

      validateConfig: (cfg) => request("POST", "/configs/validate", { body: cfg }),
      saveConfig: (cfg) => request("POST", "/configs", { body: cfg }),
      listConfigs: () => request("GET", "/configs"),
      getConfig: (id) => request("GET", "/configs/" + enc(id)),

      startRun: (body, key) => request("POST", "/runs", { body, idempotencyKey: key }),
      listRuns: () => request("GET", "/runs"),
      getRun: (id) => request("GET", "/runs/" + enc(id)),
      cancelRun: (id) => request("POST", "/runs/" + enc(id) + "/cancel", { body: {} }),
      artifacts: (id) => request("GET", "/runs/" + enc(id) + "/artifacts"),
      metrics: (id) => request("GET", "/runs/" + enc(id) + "/metrics"),
      telemetry: (id) => request("GET", "/runs/" + enc(id) + "/telemetry"),
      alerts: (id) => request("GET", "/runs/" + enc(id) + "/alerts"),
      recommendations: (id) => request("GET", "/runs/" + enc(id) + "/recommendations"),
      compare: (runA, runB) => request("POST", "/compare", { body: { run_a_id: runA, run_b_id: runB } }),

      networkStart: (body, key) => request("POST", "/network/start", { body, idempotencyKey: key }),
      networkStop: (body, key) => request("POST", "/network/stop", { body, idempotencyKey: key }),
      networkVerify: (body, key) => request("POST", "/network/verify", { body, idempotencyKey: key }),
      decision: (body, key) => request("POST", "/network/decisions", { body, idempotencyKey: key }),
      listOperations: () => request("GET", "/operations"),
      getOperation: (id) => request("GET", "/operations/" + enc(id)),
      acknowledgeRecovery: (id, body) => request("POST", "/jobs/" + enc(id) + "/recovery-acknowledgement", { body }),

      /* Download verified bytes and re-check SHA-256 against the manifest and the response header. */
      async downloadArtifact(artifact) {
        const response = await request("GET", "/artifacts/" + enc(artifact.artifact_id), { raw: true });
        const buffer = await response.arrayBuffer();
        const actual = await sha256Hex(buffer);
        const header = response.headers.get("X-Artifact-SHA256");
        return { buffer, sha256: actual, headerSha256: header, mediaType: artifact.media_type, name: artifact.name,
                 verified: actual === artifact.sha256 && (!header || header === actual) };
      },

      /* SSE over fetch so the Bearer header can be sent (native EventSource cannot).
         Resumes after the last seen id; reconnects with backoff until stop() is called. */
      streamEvents(params) {
        let cursor = Number(params.cursor || 0);
        let controller = null, stopped = false, attempt = 0;
        const notify = (status, detail) => params.onStatus && params.onStatus(status, detail);
        async function once() {
          controller = new AbortController();
          const query = "?cursor=" + cursor + (params.runId ? "&run_id=" + enc(params.runId) : "");
          const response = await request("GET", "/events" + query, { raw: true, signal: controller.signal });
          notify("open");
          attempt = 0;
          const reader = response.body.getReader();
          const decoder = new TextDecoder();
          let buffer = "";
          for (;;) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const parsed = parseSse(buffer);
            buffer = parsed.rest;
            notify("alive");
            for (const ev of parsed.events) {
              if (ev.id !== null && /^\d+$/.test(ev.id)) cursor = Number(ev.id);
              let data;
              try { data = JSON.parse(ev.data); } catch (_) { data = ev.data; }
              params.onEvent({ id: ev.id === null ? null : Number(ev.id), type: ev.type, data });
            }
          }
        }
        (async () => {
          while (!stopped) {
            try {
              await once();
              if (!stopped) notify("closed");
            } catch (error) {
              if (stopped || (error && error.name === "AbortError")) break;
              notify("error", error);
              if (error instanceof ApiError && [401, 403, 404, 422].includes(error.status)) { stopped = true; break; }
            }
            if (stopped) break;
            attempt += 1;
            await new Promise((resolve) => setTimeout(resolve, Math.min(10000, 500 * 2 ** Math.min(attempt, 5))));
          }
        })();
        return {
          stop() { stopped = true; if (controller) controller.abort(); },
          get cursor() { return cursor; },
        };
      },
    };
  }

  const api = { ApiError, IntentKeys, createClient, parseSse, sha256Hex, newKey };
  root.N18Api = api;
  if (typeof module !== "undefined") module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
