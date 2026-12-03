# MERGE-20261203 — review và tích hợp bản đầy đủ vào main

TV1 yêu cầu trực tiếp: review các nhánh còn lại, merge bản đầy đủ mới nhất,
giữ backend/giao diện mới rồi xóa nhánh đã thay thế; không đăng comment GitHub.
Yêu cầu này cho phép thực hiện merge trong đợt này. Không thay trạng thái nghiệm
thu TV4, không đóng issue/task và không tự nhận review độc lập phần UI do Codex viết.

Nguồn được review: `3fac2c87af38cba0ff142cf91375a4b24aeb3b60`.
Main trước tích hợp: `e55d0f35b72a77d1a7994a382eacfc5ab62cd954`.
Commit chuẩn bị merge chỉ bổ sung tài liệu và log kiểm thử; runtime giữ nguyên.

## Kết luận review

**APPROVE cho việc hợp nhất source hiện có vào main theo yêu cầu TV1.**
Không phát hiện BLOCKER/MAJOR mới ngăn việc hợp nhất trong các đường code đã
đọc và các ca kiểm thử bên dưới. Đây không phải xác nhận hệ thống đã hoàn thành
collector/Detect/Recommend/Compare TV3, QA Windows hoặc nghiệm thu toàn dự án.

### BLOCKER / MAJOR

Không còn phát hiện đã xác minh ở mức này trong phạm vi hợp nhất. Các bất biến
đã đối chiếu qua source và test:

- API nhận typed payload, kiểm token/origin/host; không forward lệnh root tùy ý.
  Worker kiểm lại payload, digest, socket peer UID và release được bảo vệ.
- Catalog idempotency, snapshot/cursor, lỗi lưu trữ và recovery giữ ranh giới
  API/worker. Apply yêu cầu Confirm, session/hash và testbed không có command đang chạy;
  mất kết quả operation được giữ để xác nhận, không replay Apply mù quáng.
- Runner dùng framing/Flow tuần 1, kiểm response size/ID, đồng bộ mốc t0 giữa
  namespace, giữ CLI cũ, canonical config và output CSV. Cleanup chỉ nhắm process
  có ownership/start identity; không `mn -c` hoặc dừng testbed khác.
- B là phân luồng tĩnh theo subnet, không ECMP. UI giữ metrics thiếu dưới dạng
  thiếu, không suy throughput từng link từ goodput ứng dụng; không tự Apply.
- Toàn bộ 41 file runtime thuộc backend/workload/control/topology/ui/he_thong
  được ghi checksum để đối chiếu sau merge. Không sửa runtime trong đợt này.

### MINOR / giới hạn đã xác minh

1. **Release VM chậm hơn source được merge** — `backend/web/api.py:148` và
   service `/opt/nhom18/current`. VM vẫn ở `429abff`, request thiếu token trả 401
   không có CORS nên browser có thể báo lỗi mạng. Source ứng viên đã có sửa CORS
   ở PR #18; test `test_browser_can_read_rejections_from_allowed_origin` đạt trên
   macOS và Ubuntu. Không deploy/restart dịch vụ trong đợt merge để giữ backend hiện tại.
2. **Cấu hình cổng khi mở frontend trên máy hiện tại** — `ui/dashboard.js:18`:
   URL mặc định cũ là 8080; khi HTML dùng 8080, cần chọn API 18080. URL đã lưu
   được giữ. Hướng dẫn hiện tại nằm ở `docs/ui-enterprise-handoff.md`.
3. Chưa chạy lại full Mininet fault/rollback benchmark hoặc browser Windows trong
   đợt này. Các log kiểm thử mạng trước đó giữ nguyên; unit Ubuntu bên dưới là
   bản sao source riêng, không phải phép đo traffic mới. TV3 provider vẫn là phần việc mở.

## Đối chiếu từng nhánh

| Nhánh / PR | Đánh giá và cách tích hợp |
|---|---|
| `tv2-r2-01-csv-fix` / #13, `5166fa5` | Adapter và test đã nằm trong runner mới, bổ sung kiểm CSV nhiều run/ragged/NaN, status thiếu, send-lag và cặp A/B. Không merge đè bản adapter cũ; lưu tag trước xóa |
| `tv2-fix-runner-blockers` / #14, `d5cc227` | Đã thay bằng runner `91d14c1`: giữ parse networkctl/CLI/CSV/lock, thêm framing chung, sender độc lập, shared t0 và cleanup có ownership. 5 test legacy và regression runner đạt trên hai OS. Lưu tag trước xóa |
| `tv2-ui` / #17, `1501538` | Blob HTML gốc bằng blob ở commit import `3cb05bc`; sau đó #18 nối API và UI mới thay trình bày. Không đưa HTML cũ đè dashboard hiện tại; lưu tag trước xóa |
| `codex/tv2-runner-correctness` / #15, `91d14c1` | Là ancestor của bản đầy đủ; giữ toàn bộ commit trong lịch sử main |
| `codex/tv2-web-backend` / #16, `322fda5` | Là ancestor; giữ API/worker/artifacts/provider/session guard và toàn bộ lịch sử backend |
| `claude/tv2-dashboard-integration` / #18, `e8d2647` | Là ancestor; giữ HTTP/SSE/CORS/action handlers và cấu hình server bất biến |
| `codex/tv2-enterprise-ui`, `3fac2c8` | Bản đầy đủ gồm `e924d42` giao diện và `5de61ca` highlight. Dùng làm head tích hợp, không rollback sang các bản tham chiếu |

Các PR cũ được đóng nếu đã được tích hợp hoặc thay thế; không đăng comment/review
comment. Các nhánh được xóa sau khi xác minh main chứa đúng runtime và lịch sử
quan trọng. Worktree có file chưa commit được giữ, chuyển detached trước khi xóa
nhánh local. Backup Git/file cục bộ được lưu trong `.local/main-merge-backup-*`.

## Lệnh thực chạy và evidence

| Môi trường | Lệnh / kiểm tra | Kết quả |
|---|---|---|
| macOS ARM64 / Python 3.13 | venv backend: `python -m unittest discover -s tests -v` | 83 test, 14.959 s, exit 0 |
| Ubuntu 24.04 ARM64 / Python 3.12.3 | `git archive` source vào `/tmp/nhom18-merge-review-3fac2c87af38`, dùng `/opt/nhom18/venv/bin/python -m unittest discover -s tests -v` | 83 test, 14.919 s, exit 0 |
| macOS | venv: `python workload/test_concurrency.py` | 5 test, exit 0 |
| Ubuntu, thư mục source riêng | `/opt/nhom18/venv/bin/python workload/test_concurrency.py` | 5 test, exit 0; 8 luồng loopback, không dùng Mininet |
| macOS / Node | `node --test tests/test_ui_api_client.js tests/test_ui_csv_preview.js tests/test_ui_presentation.js` | 18 test entries, exit 0 (16 presentation + 2 script regression) |
| VM, chỉ đọc API | health/ready, network/status, history, systemctl | Ready 200; API/worker active; Profile B, active_commands=0; 29 run ở thời điểm đọc |
| Git | ancestor check #15/#16/#18, blob import UI, diff/checksum runtime | Đạt; không đổi source backend/UI khi chuẩn bị merge |

[Log kiểm thử](../evidence/merge/2026-12-03/README.md). Thao tác merge và dọn refs
thực hiện sau khi có các kết quả trên, với kiểm tra SHA trước/sau trên GitHub.
Người nhận: TV1 dùng `main`, TV2 phát triển tiếp từ main; TV3/TV4 giữ phần việc và
nghiệm thu riêng. Không thay raw evidence hoặc khóa truy cập VM.
