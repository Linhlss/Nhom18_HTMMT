# TV2-WEB — bàn giao backend và kết quả xác minh

> Cập nhật tích hợp 03/12/2026: source chuẩn dùng tiếp là `main`; các tên nhánh/trạng thái dưới đây ghi lại đợt làm trước. Xem [review hợp nhất](review-main-integration-2026-12-03.md) để biết kiểm thử hiện tại và giới hạn VM/TV3.

Thực hiện ngày 01/12/2026 theo kế hoạch TV1 duyệt. Code ở [PR #16](https://github.com/Linhlss/Nhom18_HTMMT/pull/16), phụ thuộc [PR #15](https://github.com/Linhlss/Nhom18_HTMMT/pull/15). Đây là kiểm thử của tác giả triển khai; chưa thay review độc lập TV3/TV4 và quyết định merge/task/gate của TV1.

## Đầu ra

| Task | File/đầu ra | Bằng chứng thực hiện |
|---|---|---|
| TV2-WEB-01 | workload/config.py, runner --config, API config records | Cap 3 cùng duration/warmup, endpoint order/subset, smoke 3 flow, hash/seed và budget được kiểm tra. VM edge thực chạy c2→a2,c1→a1,c2→a2, 9/9 response; toàn bộ warmup không fallback thành mẫu đo |
| TV2-WEB-02 | backend/web/worker.py, rpc.py, process_guard.py, systemd | API user nhom18-api; worker root, release không cho API ghi; socket peer UID/allowlist; root network socket không đọc/ghi được bởi API. Session/hash CAS giữ tương thích CLI |
| TV2-WEB-03 | store.py, service.py, journal/ownership | 8 HTTP Start cùng key chỉ một run. Retry/conflict, early Cancel, API restart, SIGKILL runner/worker, cleanup có bằng chứng. Mất kết quả operator giữ recovery_required, không tự áp dụng lại |
| TV2-WEB-04 | SQLite schema 1, history/artifacts/manifest | DB reopen/v0 migration/rollback transaction/lock, hash/traversal/symlink và journal write failure có test. Reboot giữ 28 run states và artifact manifests; 542 artifact kiểm chứng checksum và SQLite integrity=ok; source SHA được đối chiếu |
| TV2-WEB-05 | SSE, results.py, TV3 contract | Replay event ID, snapshot/cursor atomic, metric từ raw CSV thật. Thiếu nguồn trả data=null + dependency_unavailable/pending; provider sai/stale/hash không được ready. Fixture có nhãn chỉ kiểm tra contract |
| TV2-WEB-06 | operator API, OpenAPI, installer/service guide | A/B × 1/2/4/8 trên VM, Confirm/Ignore/Verify, busy và stale-session guard. PCAP IPv4 TCP/8000 xác nhận path. Rollback về A thành công; rollback lỗi báo unknown và dừng đúng session qua Stop null hash |
| TV2-WEB-07 | docs/frontend-gap-report.md | BLOCKER/MAJOR/MINOR theo Studio/Live Map/Compare/History/operator và API/test cụ thể. Chưa triển khai UI thật trong phạm vi đợt backend này |

## Lệnh đã chạy và môi trường

- macOS ARM64/Python 3.13 và Ubuntu 24.04 ARM64/Python 3.12.3: unit suite của bản cuối **82 test**, exit 0; concurrency legacy **5 test**, exit 0. Node CSV preview trên macOS exit 0.
- `sudo /usr/bin/python3 scripts/verify-web-backend.py --out <unique> --fault-injection --benchmark`: vòng v3 **164 assertion đạt**, exit 0. Mỗi cấu hình có warmup 2 s + đo 10 s, 5 request/s/flow, tổng 60 request/flow và 50 mẫu sau warmup. Đây là tải kiểm thử backend, không chứng minh lợi ích throughput ở trạng thái nghẽn.
- `sudo /usr/bin/python3 scripts/verify-web-edge-cases.py --out <unique>`: endpoint order/cap/warmup/concurrent HTTP/early Cancel đạt, exit 0.
- `sudo /usr/bin/python3 scripts/verify-web-rollback.py --out <unique>`: ngắt đúng link Spine2 của session tự tạo và thêm/xóa đúng rule ICMP test để kiểm tra rollback success/failure; đạt, exit 0. Không xóa testbed khác.
- SSH tunnel macOS → VM: health/ready và lịch sử truy được; OpenAPI thực khớp schema repo sau khi cố định mô tả 422 giữa Python 3.12/3.13. Chưa có browser E2E/Windows trong môi trường kiểm tra.

Release đầy đủ đầu tiên eb0f0ea kiểm tra smoke/HTTP/fault recovery. Vòng benchmark v3 dùng runtime a2fb7c2 và driver 36dd3e3. Các sửa sau gồm Stop nullable hash cho unknown, bảo toàn kết quả operator chưa xác định và mô tả OpenAPI; release 7b38455 đã chạy lại unit/edge/rollback và reboot. Adapter kết quả 429abff bổ sung trạng thái metadata cũ/guard hash, đạt lại 82 unit trên hai môi trường và đọc metric của mọi run thành công qua HTTP tunnel. Các log ghi rõ source SHA và hash driver; không gộp chúng thành một lần chạy khác lịch sử.

## Nguồn minh chứng và các lần lỗi được giữ

Gói minh chứng đã upload vào nơi lưu riêng tư sau khi người dùng cho phép trực tiếp; commit phía máy chủ đã đối chiếu đúng bản cục bộ. Gói gồm 1.405 file đã kiểm tra SHA256 với Git blob, có raw theo run, CSV/server JSONL, summary/config/environment/source manifests, PCAP gốc và bản giải mã, HTTP/SSE, report assertion, service/installation logs, SQLite backup, worker journal, kiểm tra reboot/tunnel và SHA256SUMS. Không upload token, SSH key, socket hay image VM. Chi tiết nơi lưu và mã commit được gửi riêng cho TV1.

Các lần lỗi có thật vẫn được giữ:

- Baseline sandbox cấm bind loopback; lần được cấp quyền loopback đạt.
- Lần unit VM đầu gọi sai cwd bị lỗi import; lần từ đúng checkout đạt.
- Vòng benchmark v2 đặt điều kiện spine2 tổng byte delta=0 bị lỗi do 230 byte traffic nền; workload A/1 vẫn đạt. Vòng v3 dùng PCAP IPv4 TCP/8000, giữ counter tổng làm đối chiếu và đã đạt.
- Probe OpenAPI ban đầu khác reason phrase 422 do Python 3.12/3.13; đã cố định description, probe sau khớp.

Raw lịch sử không sửa/xóa. Public PR chỉ gồm code/test/tài liệu; người có quyền repo private mới xem raw. Source/manifest kiểm tra từng file thực chạy thay vì chỉ dựa tên branch.

## Bàn giao và giới hạn

TV2 nối frontend theo FE-01…FE-15; bắt đầu API client/config/Start/Cancel/history rồi SSE/operator, tiếp đến telemetry/Compare khi TV3 có đầu ra. TV3 review provider schema và cung cấp collector/Detect/Recommend/analyzer thật. TV4 chạy lại HTTP và browser Windows trên VM của mình. TV1 duyệt PR #15/#16 và cập nhật task/gate sau review.

Backend giữ topology 10 node, B là OpenFlow tĩnh theo subnet, Apply có Confirm. Không tự-healing, không tự đổi profile khi benchmark đang chạy. Capacity trong API được gắn configured, chưa tuyên bố tc runtime đã được collector TV3 xác minh. Ma trận kiểm thử backend không thay A/B × 4 tải × 3 repeats hay nghiệm thu thuật toán TV3. UI hiện tại vẫn minh họa/offline preview, chưa có browser → backend E2E.
