"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {execFileSync} = require("node:child_process");
const preview = require("../ui/csv-preview.js");

const csv = fs.readFileSync("evidence/tv2-week1/20261118T113018044375Z-tv2-smoke-rerun/main/client/client-requests.csv", "utf8");
const parsed = preview.parseCsv(csv, "requests.csv");
assert(parsed.avg_app_rtt_ms > 11 && parsed.avg_app_rtt_ms < 12);
assert.equal(parsed.data_source, "csv_preview");
assert(parsed.throughput_mbps > 0);
assert(parsed.req_c2s_mbps > 0);
const report = execFileSync("python3", ["backend/adapters/csv_parser_adapter.py", "--csv",
  "evidence/tv2-week1/20261118T113018044375Z-tv2-smoke-rerun/main/client/client-requests.csv"], {encoding: "utf8"});
const reportPreview = preview.parseReport(report, "report.json");
assert(Math.abs(reportPreview.avg_app_rtt_ms - parsed.avg_app_rtt_ms) <= 0.0001);
assert.equal(reportPreview.throughput_mbps, JSON.parse(report).metrics.goodput.resp_s2c_mbps);
assert.equal(preview.percentile([1,2,3,4,5,6,7,8,9,10], 95), 10);
assert.equal(preview.percentile([], 95), null);
assert.deepEqual(preview.readCsv('a,b\n"hello, world","line\none"\n'),
                 [["a", "b"], ["hello, world", "line\none"]]);
assert.throws(() => preview.readCsv('a\n"broken'));
assert.throws(() => preview.parseCsv("old,columns\n1,2\n", "old.csv"));

const cells = preview.readCsv(csv);
const warmup = cells[0].indexOf("is_warmup");
const residual = cells[0].indexOf("network_residual_est_ms");
const residualValid = cells[0].indexOf("residual_valid");
const serialize = rows => rows.map(row => row.map(value => '"' + value.replaceAll('"', '""') + '"').join(",")).join("\n");
const onlyWarmup = cells.map((row, index) => index ? row.map((value, column) => column === warmup ? "1" : value) : row);
assert.equal(preview.parseCsv(serialize(onlyWarmup), "warmup.csv").avg_app_rtt_ms, null);
const negative = cells.map((row, index) => index ? row.map((value, column) =>
  column === residual ? "-1" : column === residualValid ? "false" : value) : row);
assert.equal(preview.parseCsv(serialize(negative), "negative.csv").avg_net_rtt_ms, null);
assert.throws(() => preview.parseCsv(csv + csv.split("\n")[1].replace(parsed.label, "different-run") + "\n", "mixed.csv"));
console.log("UI CSV preview regressions passed");
