# Chạy workload TV2 sau bản sửa ngày 01/12/2026

Các task liên quan gồm N18-006, N18-010, N18-014, N18-018 và phần chuẩn bị N18-022. Bản tích hợp lấy client/server tuần 1 từ PR #14, adapter từ PR #13 và HTML tham chiếu từ PR #12. Codex thực hiện phần sửa bổ sung theo yêu cầu trực tiếp của TV1. TV3 review kỹ thuật và TV4 kiểm chứng chéo trước khi TV1 duyệt merge.

Chạy ở thư mục gốc bản clone trong Ubuntu 24.04, dùng Python hệ thống. Kiểm tra phiên hiện tại trước thao tác.

```bash
sudo /usr/bin/python3 control/networkctl.py status
```

Khi testbed đang rảnh và bạn sở hữu phiên thử, tạo profile A. Giữ lại session_id của lệnh start để đối chiếu khi dọn.

```bash
sudo /usr/bin/python3 control/networkctl.py start --profile A
sudo /usr/bin/python3 control/networkctl.py verify
```

Lệnh dưới đây chạy một lượt, dùng thư mục kết quả mới. Thay nhãn khi chạy lại để giữ mọi raw lịch sử.

```bash
sudo /usr/bin/python3 workload/runner.py \
  --repo-root . --profile A --concurrency 8 --manage-servers \
  --run-id tv2-check-001 --count 3 \
  --csv-out results/tv2-check-001/client-requests.csv \
  --summary-out results/tv2-check-001/summary.json
```

Một flow chỉ dùng c1/a1. Từ hai flow trở lên, runner chia luân phiên c1/c2 và a1/a2. Mỗi flow có một TCP connection. Client gửi theo lịch độc lập với response và ghép phản hồi bằng ID. Các worker dùng một mốc monotonic chung qua file barrier trên filesystem dùng chung của Mininet.

`--manage-servers` tạo FIFO server của lượt đó và ghi JSONL từng request. Khi kết thúc hoặc hủy, file cancel trong thư mục riêng báo dừng các tiến trình của lượt. Ctrl+C trả mã 130 sau khi chờ cleanup. Phiên network vẫn do người đã start quản lý. Runner giữ file lock bằng khóa hệ điều hành và từ chối khi testbed có lệnh đang chạy hoặc profile lệch.

Một lượt theo thời lượng có thể dùng các tham số sau khi đã chọn offered load qua pilot.

```bash
sudo /usr/bin/python3 workload/runner.py \
  --repo-root . --profile A --concurrency 2 --manage-servers \
  --run-kind benchmark --warmup-sec 2 --duration-sec 10 \
  --req-size-bytes 1024 --resp-size-bytes 65536 --rate-rps 10 \
  --run-id tv2-duration-001 \
  --csv-out results/tv2-duration-001/client-requests.csv \
  --summary-out results/tv2-duration-001/summary.json
```

Hai flow ở cấu hình trên tạo tải ứng dụng mục tiêu 0,16384 Mbps chiều yêu cầu và 10,48576 Mbps chiều phản hồi. Đây là cấu hình kiểm tra khả năng chạy. Chọn tải bão hòa cần pilot cùng collector TV3 trước khi đo chính thức.

Mỗi lượt có thư mục `run-*` riêng dưới thư mục đầu ra, chứa config, environment, source manifest, trạng thái mạng trước/sau, bản ghi argv/mã thoát/stdout/stderr, CSV worker, JSONL server và summary. Lượt lỗi giữ failure.json cùng raw đã có. CSV và summary được chỉ định ở dòng lệnh phải dùng đường dẫn mới. Mã 0 xác nhận các response của lượt hợp lệ. Cờ load_sustained xác nhận riêng điều kiện phát tải. Cặp A/B cần cờ này bằng true ở cả hai lượt, cùng workload hash, điều kiện mạng và đủ cửa sổ đo.

Tổng hợp bằng adapter và truyền đúng thời lượng measurement đã ghi trong summary.

```bash
python3 backend/adapters/csv_parser_adapter.py \
  --csv results/tv2-duration-001/client-requests.csv --window-s 10 \
  > results/tv2-duration-001/metrics.json
```

HTML ở thư mục gốc hỗ trợ xem trước CSV và JSON metrics từ adapter. Nhập JSON giữ các thống kê Python đã tính. CSV trực tiếp dùng khoảng thời gian suy ra từ raw để xem trước. Banner trên trang ghi rõ mô hình minh họa và trạng thái chờ kiểm định cặp A/B. REST, SSE, database danh mục run và nối operator tới worker thuộc các bước triển khai tiếp của TV2.

Kiểm thử hồi quy thực hiện bằng các lệnh dưới đây. Bộ Node chạy trên máy có Node.js, phục vụ kiểm tra parser và hiển thị dữ liệu ngoại tuyến.

```bash
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s workload -p test_concurrency.py -v
node tests/test_ui_csv_preview.js
```

Sau khi workload hoàn tất, đối chiếu session_id và active_commands. Dừng phiên do bạn tạo khi đã xác nhận đúng quyền sở hữu. Các bằng chứng ngày 01/12 nằm trong [evidence bản sửa](https://github.com/Linhlss/Nhom18_HTMMT-backup/blob/codex/tv2-runner-correctness/evidence/tv2-fixes/README.md).
