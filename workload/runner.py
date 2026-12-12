#!/usr/bin/env python3
"""Coordinate the documented open-loop client through networkctl or local TCP.

Keeps the week-1 protocol, per-request CSV and server evidence shared with smoke tests.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import socket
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

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from workload.client import CSV_COLUMNS, Flow, load_check
from workload.config import load as load_config, flow_plan as canonical_flow_plan, effective_hash, ConfigError
from workload.framing import HEADER as HEADER_STRUCT, MAX_FRAME_BYTES
from workload.protocol import MAX_ID_CHARS, MAX_SEQ, min_request_bytes, min_response_bytes
from workload.server import Server
from tools.evidence import environment, source_manifest

HEADER_SIZE = HEADER_STRUCT.size
CSV_COLUMNS_30 = CSV_COLUMNS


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
        "timeout_ms": float(cfg["timeout_ms"]),
        "protocol": "tcp-binary-v1",
        "assignment": "round_robin_c1_c2_a1_a2",
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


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
    if not isinstance(inner_rc, int) or isinstance(inner_rc, bool):
        raise NetworkctlError("json_error", "networkctl exec has no integer returncode")
    if not isinstance(envelope.get("stdout", ""), str) or not isinstance(envelope.get("stderr", ""), str):
        raise NetworkctlError("json_error", "networkctl output fields must be strings")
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
            if not isinstance(data, dict) or not isinstance(data.get("flow_results"), list):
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
    """Đường xử lý thống nhất dùng trong Mininet và trong bộ test hồi quy fixture JSON.

    Worker trả mã 1 kèm WORKER_RESULT_JSON khi đã đo xong nhưng có yêu cầu lỗi (ví dụ quá tải).
    Đó là kết quả đo hợp lệ của một lượt FAILED, khác với worker bị sập và không có kết quả.
    """
    try:
        parsed = parse_networkctl_exec_response(raw_stdout, cli_returncode, cli_stderr)
    except NetworkctlError as error:
        if error.kind != "process_failed" or error.returncode != 1:
            raise
        try:
            payload = extract_worker_payload(json.loads(raw_stdout)["stdout"])
        except (NetworkctlError, KeyError):
            raise error from None
        if not any(isinstance(flow, dict) and flow.get("status") == "FAILED" for flow in payload["flow_results"]):
            raise error from None
        return payload
    return extract_worker_payload(parsed["stdout"])


def server_finished_with_errors(raw_stdout: str, run_id: str) -> bool:
    """True khi server tự kết thúc và báo lỗi request, không phải bị sập giữa chừng."""
    try:
        envelope = json.loads(raw_stdout)
        summary = json.loads(envelope["stdout"].strip().splitlines()[-1])
        return (envelope["returncode"] == 1 and summary["run_id"] == run_id and summary["exit_code"] == 1
                and isinstance(summary["served"], int))
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        return False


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
        fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if os.name == "nt":
                import msvcrt
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b" ")
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            os.close(fd)
            raise RuntimeError(f"Another runner holds {self.lock_path}") from error
        self._fd = fd
        os.lseek(fd, 0, os.SEEK_SET)
        os.ftruncate(fd, 0)
        os.write(fd, json.dumps({"pid": os.getpid(), "run_id": run_id, "utc": utc_now_iso()}).encode())

    def release(self) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        # Keep the inode. Unlinking it can let two processes lock different files.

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

    if status_payload.get("success", True) is not True:
        raise RuntimeError("networkctl status failed")
    if status_payload.get("datapath_ok") is False:
        raise RuntimeError("Open vSwitch đã mất luật hoặc giới hạn băng thông; hãy dừng rồi khởi động lại testbed: "
                           + "; ".join(map(str, status_payload.get("datapath_problems") or [])))
    actual_profile = str(status_payload.get("profile") or "").upper()
    session_id = str(status_payload.get("session_id") or "")
    if not session_id:
        raise RuntimeError("networkctl status has no session_id")
    if not actual_profile:
        raise RuntimeError("Không đọc được profile thực tế từ networkctl.py status.")
    if actual_profile != requested_profile.upper():
        raise RuntimeError(
            f"Lệch profile: yêu cầu Profile {requested_profile.upper()} nhưng testbed đang chạy Profile {actual_profile}."
        )
    return {"session_id": session_id, "profile": actual_profile, "config_hash": status_payload.get("config_hash")}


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


def release_start(args, client_host, shared_start):
    """A file barrier spans c1/c2, which share the VM filesystem and monotonic clock."""
    if args.sync_dir:
        sync = pathlib.Path(args.sync_dir)
        (sync / f"ready-{client_host}").write_text("ready")
        deadline = time.monotonic() + 20
        while not (sync / "start.json").exists():
            if (sync / "cancel").exists() or time.monotonic() >= deadline:
                raise RuntimeError("Run cancelled or coordinator start barrier timed out")
            time.sleep(0.01)
        shared_start[0] = json.loads((sync / "start.json").read_text())["t0_mono_ns"]
    else:
        shared_start[0] = time.monotonic_ns() + 50_000_000


def run_single_flow_30col(
    flow_cfg: Dict[str, Any],
    args: argparse.Namespace,
    start_barrier: Optional[threading.Barrier] = None,
    shared_start_mono_ns: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Reuse the existing open-loop sender, response validator and load calculation."""
    start = shared_start_mono_ns if shared_start_mono_ns is not None else [0]
    horizon = args.warmup_sec + args.duration_sec if args.duration_sec > 0 else args.count / args.rate_rps
    cfg = {
        "config_id": args.config_id,
        "run_kind": args.run_kind,
        "workload": {"req_size_bytes": args.req_size_bytes, "resp_size_bytes": args.resp_size_bytes,
                     "rate_rps_per_flow": args.rate_rps, "service_delay_ms": args.service_delay_ms},
        "execution": {"warmup_sec": args.warmup_sec, "duration_sec": horizon - args.warmup_sec,
                      "max_requests_per_flow": None if args.duration_sec > 0 else args.count,
                      "timeout_ms": args.timeout_ms},
    }
    if getattr(args, "canonical_config", None):
        cfg = args.canonical_config
    plan = {"flow_id": flow_cfg["flow_id"],
            "server": {"name": flow_cfg["server_host"], "ip": flow_cfg["target_ip"], "port": flow_cfg["port"]}}
    flow_args = argparse.Namespace(run_id=args.run_id, profile=args.profile, client_name=flow_cfg["client_host"],
                                   cancel_event=getattr(args, "cancel_event", threading.Event()))
    flow = Flow(cfg, plan, flow_args, start)
    started = time.monotonic()
    connected = flow.connect(time.monotonic() + min(5, args.timeout_ms / 1000))
    barrier_error = None
    try:
        if not connected and start_barrier is not None:
            start_barrier.abort()
        if start_barrier is not None:
            start_barrier.wait(timeout=30)
        else:
            release_start(args, flow_cfg["client_host"], start)
    except (threading.BrokenBarrierError, RuntimeError) as error:
        barrier_error = str(error) or "A flow failed before the start barrier"
        if flow.sock is not None:
            flow.sock.close()
            flow.sock = None
        flow.conn_error = barrier_error
        start[0] = start[0] or time.monotonic_ns()
    try:
        flow.run()
        if args.duration_sec > 0:
            end_ns = start[0] + int(horizon * 1e9)
            flow.cancel_event.wait(max(0, (end_ns - time.monotonic_ns()) / 1e9))
    finally:
        if flow.sock is not None:
            flow.sock.close()
    rows = list(flow.rows.values())
    _, sustained = load_check([flow], args.rate_rps)
    measured_sends = [r for r in rows if r["is_warmup"] == 0 and r["send_mono_ns"] != ""]
    span = (measured_sends[-1]["send_mono_ns"] - measured_sends[0]["send_mono_ns"]) / 1e9 if len(measured_sends) >= 2 else 0
    ok = sum(r["status"] == "OK" for r in rows)
    valid = bool(rows) and ok == len(rows) and not flow.unmatched and not flow.errors
    return {
        "flow_id": flow_cfg["flow_id"], "client_host": flow_cfg["client_host"],
        "server_host": flow_cfg["server_host"], "requests": len(rows), "ok_requests": ok,
        "error_requests": len(rows) - ok + len(flow.unmatched),
        "duration_sec": time.monotonic() - started, "t0_mono_ns": start[0],
        "actual_rate_rps": (len(measured_sends) - 1) / span if span > 0 else None,
        "send_lag_p95_ms": percentile_nearest_rank([r["send_lag_ms"] for r in measured_sends], 95),
        "load_sustained": sustained if valid else False,
        "status": "OK" if valid else "FAILED", "error": barrier_error or flow.conn_error or "; ".join(flow.errors),
        "records": rows,
    }


def write_rows_to_csv(csv_path: pathlib.Path, rows: Sequence[Dict[str, Any]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS_30)
        writer.writeheader()
        writer.writerows(rows)


def run_server_worker_mode(args: argparse.Namespace) -> int:
    """Use the same FIFO server and frame validation as the week-1 smoke test."""
    server_args = argparse.Namespace(
        bind=args.server_bind, port=args.server_port, host_name=args.server_host,
        run_id=args.run_id, out=args.server_out, expect_requests=0,
        max_runtime=args.server_duration, fault="none", fault_seq=3,
        stop_file=str(pathlib.Path(args.sync_dir) / "cancel") if args.sync_dir else None,
    )
    return Server(server_args).run()


def run_worker_mode(args: argparse.Namespace) -> int:
    """
    Worker chạy trong namespace c1/c2:
    ghi toàn bộ raw CSV ra file trên đĩa (tránh dồn mẫu vào 1 dòng JSON trên stdout — MAJOR 2)
    và chỉ in summary gọn trong WORKER_RESULT_JSON.
    """
    flow_specs = json.loads(args.worker_flows_json)
    shared_t0 = [0]
    barrier = threading.Barrier(len(flow_specs), action=lambda: release_start(args, args.client_host, shared_t0))
    flow_results: List[Dict[str, Any]] = []

    args.cancel_event = threading.Event()
    watcher_done = threading.Event()
    def watch_cancel():
        while not watcher_done.wait(0.05):
            if args.sync_dir and (pathlib.Path(args.sync_dir) / "cancel").exists():
                args.cancel_event.set()
                return
    watcher = threading.Thread(target=watch_cancel, daemon=True)
    watcher.start()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(flow_specs)) as pool:
            futs = [pool.submit(run_single_flow_30col, spec, args, barrier, shared_t0) for spec in flow_specs]
            for fut in concurrent.futures.as_completed(futs):
                flow_results.append(fut.result())
    finally:
        watcher_done.set()
        watcher.join()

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
    plan: List[Dict[str, Any]], args: argparse.Namespace, run_dir: pathlib.Path,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    networkctl_path = str(pathlib.Path(args.repo_root).resolve() / "control" / "networkctl.py")
    runner_path = str(pathlib.Path(__file__).resolve())
    net_status = query_networkctl_status(networkctl_path)
    (run_dir / "network-before.json").write_text(json.dumps(net_status, indent=2))
    verified_net = validate_network_status_before_run(net_status, args.profile)
    if net_status.get("active_commands", 0):
        raise RuntimeError("Testbed already has active commands. Finish their run before starting another.")
    for key, actual in (("expected_session_id", "session_id"), ("expected_network_config_hash", "config_hash")):
        if getattr(args, key, None) is not None and getattr(args, key) != net_status.get(actual):
            raise RuntimeError("Network changed before runner admission")
    sync = run_dir / "sync"
    sync.mkdir()
    work_sec = args.warmup_sec + args.duration_sec if args.duration_sec > 0 else args.count / args.rate_rps
    server_duration = work_sec + args.timeout_ms / 1000 + 20
    exec_timeout = server_duration + 10
    by_client = {}
    for item in plan:
        by_client.setdefault(item["client_host"], []).append(item)
    servers = {}
    clients = {}
    summaries, rows, errors = [], [], []
    collector = None
    if getattr(args, 'collect_links', False):
        from measurement.link_monitor import Collector
        collector = Collector(run_dir / 'tv3-capture.json')
        collector.prepare()

    def execute(label, host, command, timeout=exec_timeout):
        try:
            if args.ownership_dir:
                command = ["/usr/bin/python3", str(ROOT / 'backend/process_guard.py'),
                           "--directory", args.ownership_dir, "--label", label, "--", *command]
            rc, out, err = run_networkctl_exec(networkctl_path, host, timeout, command)
            record = {"host": host, "argv": command, "returncode": rc, "stdout": out, "stderr": err}
        except Exception as error:
            record = {"host": host, "argv": command, "error": str(error)}
            raise
        finally:
            (run_dir / f"exec-{label}.json").write_text(json.dumps(record, indent=2))
        return rc, out, err

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        try:
            if args.manage_servers:
                for host in sorted({item["server_host"] for item in plan}):
                    command = ["/usr/bin/python3", runner_path, "--server-worker",
                               "--server-bind", SERVER_IP_MAP[host], "--server-host", host,
                               "--run-id", args.run_id, "--server-duration", str(server_duration),
                               "--sync-dir", str(sync), "--server-out", str(run_dir / host)]
                    servers[host] = pool.submit(execute, host, host, command)
                first_client = sorted(by_client)[0]
                for host in servers:
                    probe = ("import socket,time,sys\ndl=time.monotonic()+8\n"
                             "while time.monotonic()<dl:\n"
                             f" try:\n  s=socket.create_connection(('{SERVER_IP_MAP[host]}',8000),0.5); s.close(); sys.exit(0)\n"
                             " except OSError: time.sleep(0.05)\nsys.exit(1)")
                    rc, out, err = execute(f"ready-{host}", first_client, ["/usr/bin/python3", "-c", probe], 15)
                    parse_networkctl_exec_response(out, rc, err)
            for host, flows in by_client.items():
                command = ["/usr/bin/python3", runner_path, "--worker", "--client-host", host,
                           "--sync-dir", str(sync), "--worker-csv-out", str(run_dir / f"worker_{host}.csv"),
                           "--worker-flows-json", json.dumps(flows)]
                for name in ("run_id", "config_id", "profile", "run_kind", "req_size_bytes", "resp_size_bytes",
                             "service_delay_ms", "rate_rps", "count", "warmup_sec", "duration_sec", "timeout_ms"):
                    command.extend(["--" + name.replace("_", "-"), str(getattr(args, name))])
                if args.config:
                    command.extend(["--config", str(pathlib.Path(args.config).resolve())])
                clients[host] = pool.submit(execute, host, host, command)

            deadline = time.monotonic() + 20
            while not all((sync / f"ready-{host}").exists() for host in clients):
                if any(future.done() for future in clients.values()):
                    raise RuntimeError("A client worker exited before the shared start barrier")
                if time.monotonic() >= deadline:
                    raise RuntimeError("Workers did not reach the shared start barrier")
                time.sleep(0.01)
            before_start = validate_network_status_before_run(query_networkctl_status(networkctl_path), args.profile)
            if before_start != verified_net:
                raise RuntimeError("Network session/configuration changed while preparing the run")
            t0 = time.monotonic_ns() + 200_000_000
            pending = sync / "start.tmp"
            pending.write_text(json.dumps({"t0_mono_ns": t0}))
            pending.replace(sync / "start.json")
            if collector:
                start = t0 + int(args.warmup_sec * 1e9)
                collector.start(start, start + int(args.duration_sec * 1e9))
            for host, future in clients.items():
                rc, out, err = future.result()
                payload = parse_networkctl_worker_output(out, rc, err)
                expected_ids = sorted(item["flow_id"] for item in by_client[host])
                if sorted(item["flow_id"] for item in payload["flow_results"]) != expected_ids:
                    raise RuntimeError(f"Worker {host} returned unexpected flow IDs")
                csv_path = run_dir / f"worker_{host}.csv"
                if pathlib.Path(payload.get("csv_path", "")).resolve() != csv_path.resolve():
                    raise RuntimeError(f"Worker {host} returned an unexpected CSV path")
                with csv_path.open(encoding="utf-8", newline="") as source:
                    reader = csv.DictReader(source)
                    if reader.fieldnames != CSV_COLUMNS_30:
                        raise RuntimeError(f"Worker {host} CSV schema mismatch")
                    worker_rows = list(reader)
                if len(worker_rows) != payload.get("row_count") or not worker_rows:
                    raise RuntimeError(f"Worker {host} CSV row count mismatch or empty output")
                summaries.extend(payload["flow_results"])
                rows.extend(worker_rows)
        finally:
            # Only these workers/servers observe this unique run's cancellation file.
            (sync / "cancel").touch()
            requests_failed = False
            for host, future in clients.items():
                try:
                    rc, out, err = future.result()
                    payload = parse_networkctl_worker_output(out, rc, err)
                    requests_failed |= any(flow.get("status") != "OK" for flow in payload["flow_results"])
                except Exception as error:
                    errors.append(f"{host}: {error}")
            for host, future in servers.items():
                try:
                    rc, out, err = future.result()
                    # A timed-out client closes its connection, so its server reports send errors too.
                    if requests_failed and server_finished_with_errors(out, args.run_id):
                        continue
                    parse_networkctl_exec_response(out, rc, err)
                except Exception as error:
                    errors.append(f"{host}: {error}")
            (run_dir / "process-errors.json").write_text(json.dumps(errors, indent=2))
            if collector:
                collector.finish()
    if errors:
        raise RuntimeError("Run processes failed: " + " | ".join(errors))
    after_status = query_networkctl_status(networkctl_path)
    (run_dir / "network-after.json").write_text(json.dumps(after_status, indent=2))
    after = validate_network_status_before_run(after_status, args.profile)
    if after != verified_net:
        raise RuntimeError("Network session/configuration changed during the run")
    summaries.sort(key=lambda item: item["flow_id"])
    return summaries, rows, verified_net


def orchestrate_local(
    plan: List[Dict[str, Any]],
    args: argparse.Namespace,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    # Đợi cổng local sẵn sàng trước khi mở hàng rào bắt đầu chung
    for endpoint in {(p["target_ip"], p["port"]) for p in plan}:
        wait_tcp_ready(endpoint[0], endpoint[1], timeout_sec=5.0)

    shared_t0 = [0]
    barrier = threading.Barrier(len(plan), action=lambda: release_start(args, "local", shared_t0))
    flow_results: List[Dict[str, Any]] = []

    args.cancel_event = threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(plan)) as pool:
        futs = [pool.submit(run_single_flow_30col, spec, args, barrier, shared_t0) for spec in plan]
        try:
            for future in concurrent.futures.as_completed(futs):
                flow_results.append(future.result())
        finally:
            args.cancel_event.set()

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
    all_rows.sort(key=lambda r: (int(r["send_mono_ns"] or 0), int(r["flow_id"])))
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
        if (len(flow_summaries) == args.concurrency and all(f["status"] == "OK" for f in flow_summaries) and err_reqs == 0 and total_reqs > 0)
        else "FAILED"
    )
    canonical = getattr(args, "canonical_config", None)
    workload_hash = effective_hash(canonical) if canonical else compute_workload_config_hash(vars(args))
    starts = {flow.get("t0_mono_ns") for flow in flow_summaries}
    start_ns = starts.pop() if len(starts) == 1 else None
    if start_ns is not None and args.duration_sec > 0:
        measurement_start = start_ns + int(args.warmup_sec * 1e9)
        measurement_end = measurement_start + int(args.duration_sec * 1e9)
        windows.update(t0_mono_ns=start_ns, measurement_start_mono_ns=measurement_start,
                       measurement_end_mono_ns=measurement_end, expected_window_s=args.duration_sec,
                       measurement_window_complete=time.monotonic_ns() >= measurement_end)
    else:
        windows["measurement_window_complete"] = False

    summary = {
        "run_id": args.run_id,
        "config_id": args.config_id,
        "workload_config_hash": workload_hash,
        "hash_schema_version": 2 if canonical else 1,
        "config_sha256": canonical.get("_config_sha256") if canonical else None,
        "data_source": "local_loopback" if args.mode == "local" else "real",
        "network_config_hash": verified_net.get("config_hash"),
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
    parser.add_argument("--config", help="Validated canonical workload JSON; overrides workload flags")
    parser.add_argument("--ownership-dir", help=argparse.SUPPRESS)
    parser.add_argument("--expected-session-id", help=argparse.SUPPRESS)
    parser.add_argument("--expected-network-config-hash", help=argparse.SUPPRESS)
    parser.add_argument("--concurrency", type=int, default=4)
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
    parser.add_argument("--collect-links", action="store_true", help="Record link evidence on a managed Mininet run")

    parser.add_argument("--sync-dir", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--server-out", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--client-host", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--worker-flows-json", default="[]", help=argparse.SUPPRESS)
    parser.add_argument("--worker-csv-out", default="", help=argparse.SUPPRESS)
    parser.add_argument("--server-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--server-bind", default="0.0.0.0", help=argparse.SUPPRESS)
    parser.add_argument("--server-port", type=int, default=8000, help=argparse.SUPPRESS)
    parser.add_argument("--server-host", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--server-duration", type=float, default=30.0, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    args.canonical_config = None
    if args.config:
        try:
            args.canonical_config = load_config(args.config)
        except (OSError, ConfigError) as error:
            parser.error(str(error))
        cfg = args.canonical_config
        args.config_id, args.run_kind = cfg['config_id'], cfg['run_kind']
        for attr, key in (('rate_rps', 'rate_rps_per_flow'), ('concurrency', 'concurrency'),
                          ('req_size_bytes', 'req_size_bytes'), ('resp_size_bytes', 'resp_size_bytes'),
                          ('service_delay_ms', 'service_delay_ms')):
            setattr(args, attr, cfg['workload'][key])
        for key in ('warmup_sec', 'duration_sec', 'timeout_ms'):
            setattr(args, key, cfg['execution'][key])
        args.count = cfg['execution'].get('max_requests_per_flow') or 1
    elif args.concurrency not in VALID_CONCURRENCY:
        parser.error('legacy concurrency must be 1, 2, 4, 8')
    for name in ("rate_rps", "service_delay_ms", "warmup_sec", "duration_sec", "timeout_ms", "server_duration"):
        if not math.isfinite(getattr(args, name)):
            parser.error(f"{name} must be finite")
    if not 0 < args.rate_rps <= 1000 or not 0 <= args.service_delay_ms <= 10_000:
        parser.error("rate must be in (0, 1000], delay in [0, 10000] ms")
    if args.warmup_sec < 0 or args.duration_sec < 0 or not 0 < args.timeout_ms <= 60_000 or args.count < 1:
        parser.error("invalid warmup, duration, count or timeout")
    if args.duration_sec == 0 and args.warmup_sec != 0:
        parser.error("warmup requires duration mode")
    if args.run_kind == "benchmark" and (args.warmup_sec < 2 or args.duration_sec < 10):
        parser.error("benchmark requires warmup >= 2 s and duration >= 10 s")
    work = args.warmup_sec + args.duration_sec if args.duration_sec > 0 else args.count / args.rate_rps
    if work + args.timeout_ms / 1000 + 30 >= 600 or work * args.rate_rps > MAX_SEQ:
        parser.error("run exceeds the networkctl execution limit")
    for name, minimum in (("req_size_bytes", min_request_bytes()), ("resp_size_bytes", min_response_bytes())):
        if not minimum <= getattr(args, name) <= MAX_FRAME_BYTES:
            parser.error(f"{name} must be in [{minimum}, {MAX_FRAME_BYTES}]")
    for name in ("run_id", "config_id"):
        if not 1 <= len(getattr(args, name)) <= MAX_ID_CHARS or not getattr(args, name).isascii():
            parser.error(f"{name} must contain 1..{MAX_ID_CHARS} ASCII characters")
    if args.server_worker and (not args.server_out or not args.server_host):
        parser.error("server worker requires server-out and server-host")
    return args


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.server_worker:
        return run_server_worker_mode(args)
    if args.worker:
        return run_worker_mode(args)

    for output in (args.csv_out, args.summary_out):
        if output and pathlib.Path(output).exists():
            print(f"Output already exists, choose a new path: {output}", file=sys.stderr)
            return 2
    is_local = args.mode == "local"
    local_ports = [int(p.strip()) for p in args.local_ports.split(",") if p.strip()]
    if args.canonical_config:
        plan = [{"flow_id": f['flow_id'], "client_host": f['client']['name'],
                 "server_host": f['server']['name'],
                 "target_ip": '127.0.0.1' if is_local else f['server']['ip'],
                 "port": local_ports[f['flow_id'] % len(local_ports)] if is_local else f['server']['port']}
                for f in canonical_flow_plan(args.canonical_config)]
    else:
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
    run_dir = pathlib.Path(tempfile.mkdtemp(prefix="run-", dir=run_dir))

    lock = RunLock(lock_path)
    try:
        lock.acquire(args.run_id)
        (run_dir / "config.json").write_text(json.dumps(vars(args), indent=2))
        (run_dir / "environment.json").write_text(json.dumps(environment(), indent=2))
        (run_dir / "source-manifest.json").write_text(json.dumps(
            source_manifest(["workload", "control", "topology", "tools", "backend", "measurement"]), indent=2))
        windows = {"start_utc": utc_now_iso()}
        t0 = time.perf_counter()
        if is_local:
            flow_summaries, all_rows, verified_net = orchestrate_local(plan, args)
        else:
            flow_summaries, all_rows, verified_net = orchestrate_mininet(plan, args, run_dir)
        total_dur = time.perf_counter() - t0
        windows["end_utc"] = utc_now_iso()

        summary = save_outputs(flow_summaries, all_rows, total_dur, windows, verified_net, args)
        summary["evidence_dir"] = str(run_dir)
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
        write_rows_to_csv(run_dir / "client-requests.csv", all_rows)
        print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
        return 0 if summary["status"] == "OK" else 1
    except (Exception, KeyboardInterrupt) as error:
        failure = {"run_id": args.run_id, "status": "FAILED", "error": str(error), "evidence_dir": str(run_dir)}
        (run_dir / "failure.json").write_text(json.dumps(failure, indent=2))
        print(json.dumps(failure), file=sys.stderr)
        if args.summary_out:
            pathlib.Path(args.summary_out).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(args.summary_out).write_text(json.dumps(failure, indent=2))
        return 130 if isinstance(error, KeyboardInterrupt) else 1
    finally:
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
