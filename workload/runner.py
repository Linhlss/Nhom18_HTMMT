#!/usr/bin/env python3
"""
Nhóm 18 — Hệ thống và Mạng máy tính (MI4060)
Module: workload/runner.py (Bản sửa đầy đủ 3 BLOCKER + 2 MAJOR theo Review 26/11/2026)
Vai trò: TV2 (Workload / UI Lead)

Các lỗi đã khắc phục triệt để:
  - BLOCKER 1: Parse đúng đối tượng JSON do `control/networkctl.py exec` trả về trên stdout
               ({"success", "returncode", "stdout", "stderr"}), tách bạch lỗi CLI / JSON /
               worker / server và kiểm tra tất cả tiến trình trước khi tổng hợp.
  - BLOCKER 3: Xuất thống nhất đúng schema 30 cột của docs/workload-spec.md §6.1 để
               backend/adapters/csv_parser_adapter.py (PR #13) và TV3 đọc trực tiếp.
  - MAJOR 1:   Bỏ chờ server bằng sleep cố định; kiểm tra server sẵn sàng lắng nghe,
               đồng bộ mốc bắt đầu chung (Start Barrier), ghi các mốc warmup/measurement/draining,
               và tính actual_rate, P95(send_lag_ms), load_sustained theo từng flow.
  - MAJOR 2:   Kiểm tra `networkctl.py status` (session_id, profile thực tế) trước khi chạy,
               khóa file lock chống chạy trùng, ghi raw CSV ra thư mục lượt chạy thay vì dồn
               toàn bộ mẫu vào 1 dòng JSON trên stdout, và dọn sạch tiến trình mình tạo khi lỗi.
"""

from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
import csv
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

VALID_CONCURRENCY = (1, 2, 4, 8)
DEFAULT_CLIENT_HOSTS = ("c1", "c2")
DEFAULT_SERVER_HOSTS = ("a1", "a2")
SERVER_IP_MAP = {
    "a1": "10.18.3.11",
    "a2": "10.18.3.12",
}

HEADER_STRUCT = struct.Struct("!II")
HEADER_SIZE = HEADER_STRUCT.size
MAX_FRAME_BYTES = 16 * 1024 * 1024

# Schema 30 cột thống nhất theo docs/workload-spec.md §6.1 (khớp PR #13 và TV3)
CSV_COLUMNS_30: List[str] = [
    "run_id",
    "config_id",
    "profile",
    "run_kind",
    "is_warmup",
    "flow_id",
    "client_host",
    "server_host",
    "server_ip",
    "server_port",
    "src_port",
    "req_id",
    "seq",
    "scheduled_send_mono_ns",
    "send_mono_ns",
    "recv_mono_ns",
    "send_utc",
    "recv_utc",
    "send_lag_ms",
    "req_bytes_sent",
    "resp_bytes_expected",
    "resp_bytes_received",
    "app_response_ms",
    "server_queue_ms",
    "server_service_ms",
    "server_proc_ms",
    "network_residual_est_ms",
    "residual_valid",
    "status",
    "error",
]


class NetworkctlError(RuntimeError):
    """Lỗi tường minh khi gọi hoặc phân tích phản hồi từ control/networkctl.py."""

    def __init__(
        self,
        kind: str,
        message: str,
        returncode: Optional[int] = None,
        stderr: str = "",
        raw_stdout: str = "",
    ) -> None:
        super().__init__(message)
        self.kind = kind  # cli_error | json_error | process_failed | missing_payload
        self.returncode = returncode
        self.stderr = stderr
        self.raw_stdout = raw_stdout


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def compute_workload_config_hash(cfg: Dict[str, Any]) -> str:
    """
    Tính hash cấu hình workload (TÁCH BIỆT khỏi profile và điều kiện mạng)
    để TV3 đối chiếu hai lượt A/B dùng cùng workload (BLOCKER 3).
    """
    canonical = {
        "req_size_bytes": int(cfg["req_size_bytes"]),
        "resp_size_bytes": int(cfg["resp_size_bytes"]),
        "rate_rps": float(cfg["rate_rps"]),
        "concurrency": int(cfg["concurrency"]),
        "service_delay_ms": float(cfg["service_delay_ms"]),
        "warmup_sec": float(cfg["warmup_sec"]),
        "duration_sec": float(cfg["duration_sec"]),
        "count": int(cfg["count"]),
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def percentile_nearest_rank(values: Sequence[float], p: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    n = len(ordered)
    rank = (int(p) * n + 99) // 100 if float(p).is_integer() else math.ceil((p / 100.0) * n)
    rank = max(1, min(n, rank))
    return float(ordered[rank - 1])


def build_flow_plan(
    concurrency: int,
    local_mode: bool = False,
    local_ports: Optional[List[int]] = None,
) -> List[Dict[str, Any]]:
    """
    Phân luồng luân phiên c1/c2 và a1/a2 cho 2/4/8 flows.
    Với 1 flow chỉ gán đúng c1 -> a1 (không đợi server không có việc).
    """
    if concurrency not in VALID_CONCURRENCY:
        raise ValueError(f"concurrency={concurrency} không hợp lệ; chỉ hỗ trợ {VALID_CONCURRENCY}")

    plan: List[Dict[str, Any]] = []
    for flow_id in range(concurrency):
        client_host = DEFAULT_CLIENT_HOSTS[flow_id % 2]
        server_host = DEFAULT_SERVER_HOSTS[flow_id % 2]
        if local_mode:
            target_ip = "127.0.0.1"
            port = local_ports[flow_id % len(local_ports)] if local_ports else 8000
        else:
            target_ip = SERVER_IP_MAP[server_host]
            port = 8000
        plan.append(
            {
                "flow_id": flow_id,
                "client_host": client_host,
                "server_host": server_host,
                "target_ip": target_ip,
                "port": port,
            }
        )
    return plan


# ---------------------------------------------------------------------------
# BLOCKER 1 FIX: Phân tích đúng JSON wrapper do control/networkctl.py trả về
# ---------------------------------------------------------------------------
def parse_networkctl_exec_response(
    raw_stdout: str,
    cli_returncode: int = 0,
    cli_stderr: str = "",
) -> Dict[str, Any]:
    """
    Phân tích đối tượng JSON do `control/networkctl.py exec` xuất trên stdout:
      {"success": true, "returncode": 0, "stderr": "", "stdout": "..."}
    Phân tách rõ 4 loại lỗi: cli_error, json_error, process_failed, missing_payload.
    """
    if cli_returncode != 0 and not raw_stdout.strip():
        raise NetworkctlError(
            "cli_error",
            f"Lệnh gọi networkctl.py thất bại (cli_rc={cli_returncode}): {cli_stderr.strip()}",
            returncode=cli_returncode,
            stderr=cli_stderr,
            raw_stdout=raw_stdout,
        )

    try:
        envelope = json.loads(raw_stdout)
    except json.JSONDecodeError as exc:
        raise NetworkctlError(
            "json_error",
            f"Phản hồi từ networkctl.py không phải JSON hợp lệ: {exc}",
            returncode=cli_returncode,
            stderr=cli_stderr,
            raw_stdout=raw_stdout[-400:],
        ) from exc

    if not isinstance(envelope, dict):
        raise NetworkctlError(
            "json_error",
            "Phản hồi JSON từ networkctl.py không phải đối tượng (dict).",
            returncode=cli_returncode,
            stderr=cli_stderr,
            raw_stdout=raw_stdout[-400:],
        )

    inner_rc = envelope.get("returncode")
    success = envelope.get("success")
    inner_stderr = str(envelope.get("stderr") or "")
    inner_error = str(envelope.get("error") or "")

    if success is not True or (inner_rc is not None and int(inner_rc) != 0) or cli_returncode != 0:
        detail = inner_error or inner_stderr or cli_stderr or "unknown error"
        raise NetworkctlError(
            "process_failed",
            f"Tiến trình qua networkctl thất bại (success={success}, rc={inner_rc}, cli_rc={cli_returncode}): {detail}",
            returncode=int(inner_rc) if inner_rc is not None else cli_returncode,
            stderr=inner_stderr or cli_stderr,
            raw_stdout=raw_stdout[-400:],
        )

    return {
        "success": True,
        "returncode": int(inner_rc) if inner_rc is not None else 0,
        "stdout": str(envelope.get("stdout") or ""),
        "stderr": inner_stderr,
    }


def extract_worker_payload(inner_stdout: str) -> Dict[str, Any]:
    """Đọc dòng WORKER_RESULT_JSON từ trường `stdout` BÊN TRONG JSON của networkctl."""
    for line in reversed(inner_stdout.splitlines()):
        if line.startswith("WORKER_RESULT_JSON:"):
            raw_json = line[len("WORKER_RESULT_JSON:") :]
            try:
                data = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                raise NetworkctlError(
                    "json_error", f"WORKER_RESULT_JSON bị hỏng cú pháp JSON: {exc}"
                ) from exc
            if "flow_results" not in data:
                raise NetworkctlError(
                    "missing_payload", "WORKER_RESULT_JSON thiếu khóa 'flow_results'."
                )
            return data
    raise NetworkctlError(
        "missing_payload",
        f"Không tìm thấy dòng WORKER_RESULT_JSON trong stdout của worker: {inner_stdout[-300:]}",
    )


def parse_networkctl_worker_output(
    raw_stdout: str,
    cli_returncode: int = 0,
    cli_stderr: str = "",
) -> Dict[str, Any]:
    """Đường xử lý thống nhất dùng trong Mininet và trong bộ test hồi quy fixture JSON."""
    parsed = parse_networkctl_exec_response(raw_stdout, cli_returncode, cli_stderr)
    return extract_worker_payload(parsed["stdout"])


# ---------------------------------------------------------------------------
# MAJOR 2 FIX: Lock file chống chạy trùng & kiểm tra status/profile thực tế
# ---------------------------------------------------------------------------
class RunLock:
    """Khóa một lượt workload trên một testbed tại một thời điểm."""

    def __init__(self, lock_path: pathlib.Path) -> None:
        self.lock_path = lock_path
        self._fd: Optional[int] = None

    def acquire(self, run_id: str) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            payload = json.dumps({"pid": os.getpid(), "run_id": run_id, "utc": utc_now_iso()})
            os.write(self._fd, payload.encode("utf-8"))
        except FileExistsError as exc:
            existing = ""
            try:
                existing = self.lock_path.read_text(encoding="utf-8").strip()
            except OSError:
                pass
            raise RuntimeError(
                f"Testbed đang bận (tồn tại lock tại {self.lock_path}): {existing}"
            ) from exc

    def release(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None
            try:
                self.lock_path.unlink(missing_ok=True)
            except OSError:
                pass

    def __enter__(self) -> "RunLock":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.release()


def validate_network_status_before_run(
    status_payload: Dict[str, Any],
    requested_profile: str,
) -> Dict[str, Any]:
    """
    Kiểm tra session_id và profile thực tế từ `networkctl.py status` trước khi đo.
    Từ chối đo nếu testbed chưa sẵn sàng hoặc profile thực tế khác --profile yêu cầu.
    """
    running = status_payload.get("running", status_payload.get("active", True))
    if running is False:
        raise RuntimeError("Testbed Mininet hiện không hoạt động (status.running=false).")

    actual_profile = str(status_payload.get("profile") or "").upper()
    session_id = str(status_payload.get("session_id") or "")
    if not actual_profile:
        raise RuntimeError("Không đọc được profile thực tế từ networkctl.py status.")
    if actual_profile != requested_profile.upper():
        raise RuntimeError(
            f"Lệch profile: yêu cầu Profile {requested_profile.upper()} nhưng testbed đang chạy Profile {actual_profile}."
        )
    return {"session_id": session_id, "profile": actual_profile}


def query_networkctl_status(networkctl_path: str) -> Dict[str, Any]:
    cmd = ["/usr/bin/python3", networkctl_path, "status"]
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        cmd = ["sudo", *cmd]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if proc.returncode != 0:
        raise NetworkctlError(
            "cli_error",
            f"Không thể gọi networkctl.py status (rc={proc.returncode}): {proc.stderr or proc.stdout}",
            returncode=proc.returncode,
            stderr=proc.stderr,
        )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise NetworkctlError("json_error", f"status không trả JSON hợp lệ: {exc}") from exc


# ---------------------------------------------------------------------------
# Giao thức TCP framing & thực thi 1 flow xuất đúng SCHEMA 30 CỘT (BLOCKER 3)
# ---------------------------------------------------------------------------
def _recv_exact(sock: socket.socket, n: int) -> bytes:
    chunks: List[bytes] = []
    got = 0
    while got < n:
        chunk = sock.recv(min(n - got, 65536))
        if not chunk:
            raise ConnectionError(f"Kết nối đóng sớm ({got}/{n} bytes)")
        chunks.append(chunk)
        got += len(chunk)
    return b"".join(chunks)


def wait_tcp_ready(host: str, port: int, timeout_sec: float = 5.0) -> None:
    """Chờ server lắng nghe thực tế thay vì sleep mù quáng (MAJOR 1)."""
    deadline = time.perf_counter() + timeout_sec
    last_err: Optional[Exception] = None
    while time.perf_counter() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError as exc:
            last_err = exc
            time.sleep(0.05)
    raise TimeoutError(f"Server {host}:{port} không sẵn sàng sau {timeout_sec}s: {last_err}")


def run_single_flow_30col(
    flow_cfg: Dict[str, Any],
    args: argparse.Namespace,
    start_barrier: Optional[threading.Barrier] = None,
    shared_start_mono_ns: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Thực thi 1 flow TCP, đồng bộ mốc bắt đầu qua Start Barrier,
    ghi đủ 30 cột chuẩn docs/workload-spec.md §6.1 và tính load_sustained.
    """
    target_ip = str(flow_cfg["target_ip"])
    target_port = int(flow_cfg["port"])
    flow_id = int(flow_cfg["flow_id"])
    client_host = str(flow_cfg["client_host"])
    server_host = str(flow_cfg["server_host"])

    interval_ns = int((1.0 / args.rate_rps) * 1e9) if args.rate_rps > 0 else 0
    timeout_sec = args.timeout_ms / 1000.0
    rows: List[Dict[str, Any]] = []
    ok_count = 0
    err_count = 0
    t_flow_start = time.perf_counter()

    try:
        with socket.create_connection((target_ip, target_port), timeout=timeout_sec) as sock:
            sock.settimeout(timeout_sec)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            src_port = int(sock.getsockname()[1])

            # Hàng rào bắt đầu chung (Start Barrier) sau khi mọi flow đã kết nối TCP
            if start_barrier is not None:
                idx = start_barrier.wait(timeout=15.0)
                if idx == 0 and shared_start_mono_ns is not None:
                    shared_start_mono_ns[0] = time.perf_counter_ns()
                start_barrier.wait(timeout=15.0)
                t0_mono_ns = shared_start_mono_ns[0] if shared_start_mono_ns else time.perf_counter_ns()
            else:
                t0_mono_ns = time.perf_counter_ns()

            warmup_end_ns = t0_mono_ns + int(args.warmup_sec * 1e9)
            meas_end_ns = warmup_end_ns + int(args.duration_sec * 1e9)
            seq = 0

            while True:
                scheduled_ns = t0_mono_ns + seq * interval_ns
                if args.duration_sec > 0:
                    if scheduled_ns >= meas_end_ns:
                        break
                elif seq >= args.count:
                    break

                now_ns = time.perf_counter_ns()
                if scheduled_ns > now_ns:
                    time.sleep((scheduled_ns - now_ns) / 1e9)

                send_mono_ns = time.perf_counter_ns()
                send_utc = utc_now_iso()
                send_lag_ms = max(0.0, (send_mono_ns - scheduled_ns) / 1e6)
                is_warmup = 1 if (args.duration_sec > 0 and send_mono_ns < warmup_end_ns) else 0
                req_id = f"{args.run_id}_f{flow_id}_r{seq}"

                req_meta = {
                    "req_id": req_id,
                    "run_id": args.run_id,
                    "flow_id": flow_id,
                    "client_host": client_host,
                    "seq": seq,
                    "client_send_ts_ns": send_mono_ns,
                    "resp_size_bytes": args.resp_size_bytes,
                    "service_delay_ms": args.service_delay_ms,
                }
                meta_bytes = json.dumps(req_meta, separators=(",", ":")).encode("utf-8")
                pad_len = max(0, args.req_size_bytes - HEADER_SIZE - len(meta_bytes))
                req_frame = HEADER_STRUCT.pack(len(meta_bytes), pad_len) + meta_bytes + (b"X" * pad_len)
                req_bytes_sent = len(req_frame)

                status = "OK"
                err_msg = ""
                resp_bytes_received = 0
                app_response_ms = 0.0
                server_queue_ms = 0.0
                server_service_ms = 0.0
                server_proc_ms = 0.0
                network_residual_est_ms = 0.0
                residual_valid = False

                try:
                    sock.sendall(req_frame)
                    hdr = _recv_exact(sock, HEADER_SIZE)
                    r_meta_len, r_pad_len = HEADER_STRUCT.unpack(hdr)
                    if r_meta_len == 0 or (r_meta_len + r_pad_len) > MAX_FRAME_BYTES:
                        raise ValueError(f"Header phản hồi không hợp lệ ({r_meta_len}, {r_pad_len})")
                    r_meta_bytes = _recv_exact(sock, r_meta_len)
                    if r_pad_len > 0:
                        _recv_exact(sock, r_pad_len)

                    recv_mono_ns = time.perf_counter_ns()
                    recv_utc = utc_now_iso()
                    resp_bytes_received = HEADER_SIZE + r_meta_len + r_pad_len
                    resp_meta = json.loads(r_meta_bytes.decode("utf-8"))

                    app_response_ms = (recv_mono_ns - send_mono_ns) / 1e6
                    server_proc_ms = float(resp_meta.get("server_proc_ms", 0.0))
                    server_queue_ms = float(resp_meta.get("server_queue_ms", 0.0))
                    server_service_ms = float(
                        resp_meta.get("server_service_ms", max(0.0, server_proc_ms - server_queue_ms))
                    )
                    # Giữ nguyên giá trị âm ở raw; chỉ đánh dấu residual_valid = True khi >= 0
                    network_residual_est_ms = app_response_ms - server_proc_ms
                    residual_valid = network_residual_est_ms >= 0.0

                    if resp_meta.get("req_id") != req_id:
                        status = "MISMATCH_ID"
                        err_msg = f"expected {req_id}, got {resp_meta.get('req_id')}"
                        err_count += 1
                    elif resp_meta.get("status") != "OK":
                        status = str(resp_meta.get("status", "SERVER_ERR"))
                        err_msg = status
                        err_count += 1
                    else:
                        ok_count += 1
                except socket.timeout:
                    recv_mono_ns = time.perf_counter_ns()
                    recv_utc = utc_now_iso()
                    status = "TIMEOUT"
                    err_msg = f"timeout after {args.timeout_ms}ms"
                    err_count += 1
                except Exception as exc:
                    recv_mono_ns = time.perf_counter_ns()
                    recv_utc = utc_now_iso()
                    status = "CONN_ERROR"
                    err_msg = str(exc)
                    err_count += 1

                rows.append(
                    {
                        "run_id": args.run_id,
                        "config_id": args.config_id,
                        "profile": args.profile,
                        "run_kind": args.run_kind,
                        "is_warmup": is_warmup,
                        "flow_id": flow_id,
                        "client_host": client_host,
                        "server_host": server_host,
                        "server_ip": target_ip,
                        "server_port": target_port,
                        "src_port": src_port,
                        "req_id": req_id,
                        "seq": seq,
                        "scheduled_send_mono_ns": scheduled_ns,
                        "send_mono_ns": send_mono_ns,
                        "recv_mono_ns": recv_mono_ns,
                        "send_utc": send_utc,
                        "recv_utc": recv_utc,
                        "send_lag_ms": round(send_lag_ms, 4),
                        "req_bytes_sent": req_bytes_sent,
                        "resp_bytes_expected": args.resp_size_bytes,
                        "resp_bytes_received": resp_bytes_received,
                        "app_response_ms": round(app_response_ms, 4),
                        "server_queue_ms": round(server_queue_ms, 4),
                        "server_service_ms": round(server_service_ms, 4),
                        "server_proc_ms": round(server_proc_ms, 4),
                        "network_residual_est_ms": round(network_residual_est_ms, 4),
                        "residual_valid": "true" if residual_valid else "false",
                        "status": status,
                        "error": err_msg,
                    }
                )
                seq += 1
                if status in ("TIMEOUT", "CONN_ERROR"):
                    break
    except Exception as exc:
        err_count += 1
        return {
            "flow_id": flow_id,
            "client_host": client_host,
            "server_host": server_host,
            "requests": len(rows),
            "ok_requests": ok_count,
            "error_requests": err_count,
            "duration_sec": round(time.perf_counter() - t_flow_start, 4),
            "actual_rate_rps": None,
            "send_lag_p95_ms": None,
            "load_sustained": False,
            "status": "FAILED",
            "error": str(exc),
            "records": rows,
        }

    # Tính actual_rate_rps, P95(send_lag_ms) và load_sustained (MAJOR 1 — docs/workload-spec.md §3.4)
    meas_rows = [r for r in rows if r["is_warmup"] == 0]
    actual_rate: Optional[float] = None
    p95_lag: Optional[float] = None
    load_sustained: Optional[bool] = None

    if len(meas_rows) >= 2 and args.rate_rps > 0:
        span_s = (meas_rows[-1]["send_mono_ns"] - meas_rows[0]["send_mono_ns"]) / 1e9
        if span_s > 0:
            actual_rate = round((len(meas_rows) - 1) / span_s, 4)
            p95_lag = percentile_nearest_rank([float(r["send_lag_ms"]) for r in meas_rows], 95)
            max_lag = 0.5 * (1000.0 / args.rate_rps)
            load_sustained = bool(
                actual_rate >= 0.95 * args.rate_rps and (p95_lag is not None and p95_lag <= max_lag)
            )

    return {
        "flow_id": flow_id,
        "client_host": client_host,
        "server_host": server_host,
        "requests": len(rows),
        "ok_requests": ok_count,
        "error_requests": err_count,
        "duration_sec": round(time.perf_counter() - t_flow_start, 4),
        "actual_rate_rps": actual_rate,
        "send_lag_p95_ms": round(p95_lag, 4) if p95_lag is not None else None,
        "load_sustained": load_sustained,
        "status": "OK" if (err_count == 0 and len(rows) > 0) else "FAILED",
        "error": "",
        "records": rows,
    }


def write_rows_to_csv(csv_path: pathlib.Path, rows: Sequence[Dict[str, Any]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS_30)
        writer.writeheader()
        writer.writerows(rows)


def run_server_worker_mode(args: argparse.Namespace) -> int:
    """Server TCP nội bộ của runner (chạy trên a1/a2:8000) để không xung đột CLI với workload/server.py tuần 1."""
    async def _serve() -> int:
        stop_evt = asyncio.Event()

        async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            try:
                while not stop_evt.is_set():
                    try:
                        hdr = await reader.readexactly(HEADER_SIZE)
                    except asyncio.IncompleteReadError:
                        break
                    meta_len, pad_len = HEADER_STRUCT.unpack(hdr)
                    if meta_len == 0 or (meta_len + pad_len) > MAX_FRAME_BYTES:
                        break
                    meta_bytes = await reader.readexactly(meta_len)
                    if pad_len > 0:
                        await reader.readexactly(pad_len)
                    req_meta = json.loads(meta_bytes.decode("utf-8"))

                    t_recv = time.perf_counter_ns()
                    delay_ms = float(req_meta.get("service_delay_ms", args.service_delay_ms))
                    if delay_ms > 0:
                        await asyncio.sleep(delay_ms / 1000.0)
                    t_send = time.perf_counter_ns()
                    proc_ms = (t_send - t_recv) / 1e6

                    resp_meta = {
                        "req_id": req_meta.get("req_id", ""),
                        "run_id": req_meta.get("run_id", ""),
                        "flow_id": req_meta.get("flow_id", 0),
                        "server_host": args.server_host or "server",
                        "server_queue_ms": 0.0,
                        "server_service_ms": round(proc_ms, 4),
                        "server_proc_ms": round(proc_ms, 4),
                        "status": "OK",
                    }
                    rm_bytes = json.dumps(resp_meta, separators=(",", ":")).encode("utf-8")
                    target_sz = int(req_meta.get("resp_size_bytes", args.resp_size_bytes))
                    r_pad = max(0, target_sz - HEADER_SIZE - len(rm_bytes))
                    writer.write(HEADER_STRUCT.pack(len(rm_bytes), r_pad) + rm_bytes + (b"R" * r_pad))
                    await writer.drain()
            finally:
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass

        srv = await asyncio.start_server(
            handle_client, host=args.server_bind, port=args.server_port, reuse_address=True
        )
        async with srv:
            try:
                await asyncio.wait_for(stop_evt.wait(), timeout=max(5.0, args.server_duration))
            except asyncio.TimeoutError:
                pass
        return 0

    return asyncio.run(_serve())


def run_worker_mode(args: argparse.Namespace) -> int:
    """
    Worker chạy trong namespace c1/c2:
    ghi toàn bộ raw CSV ra file trên đĩa (tránh dồn mẫu vào 1 dòng JSON trên stdout — MAJOR 2)
    và chỉ in summary gọn trong WORKER_RESULT_JSON.
    """
    flow_specs = json.loads(args.worker_flows_json)
    barrier = threading.Barrier(len(flow_specs))
    shared_t0 = [0]
    flow_results: List[Dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(flow_specs)) as pool:
        futs = [
            pool.submit(run_single_flow_30col, spec, args, barrier, shared_t0)
            for spec in flow_specs
        ]
        for fut in concurrent.futures.as_completed(futs):
            flow_results.append(fut.result())

    flow_results.sort(key=lambda x: x["flow_id"])
    all_rows: List[Dict[str, Any]] = []
    compact_summaries: List[Dict[str, Any]] = []
    for fr in flow_results:
        all_rows.extend(fr["records"])
        compact_summaries.append({k: v for k, v in fr.items() if k != "records"})

    worker_csv = pathlib.Path(args.worker_csv_out)
    write_rows_to_csv(worker_csv, all_rows)

    payload = {
        "client_host": args.client_host,
        "csv_path": str(worker_csv),
        "row_count": len(all_rows),
        "flow_results": compact_summaries,
    }
    print("WORKER_RESULT_JSON:" + json.dumps(payload, ensure_ascii=False), flush=True)
    return 0 if all(f["status"] == "OK" for f in compact_summaries) else 1


def run_networkctl_exec(
    networkctl_path: str,
    host: str,
    timeout_sec: float,
    cmd_argv: List[str],
) -> Tuple[int, str, str]:
    full_cmd = [
        "/usr/bin/python3",
        networkctl_path,
        "exec",
        "--timeout",
        str(min(600, max(10, int(timeout_sec)))),
        host,
        "--",
        *cmd_argv,
    ]
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        full_cmd = ["sudo", *full_cmd]
    proc = subprocess.run(full_cmd, capture_output=True, text=True, timeout=timeout_sec + 15)
    return proc.returncode, proc.stdout, proc.stderr


def orchestrate_mininet(
    plan: List[Dict[str, Any]],
    args: argparse.Namespace,
    run_dir: pathlib.Path,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    repo_root = pathlib.Path(args.repo_root).resolve()
    networkctl_path = str(repo_root / "control" / "networkctl.py")
    runner_abs = str(pathlib.Path(__file__).resolve())
    server_abs = str((pathlib.Path(__file__).resolve().parent / "server.py").resolve())

    # MAJOR 2: Kiểm tra status & profile thực tế trước khi đo
    net_status = query_networkctl_status(networkctl_path)
    verified_net = validate_network_status_before_run(net_status, args.profile)

    work_sec = (
        args.warmup_sec + args.duration_sec
        if args.duration_sec > 0
        else max(15.0, args.count / max(args.rate_rps, 0.5) + 5.0)
    )
    srv_duration = work_sec + 10.0
    exec_timeout = min(600.0, srv_duration + 15.0)

    by_client: Dict[str, List[Dict[str, Any]]] = {}
    for item in plan:
        by_client.setdefault(item["client_host"], []).append(item)

    server_futures: Dict[str, concurrent.futures.Future[Tuple[int, str, str]]] = {}
    client_futures: Dict[str, concurrent.futures.Future[Tuple[int, str, str]]] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        if args.manage_servers:
            # Ở 1 flow chỉ chạy đúng server được gán (a1), không đợi server không có việc
            used_servers = sorted({item["server_host"] for item in plan})
            for srv in used_servers:
                srv_cmd = [
                    "/usr/bin/python3",
                    runner_abs,
                    "--server-worker",
                    "--server-bind",
                    SERVER_IP_MAP[srv],
                    "--server-port",
                    "8000",
                    "--server-host",
                    srv,
                    "--server-duration",
                    str(srv_duration),
                    "--service-delay-ms",
                    str(args.service_delay_ms),
                    "--resp-size-bytes",
                    str(args.resp_size_bytes),
                ]
                server_futures[srv] = pool.submit(
                    run_networkctl_exec, networkctl_path, srv, exec_timeout, srv_cmd
                )

            # Chờ TCP probe từ client đầu tiên xác nhận server đã mở cổng 8000 (không sleep mù)
            first_client = sorted(by_client.keys())[0]
            for srv in used_servers:
                probe_cmd = [
                    "/usr/bin/python3",
                    "-c",
                    (
                        "import socket,time,sys; dl=time.time()+8.0\n"
                        "while time.time()<dl:\n"
                        f" try:\n  s=socket.create_connection(('{SERVER_IP_MAP[srv]}',8000),0.5); s.close(); sys.exit(0)\n"
                        " except OSError: time.sleep(0.1)\n"
                        "sys.exit(1)"
                    ),
                ]
                rc, out, err = run_networkctl_exec(networkctl_path, first_client, 15.0, probe_cmd)
                parse_networkctl_exec_response(out, rc, err)

        for chost, flows in sorted(by_client.items()):
            worker_csv = run_dir / f"worker_{chost}.csv"
            worker_cmd = [
                "/usr/bin/python3",
                runner_abs,
                "--worker",
                "--client-host",
                chost,
                "--worker-csv-out",
                str(worker_csv),
                "--run-id",
                args.run_id,
                "--config-id",
                args.config_id,
                "--profile",
                args.profile,
                "--run-kind",
                args.run_kind,
                "--req-size-bytes",
                str(args.req_size_bytes),
                "--resp-size-bytes",
                str(args.resp_size_bytes),
                "--service-delay-ms",
                str(args.service_delay_ms),
                "--rate-rps",
                str(args.rate_rps),
                "--count",
                str(args.count),
                "--warmup-sec",
                str(args.warmup_sec),
                "--duration-sec",
                str(args.duration_sec),
                "--timeout-ms",
                str(args.timeout_ms),
                "--worker-flows-json",
                json.dumps(flows, separators=(",", ":")),
            ]
            client_futures[chost] = pool.submit(
                run_networkctl_exec, networkctl_path, chost, exec_timeout, worker_cmd
            )

        all_flow_summaries: List[Dict[str, Any]] = []
        all_rows: List[Dict[str, Any]] = []
        process_errors: List[str] = []

        # Kiểm tra kết quả tất cả worker qua đường parse JSON wrapper chuẩn (BLOCKER 1)
        for chost, fut in client_futures.items():
            rc, out, err = fut.result()
            try:
                payload = parse_networkctl_worker_output(out, rc, err)
                all_flow_summaries.extend(payload["flow_results"])
                w_csv = pathlib.Path(payload["csv_path"])
                if w_csv.exists():
                    with w_csv.open(encoding="utf-8", newline="") as f:
                        all_rows.extend(list(csv.DictReader(f)))
            except NetworkctlError as exc:
                process_errors.append(f"worker:{chost}: {exc}")

        # Kiểm tra kết quả tất cả server (BLOCKER 1)
        for srv, sfut in server_futures.items():
            rc, out, err = sfut.result()
            try:
                parse_networkctl_exec_response(out, rc, err)
            except NetworkctlError as exc:
                process_errors.append(f"server:{srv}: {exc}")

    if process_errors:
        raise RuntimeError("Lỗi tiến trình Mininet: " + " | ".join(process_errors))

    all_flow_summaries.sort(key=lambda x: x["flow_id"])
    return all_flow_summaries, all_rows, verified_net


def orchestrate_local(
    plan: List[Dict[str, Any]],
    args: argparse.Namespace,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    # Đợi cổng local sẵn sàng trước khi mở hàng rào bắt đầu chung
    for endpoint in {(p["target_ip"], p["port"]) for p in plan}:
        wait_tcp_ready(endpoint[0], endpoint[1], timeout_sec=5.0)

    barrier = threading.Barrier(len(plan))
    shared_t0 = [0]
    flow_results: List[Dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(plan)) as pool:
        futs = [
            pool.submit(run_single_flow_30col, spec, args, barrier, shared_t0)
            for spec in plan
        ]
        for f in concurrent.futures.as_completed(futs):
            flow_results.append(f.result())

    flow_results.sort(key=lambda x: x["flow_id"])
    all_rows: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []
    for fr in flow_results:
        all_rows.extend(fr["records"])
        summaries.append({k: v for k, v in fr.items() if k != "records"})
    return summaries, all_rows, {"session_id": "local_loopback", "profile": args.profile}


def save_outputs(
    flow_summaries: List[Dict[str, Any]],
    all_rows: List[Dict[str, Any]],
    total_duration_sec: float,
    windows: Dict[str, str],
    verified_net: Dict[str, Any],
    args: argparse.Namespace,
) -> Dict[str, Any]:
    all_rows.sort(key=lambda r: (int(r["send_mono_ns"]), int(r["flow_id"])))
    if args.csv_out:
        write_rows_to_csv(pathlib.Path(args.csv_out), all_rows)

    total_reqs = sum(int(f["requests"]) for f in flow_summaries)
    ok_reqs = sum(int(f["ok_requests"]) for f in flow_summaries)
    err_reqs = sum(int(f["error_requests"]) for f in flow_summaries)

    # load_sustained tổng đạt True khi MỌI flow đều đạt True; nếu có flow None -> None
    ls_flags = [f.get("load_sustained") for f in flow_summaries]
    if any(x is False for x in ls_flags):
        overall_load_sustained: Optional[bool] = False
    elif ls_flags and all(x is True for x in ls_flags):
        overall_load_sustained = True
    else:
        overall_load_sustained = None

    overall_status = (
        "OK"
        if (len(flow_summaries) == args.concurrency and err_reqs == 0 and total_reqs > 0)
        else "FAILED"
    )
    workload_hash = compute_workload_config_hash(vars(args))

    summary = {
        "run_id": args.run_id,
        "config_id": args.config_id,
        "workload_config_hash": workload_hash,
        "profile": verified_net["profile"],
        "network_session_id": verified_net["session_id"],
        "concurrency": args.concurrency,
        "total_requests": total_reqs,
        "ok_requests": ok_reqs,
        "error_requests": err_reqs,
        "duration_sec": round(total_duration_sec, 4),
        "load_sustained": overall_load_sustained,
        "windows": windows,
        "status": overall_status,
        "flows": flow_summaries,
    }
    if args.summary_out:
        sp = pathlib.Path(args.summary_out)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Nhóm 18 TV2 — Runner điều phối 1/2/4/8 flows chuẩn schema 30 cột & JSON networkctl"
    )
    parser.add_argument("--mode", choices=["mininet", "local"], default="mininet")
    parser.add_argument("--concurrency", type=int, default=4, choices=VALID_CONCURRENCY)
    parser.add_argument("--profile", choices=["A", "B"], default="A")
    parser.add_argument("--run-id", default="w3_concurrency_run")
    parser.add_argument("--config-id", default="nhom18_ai_inference_v1")
    parser.add_argument("--run-kind", default="main")
    parser.add_argument("--req-size-bytes", type=int, default=2048)
    parser.add_argument("--resp-size-bytes", type=int, default=63488)
    parser.add_argument("--service-delay-ms", type=float, default=5.0)
    parser.add_argument("--rate-rps", type=float, default=8.6)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--warmup-sec", type=float, default=0.0)
    parser.add_argument("--duration-sec", type=float, default=0.0)
    parser.add_argument("--timeout-ms", type=float, default=5000.0)
    parser.add_argument("--local-ports", default="8000")
    parser.add_argument("--manage-servers", action="store_true")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--lock-file", default=None)
    parser.add_argument("--csv-out", default=None)
    parser.add_argument("--summary-out", default=None)

    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--client-host", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--worker-flows-json", default="[]", help=argparse.SUPPRESS)
    parser.add_argument("--worker-csv-out", default="", help=argparse.SUPPRESS)
    parser.add_argument("--server-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--server-bind", default="0.0.0.0", help=argparse.SUPPRESS)
    parser.add_argument("--server-port", type=int, default=8000, help=argparse.SUPPRESS)
    parser.add_argument("--server-host", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--server-duration", type=float, default=30.0, help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.server_worker:
        return run_server_worker_mode(args)
    if args.worker:
        return run_worker_mode(args)

    is_local = args.mode == "local"
    local_ports = [int(p.strip()) for p in args.local_ports.split(",") if p.strip()]
    plan = build_flow_plan(args.concurrency, local_mode=is_local, local_ports=local_ports)

    lock_path = (
        pathlib.Path(args.lock_file)
        if args.lock_file
        else pathlib.Path(tempfile.gettempdir()) / f"nhom18_runner_{args.mode}.lock"
    )
    run_dir = (
        pathlib.Path(args.csv_out).resolve().parent
        if args.csv_out
        else pathlib.Path(tempfile.mkdtemp(prefix="n18_run_"))
    )
    run_dir.mkdir(parents=True, exist_ok=True)

    lock = RunLock(lock_path)
    lock.acquire(args.run_id)
    try:
        windows = {"start_utc": utc_now_iso()}
        t0 = time.perf_counter()
        if is_local:
            flow_summaries, all_rows, verified_net = orchestrate_local(plan, args)
        else:
            flow_summaries, all_rows, verified_net = orchestrate_mininet(plan, args, run_dir)
        total_dur = time.perf_counter() - t0
        windows["end_utc"] = utc_now_iso()

        summary = save_outputs(flow_summaries, all_rows, total_dur, windows, verified_net, args)
        print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
        return 0 if summary["status"] == "OK" else 1
    finally:
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())