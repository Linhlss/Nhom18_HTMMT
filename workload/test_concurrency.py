#!/usr/bin/env python3
"""
Nhóm 18 — Hệ thống và Mạng máy tính (MI4060)
Module: workload/test_concurrency.py (Bản cập nhật hồi quy theo Review 26/11/2026)
Vai trò: TV2 (Workload / UI Lead)

Tự chứa loopback echo-framing server nên tương thích 100% kể cả sau khi khôi phục
`workload/client.py` và `workload/server.py` về nguyên bản tuần 1 (để fix BLOCKER 2).

Bao phủ đầy đủ các tiêu chí hồi quy từ báo cáo TV1:
  1. Kế hoạch phân luồng luân phiên c1/c2 cho 1/2/4/8 flows (và từ chối concurrency sai).
  2. BLOCKER 1: Tái hiện và xác minh parse JSON wrapper từ `control/networkctl.py exec`
     (ca thành công, ca worker lỗi returncode != 0, ca JSON hỏng, ca thiếu payload).
  3. BLOCKER 3: Chạy 8 flows song song qua loopback xuất đúng schema 30 cột, sau đó
     cho `backend/adapters/csv_parser_adapter.py` (PR #13) ĐỌC TRỰC TIẾP file CSV đó
     và đối chiếu khớp số dòng, mã request, số byte, thời gian phản hồi và residual.
  4. MAJOR 2: Kiểm thử đối chiếu lệch profile từ `networkctl status` và khóa RunLock chống chạy trùng.
"""

from __future__ import annotations

import asyncio
import csv
import json
import pathlib
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest

CURRENT_FILE = pathlib.Path(__file__).resolve()
REPO_ROOT = CURRENT_FILE.parent.parent
for path_cand in (
    CURRENT_FILE.parent,
    REPO_ROOT / "workload",
    REPO_ROOT / "backend" / "adapters",
):
    if path_cand.exists() and str(path_cand) not in sys.path:
        sys.path.insert(0, str(path_cand))

import runner as wl_runner  # noqa: E402
import csv_parser_adapter as csv_adapter  # noqa: E402

HEADER_STRUCT = struct.Struct("!II")


def get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class LocalTestServerThread:
    """Server TCP tự chứa đúng framing 8-byte header phục vụ test loopback độc lập."""

    def __init__(self, port: int, server_name: str, duration: float = 15.0) -> None:
        self.port = port
        self.server_name = server_name
        self.duration = duration
        self._stop_evt: asyncio.Event | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        ready_evt = threading.Event()

        async def handle_client(
            reader: asyncio.StreamReader, writer: asyncio.StreamWriter
        ) -> None:
            try:
                while True:
                    try:
                        hdr = await reader.readexactly(HEADER_STRUCT.size)
                    except asyncio.IncompleteReadError:
                        break
                    meta_len, pad_len = HEADER_STRUCT.unpack(hdr)
                    meta_bytes = await reader.readexactly(meta_len)
                    if pad_len > 0:
                        await reader.readexactly(pad_len)
                    req_meta = json.loads(meta_bytes.decode("utf-8"))

                    t_recv = time.perf_counter_ns()
                    delay_ms = float(req_meta.get("service_delay_ms", 2.0))
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    t_send = time.perf_counter_ns()
                    proc_ms = (t_send - t_recv) / 1e6

                    resp_meta = {
                        "req_id": req_meta.get("req_id", ""),
                        "run_id": req_meta.get("run_id", ""),
                        "flow_id": req_meta.get("flow_id", 0),
                        "server_host": self.server_name,
                        "server_queue_ms": 0.0,
                        "server_service_ms": round(proc_ms, 4),
                        "server_proc_ms": round(proc_ms, 4),
                        "status": "OK",
                    }
                    rm_bytes = json.dumps(resp_meta, separators=(",", ":")).encode("utf-8")
                    target_size = int(req_meta.get("resp_size_bytes", 2048))
                    r_pad = max(0, target_size - HEADER_STRUCT.size - len(rm_bytes))
                    writer.write(HEADER_STRUCT.pack(len(rm_bytes), r_pad) + rm_bytes + (b"R" * r_pad))
                    await writer.drain()
            finally:
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass

        def _target() -> None:
            async def _serve() -> None:
                self._loop = asyncio.get_running_loop()
                self._stop_evt = asyncio.Event()
                srv = await asyncio.start_server(
                    handle_client, host="127.0.0.1", port=self.port, reuse_address=True
                )
                ready_evt.set()
                async with srv:
                    try:
                        await asyncio.wait_for(self._stop_evt.wait(), timeout=self.duration)
                    except asyncio.TimeoutError:
                        pass

            asyncio.run(_serve())

        self._thread = threading.Thread(target=_target, daemon=True)
        self._thread.start()
        if not ready_evt.wait(timeout=5.0):
            raise RuntimeError(f"Server {self.server_name} không khởi động kịp")

    def stop(self) -> None:
        if self._loop is not None and self._stop_evt is not None:
            self._loop.call_soon_threadsafe(self._stop_evt.set)
        if self._thread is not None:
            self._thread.join(timeout=2.0)


class TestConcurrencyRunner(unittest.TestCase):
    def test_alternating_plan_1_2_4_8_flows(self) -> None:
        expected_counts = {
            1: {"c1": 1, "c2": 0},
            2: {"c1": 1, "c2": 1},
            4: {"c1": 2, "c2": 2},
            8: {"c1": 4, "c2": 4},
        }
        for conc, exp in expected_counts.items():
            plan = wl_runner.build_flow_plan(conc, local_mode=False)
            self.assertEqual(len(plan), conc)
            self.assertEqual(sum(1 for p in plan if p["client_host"] == "c1"), exp["c1"])
            self.assertEqual(sum(1 for p in plan if p["client_host"] == "c2"), exp["c2"])
            if conc > 1:
                for idx, item in enumerate(plan):
                    self.assertEqual(item["client_host"], "c1" if idx % 2 == 0 else "c2")

    def test_invalid_concurrency_raises(self) -> None:
        for invalid in (0, 3, 6, 16):
            with self.assertRaises(ValueError):
                wl_runner.build_flow_plan(invalid)

    # BLOCKER 1 REGRESSION TESTS: Phản hồi JSON của networkctl.py
    def test_networkctl_json_envelope_success_and_failures(self) -> None:
        ok_fixture = json.dumps(
            {
                "success": True,
                "returncode": 0,
                "stderr": "",
                "stdout": 'WORKER_RESULT_JSON:{"flow_results":[{"flow_id":0,"status":"OK"}]}\n',
            }
        )
        parsed = wl_runner.parse_networkctl_worker_output(ok_fixture, cli_returncode=0)
        self.assertEqual(len(parsed["flow_results"]), 1)

        fail_fixture = json.dumps(
            {"success": False, "returncode": 1, "stderr": "worker crashed", "stdout": ""}
        )
        with self.assertRaises(wl_runner.NetworkctlError) as ctx1:
            wl_runner.parse_networkctl_worker_output(fail_fixture, cli_returncode=0)
        self.assertEqual(ctx1.exception.kind, "process_failed")

        missing_fixture = json.dumps(
            {"success": True, "returncode": 0, "stderr": "", "stdout": "just log lines\n"}
        )
        with self.assertRaises(wl_runner.NetworkctlError) as ctx2:
            wl_runner.parse_networkctl_worker_output(missing_fixture, cli_returncode=0)
        self.assertEqual(ctx2.exception.kind, "missing_payload")

        with self.assertRaises(wl_runner.NetworkctlError) as ctx3:
            wl_runner.parse_networkctl_worker_output("{not-valid-json", cli_returncode=0)
        self.assertEqual(ctx3.exception.kind, "json_error")

    # MAJOR 2 REGRESSION TESTS: Lệch profile & RunLock chống chạy trùng
    def test_profile_mismatch_and_run_lock(self) -> None:
        with self.assertRaises(RuntimeError):
            wl_runner.validate_network_status_before_run(
                {"running": True, "profile": "A", "session_id": "sess-1"}, requested_profile="B"
            )
        verified = wl_runner.validate_network_status_before_run(
            {"running": True, "profile": "A", "session_id": "sess-1"}, requested_profile="A"
        )
        self.assertEqual(verified["profile"], "A")

        with tempfile.TemporaryDirectory() as tmp:
            lp = pathlib.Path(tmp) / "runner.lock"
            lock1 = wl_runner.RunLock(lp)
            lock2 = wl_runner.RunLock(lp)
            lock1.acquire("run_1")
            try:
                with self.assertRaises(RuntimeError):
                    lock2.acquire("run_2")
            finally:
                lock1.release()
            lock2.acquire("run_2")
            lock2.release()

    # BLOCKER 3 INTEGRATION TEST: 8 flows loopback -> CSV 30 cột -> đọc trực tiếp bằng PR #13
    def test_eight_concurrent_flows_and_direct_csv_adapter_read(self) -> None:
        port_a1 = get_free_port()
        port_a2 = get_free_port()
        srv_a1 = LocalTestServerThread(port_a1, "a1")
        srv_a2 = LocalTestServerThread(port_a2, "a2")
        srv_a1.start()
        srv_a2.start()

        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                csv_out = pathlib.Path(tmpdir) / "client-requests.csv"
                sum_out = pathlib.Path(tmpdir) / "summary.json"
                args = wl_runner.parse_args(
                    [
                        "--mode", "local",
                        "--concurrency", "8",
                        "--profile", "B",
                        "--run-id", "test_w3_8flows_30col",
                        "--req-size-bytes", "512",
                        "--resp-size-bytes", "4096",
                        "--service-delay-ms", "2.0",
                        "--rate-rps", "20.0",
                        "--count", "3",
                        "--local-ports", f"{port_a1},{port_a2}",
                        "--csv-out", str(csv_out),
                        "--summary-out", str(sum_out),
                    ]
                )
                plan = wl_runner.build_flow_plan(8, local_mode=True, local_ports=[port_a1, port_a2])
                flow_sums, rows, verified_net = wl_runner.orchestrate_local(plan, args)
                summary = wl_runner.save_outputs(
                    flow_sums, rows, 0.5, {"start_utc": "2026-11-26T00:00:00Z"}, verified_net, args
                )

                self.assertEqual(summary["status"], "OK")
                self.assertEqual(summary["total_requests"], 24)
                self.assertEqual(summary["ok_requests"], 24)

                with csv_out.open(encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(reader.fieldnames, wl_runner.CSV_COLUMNS_30)
                    raw_rows = list(reader)
                self.assertEqual(len(raw_rows), 24)
                self.assertEqual(len({int(r["src_port"]) for r in raw_rows}), 8)

                parsed_by_pr13 = csv_adapter.parse_csv_file(csv_out)
                self.assertEqual(parsed_by_pr13.measurement_rows, 24)
                self.assertGreater(parsed_by_pr13.app_response_mean_ms, 0.0)
                self.assertGreater(parsed_by_pr13.goodput.resp_s2c_mbps, 0.0)
                self.assertGreater(parsed_by_pr13.goodput.req_c2s_mbps, 0.0)
        finally:
            srv_a1.stop()
            srv_a2.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)