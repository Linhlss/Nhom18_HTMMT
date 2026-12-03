"use strict";
// Contract test for ui/api-client.js against a local Node HTTP stub (no backend/Mininet involved).
const assert = require("node:assert/strict");
const http = require("node:http");
const crypto = require("node:crypto");
const { createClient, IntentKeys, parseSse, ApiError } = require("../ui/api-client.js");

const TOKEN = "t".repeat(40);
const seen = [];
let eventsServed = 0;
const artifactBytes = Buffer.from("request_id,app_response_ms\n1,10.5\n");
const artifactSha = crypto.createHash("sha256").update(artifactBytes).digest("hex");

const server = http.createServer((req, res) => {
  let body = "";
  req.on("data", (c) => (body += c));
  req.on("end", () => {
    seen.push({ method: req.method, url: req.url, headers: req.headers, body });
    const json = (status, value) => { res.writeHead(status, { "Content-Type": "application/json", "X-Request-ID": "rq1" }); res.end(JSON.stringify(value)); };
    if (req.headers.authorization !== "Bearer " + TOKEN) return json(401, { error: { code: "unauthorized", message: "Bearer token required", request_id: "rq401", details: null } });
    if (req.url === "/api/v1/health/ready") return json(200, { status: "ready", event_cursor: 3 });
    if (req.url === "/api/v1/runs" && req.method === "POST") return json(202, { job_id: "a".repeat(32), state: "queued" });
    if (req.url === "/api/v1/network/decisions") return json(409, { error: { code: "busy", message: "An operation is active", request_id: "rq409", details: { job_id: "x" } } });
    if (req.url.startsWith("/api/v1/artifacts/")) {
      res.writeHead(200, { "Content-Type": "text/csv", "X-Artifact-SHA256": artifactSha });
      return res.end(artifactBytes);
    }
    if (req.url.startsWith("/api/v1/events")) {
      eventsServed += 1;
      res.writeHead(200, { "Content-Type": "text/event-stream" });
      const cursor = Number(new URL(req.url, "http://x").searchParams.get("cursor"));
      if (eventsServed === 1) {
        // Split a frame across writes to exercise buffering, then close to force a reconnect.
        res.write(": heartbeat\n\n");
        res.write('id: 4\nevent: running\ndata: {"job_id":"r1","type":"run');
        res.write('ning"}\n\nid: 5\nevent: finalizing\ndata: {"job_id":"r1"}\n\n');
        return res.end();
      }
      res.write(`id: ${cursor + 1}\nevent: succeeded\ndata: {"job_id":"r1"}\n\n`);
      return; // keep open until the client aborts
    }
    json(404, { error: { code: "not_found", message: "nope", request_id: "rq404" } });
  });
});

(async () => {
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const base = `http://127.0.0.1:${server.address().port}/api/v1`;

  // SSE parser handles CRLF, comments and partial frames.
  const p = parseSse(": hb\r\n\r\nid: 7\r\nevent: queued\r\ndata: {\"a\":1}\r\n\r\nid: 8\ndata: par");
  assert.deepEqual(p.events, [{ id: "7", type: "queued", data: '{"a":1}' }]);
  assert.equal(p.rest, "id: 8\ndata: par");

  // Missing token -> typed 401 error with request id.
  const anon = createClient({ baseUrl: base + "/" });
  await assert.rejects(anon.ready(), (e) => e instanceof ApiError && e.status === 401 && e.code === "unauthorized" && e.requestId === "rq401");

  const client = createClient({ baseUrl: base, token: TOKEN });
  assert.equal((await client.ready()).status, "ready");

  // Start sends JSON + Idempotency-Key; the same intent reuses its key until settled.
  const keys = new IntentKeys();
  const payload = { config_record_id: "1".repeat(32), profile: "A" };
  const k1 = keys.keyFor("start-run", payload);
  assert.equal(keys.keyFor("start-run", payload), k1);
  assert.notEqual(keys.keyFor("start-run", { ...payload, profile: "B" }), k1);
  const k2 = keys.keyFor("start-run", payload);
  await client.startRun(payload, k2);
  const post = seen.find((s) => s.url === "/api/v1/runs" && s.method === "POST");
  assert.equal(post.headers["idempotency-key"], k2);
  assert.equal(post.headers["content-type"], "application/json");
  assert.deepEqual(JSON.parse(post.body), payload);
  keys.settle("start-run");
  assert.notEqual(keys.keyFor("start-run", payload), k2);

  // Conflict keeps backend code/details; 409 is a known outcome (no blind retry).
  await assert.rejects(client.decision({ decision: "apply" }, "key-1"),
    (e) => e.status === 409 && e.code === "busy" && e.details.job_id === "x" && !e.outcomeUnknown);

  // Unreachable backend -> status 0, outcome unknown.
  const down = createClient({ baseUrl: "http://127.0.0.1:9/api/v1", token: TOKEN });
  await assert.rejects(down.ready(), (e) => e.status === 0 && e.outcomeUnknown);

  // Artifact bytes are re-hashed in the client.
  const art = await client.downloadArtifact({ artifact_id: "f".repeat(64), sha256: artifactSha, name: "requests.csv", media_type: "text/csv" });
  assert.equal(art.verified, true);
  const bad = await client.downloadArtifact({ artifact_id: "f".repeat(64), sha256: "0".repeat(64), name: "requests.csv", media_type: "text/csv" });
  assert.equal(bad.verified, false);

  // SSE: authorization header, partial frames, reconnect resumes after the last id.
  const got = [];
  const stream = client.streamEvents({ cursor: 3, runId: "r1", onEvent: (e) => got.push(e) });
  const deadline = Date.now() + 5000;
  while (got.length < 3 && Date.now() < deadline) await new Promise((r) => setTimeout(r, 25));
  stream.stop();
  assert.deepEqual(got.map((e) => [e.id, e.type]), [[4, "running"], [5, "finalizing"], [6, "succeeded"]]);
  assert.equal(got[0].data.type, "running");
  const evReqs = seen.filter((s) => s.url.startsWith("/api/v1/events"));
  assert.equal(evReqs[0].url, "/api/v1/events?cursor=3&run_id=r1");
  assert.equal(evReqs[1].url, "/api/v1/events?cursor=5&run_id=r1");
  assert.equal(evReqs[1].headers.authorization, "Bearer " + TOKEN);
  assert.equal(stream.cursor, 6);

  // Token never appears in a URL.
  assert(seen.every((s) => !s.url.includes(TOKEN)));
  server.closeAllConnections();
  server.close();
  console.log("UI API client contract tests passed");
})().catch((error) => { console.error(error); process.exit(1); });
