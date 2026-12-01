/* Offline preview for the reference HTML. Acceptance uses the Python adapter and VM evidence. */
(function (root) {
  "use strict";
  function readCsv(text) {
    const rows = [];
    let row = [], value = "", quoted = false;
    text = text.replace(/^\uFEFF/, "");
    for (let index = 0; index < text.length; index++) {
      const char = text[index];
      if (char === '"') {
        if (quoted && text[index + 1] === '"') { value += '"'; index++; }
        else quoted = !quoted;
      } else if (char === ',' && !quoted) { row.push(value); value = ""; }
      else if ((char === '\n' || char === '\r') && !quoted) {
        if (char === '\r' && text[index + 1] === '\n') index++;
        row.push(value);
        if (row.some(item => item.trim())) rows.push(row);
        row = []; value = "";
      } else value += char;
    }
    if (quoted) throw new Error("CSV có dấu ngoặc kép chưa đóng.");
    if (value || row.length) { row.push(value); rows.push(row); }
    return rows;
  }
  function number(value) {
    if (value === undefined || value === null || String(value).trim() === "") return null;
    const result = Number(value);
    return Number.isFinite(result) ? result : null;
  }
  function mean(values) {
    const valid = values.filter(Number.isFinite);
    return valid.length ? valid.reduce((sum, value) => sum + value, 0) / valid.length : null;
  }
  function percentile(values, p) {
    const valid = values.filter(Number.isFinite).sort((a, b) => a - b);
    return valid.length ? valid[Math.ceil(p * valid.length / 100) - 1] : null;
  }
  function parseCsv(text, filename) {
    const input = readCsv(text);
    if (!input.length) throw new Error("CSV trống.");
    const header = input.shift().map(item => item.trim());
    const required = ["run_id", "config_id", "profile", "flow_id", "status", "is_warmup",
      "app_response_ms", "server_proc_ms", "server_service_ms", "network_residual_est_ms",
      "residual_valid", "send_mono_ns", "recv_mono_ns", "req_bytes_sent", "resp_bytes_received"];
    if (new Set(header).size !== header.length || required.some(item => !header.includes(item))) {
      throw new Error("CSV thiếu cột bắt buộc hoặc có tên cột trùng. Cần schema workload hiện hành.");
    }
    const rows = input.map(values => {
      if (values.length !== header.length) throw new Error("CSV có dòng sai số cột.");
      return Object.fromEntries(header.map((name, index) => [name, values[index].trim()]));
    });
    const runIds = new Set(rows.map(row => row.run_id));
    if (runIds.size > 1 || runIds.has("")) throw new Error("Mỗi CSV phải thuộc một run_id.");
    const measured = rows.filter(row => {
      const warmup = row.is_warmup.toLowerCase();
      if (!["0", "1", "true", "false"].includes(warmup)) throw new Error("is_warmup không hợp lệ.");
      return warmup === "0" || warmup === "false";
    });
    const ok = measured.filter(row => row.status === "OK");
    const residuals = ok.filter(row => ["1", "true"].includes(row.residual_valid.toLowerCase()))
      .map(row => number(row.network_residual_est_ms)).filter(value => value !== null && value >= 0);
    const sends = measured.map(row => number(row.send_mono_ns)).filter(Number.isFinite);
    const receives = measured.map(row => number(row.recv_mono_ns)).filter(Number.isFinite);
    // The raw-only preview has an inferred span. Official goodput uses the recorded measurement window.
    const firstSend = sends.reduce((first, value) => Math.min(first, value), Infinity);
    const lastReceive = receives.reduce((last, value) => Math.max(last, value), -Infinity);
    const span = sends.length && receives.length ? (lastReceive - firstSend) / 1e9 : null;
    const goodput = column => {
      const bytes = ok.map(row => number(row[column]));
      return bytes.length && span > 0 && bytes.every(value => value !== null && value >= 0)
        ? bytes.reduce((sum, value) => sum + value, 0) * 8 / span / 1e6 : null;
    };
    return {
      label: rows[0]?.run_id || filename, config_id: rows[0]?.config_id || "?",
      profile: rows[0]?.profile || "?", concurrency: new Set(rows.map(row => row.flow_id)).size,
      data_source: "csv_preview", avg_net_rtt_ms: mean(residuals), p95_net_rtt_ms: percentile(residuals, 95),
      avg_app_rtt_ms: mean(ok.map(row => number(row.app_response_ms))),
      avg_service_ms: mean(ok.map(row => number(row.server_service_ms))),
      throughput_mbps: goodput("resp_bytes_received"), req_c2s_mbps: goodput("req_bytes_sent"),
      ok_rate_pct: measured.length ? ok.length * 100 / measured.length : null,
    };
  }
  function parseReport(text, filename) {
    const report = JSON.parse(text), metrics = report.metrics, counts = report.counts;
    if (!metrics || !counts || !metrics.goodput) throw new Error("Cần JSON từ csv_parser_adapter.py.");
    return {
      label: report.run_id || filename, config_id: "?", profile: "?", concurrency: "?",
      data_source: report.data_source, avg_net_rtt_ms: number(metrics.network_residual_est_mean_ms),
      p95_net_rtt_ms: number(metrics.network_residual_est_p95_ms),
      avg_app_rtt_ms: number(metrics.app_response_mean_ms), avg_service_ms: number(metrics.server_service_mean_ms),
      throughput_mbps: number(metrics.goodput.resp_s2c_mbps), req_c2s_mbps: number(metrics.goodput.req_c2s_mbps),
      ok_rate_pct: counts.measurement_rows > 0 ? counts.ok_measurement_rows * 100 / counts.measurement_rows : null,
    };
  }
  const api = {readCsv, parseCsv, parseReport, percentile};
  root.CsvPreview = api;
  if (typeof module !== "undefined") module.exports = api;
})(globalThis);
