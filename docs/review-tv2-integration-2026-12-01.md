# Đánh giá TV2, ứng dụng và bộ đo ngày 01/12/2026

Repo nhóm là [Linhlss/Nhom18_HTMMT](https://github.com/Linhlss/Nhom18_HTMMT). Mốc đọc ban đầu gồm main `e55d0f3`, PR #14 `d5cc227`, PR #13 `5166fa5` và PR #12 `ff8dfe2`. Nhánh UI cũng chỉ có HTML tham chiếu. Bản sửa bổ sung trong lượt này do Codex thực hiện theo yêu cầu trực tiếp của TV1, trên nhánh `codex/tv2-runner-correctness`. Báo cáo dùng code và minh chứng kỹ thuật để đánh giá tiến độ. Việc nghiệm thu chéo tiếp tục thuộc TV3/TV4 và TV1.

**Dự án đã có nền tảng mạng và workload chạy thật. Ứng dụng web hoàn chỉnh còn cần web backend, frontend kết nối dữ liệu thật và chuỗi telemetry.** HTML đang phục vụ minh họa và xem tệp ngoại tuyến. Python adapter xử lý CSV bằng dòng lệnh. Networkctl cung cấp điều khiển cục bộ qua CLI/Unix socket. Luồng trình duyệt → HTTP API → worker → Mininet → telemetry → trình duyệt còn cần triển khai.

```mermaid
flowchart LR
  R[Workload runner] -->|CLI JSON| N[networkctl và Mininet]
  R --> D[CSV và JSONL]
  D --> P[Python CSV adapter]
  P --> J[JSON metrics]
  J -->|nhập tệp| U[HTML xem trước]
  D -->|nhập CSV xem trước| U
  U -. REST và SSE còn thiếu .-> A[Web API và worker ứng dụng]
  A -. cần tích hợp .-> N
```

Minh chứng đầy đủ được lưu tại repo sao lưu riêng tư của TV1. Người review cần quyền đọc repo đó để kiểm tra raw.

**Các lỗi đã sửa trong bản tích hợp**

| Vấn đề | Cách sửa và bằng chứng |
|---|---|
| Runner nhận response sai kích thước nhưng vẫn ghi OK | Dùng lại Flow và framing tuần 1, kiểm tra ID, run/flow/seq, kích thước và trạng thái. Test short_response_is_rejected tái hiện ca sai size và yêu cầu FAILED |
| Vòng gửi chờ response trước khi gửi tiếp | Dùng sender và receiver độc lập của client tuần 1. Test sends_are_independent_of_responses buộc server đợi đủ ba request rồi mới trả response theo thứ tự đảo |
| Hai namespace có mốc bắt đầu riêng | File barrier xác nhận cả c1/c2 đã kết nối, coordinator phát một t0 monotonic. Các lượt VM đối chiếu t0 giữa mọi flow |
| Worker dùng giao thức khác smoke test, server thiếu FIFO và raw request | Runner dùng chung Server/Flow/framing, giữ CLI tuần 1 và JSONL từng request |
| Test concurrency phụ thuộc module chưa có trong nhánh #14 | Tích hợp adapter và test từ PR #13 vào cùng nhánh sửa |
| Parse JSON thiếu kiểm tra kiểu, thiếu worker payload | Kiểm tra wrapper, returncode, success và dạng flow_results. Worker thiếu CSV, sai schema, sai số dòng hoặc flow ID trả lỗi |
| Summary có thể báo thành công khi một flow FAILED | Kiểm tra trạng thái mọi flow, số flow, tổng request và lỗi trước khi trả mã 0 |
| Lock O_EXCL có thể còn sau khi process chết | Dùng khóa hệ điều hành trên inode ổn định. Hệ điều hành giải phóng lock khi process kết thúc |
| Hủy lượt và timeout khó kiểm chứng cleanup | Cancel file riêng cho từng lượt, Ctrl+C trả 130, chờ worker/server kết thúc. VM kiểm tra active_commands về 0 |
| Raw bị ghi đè hoặc thiếu trạng thái cuối khi thất bại | Từ chối đường dẫn output đã tồn tại, thư mục run riêng, giữ failure.json và raw worker, ghi config/network state/command record |
| CSV trộn nhiều run, sai số cột hoặc thiếu send_lag vẫn có thể được chấp nhận | Parser từ chối dòng lệch schema và nhiều run_id. Thiếu send_lag cho kết quả load_sustained chưa xác định |
| Cặp A/B có cửa sổ NaN hoặc thiếu điều kiện mạng | Kiểm tra cửa sổ hữu hạn dương, hai run ID khác nhau, cùng cửa sổ và điều kiện mạng có ghi nhận |
| HTML đọc schema cũ, P95 sai, warmup bị đưa lại vào thống kê | Đọc tên cột hiện hành, CSV có trích dẫn, nearest-rank, tập rỗng hiện chưa có dữ liệu, loại residual âm. Hỗ trợ nhập JSON từ adapter Python |
| HTML thông báo Apply thành công và cặp tương đương khi chỉ đổi state | Banner minh họa, thông báo đổi profile minh họa, bảng Compare giữ trạng thái chờ kiểm định metadata |

Các file chính gồm [runner](../workload/runner.py), [client](../workload/client.py), [server](../workload/server.py), [adapter](../backend/adapters/csv_parser_adapter.py), [parser xem trước](../ui/csv-preview.js), [test runner](../tests/test_runner.py), [test CSV](../tests/test_csv_parser_adapter.py) và [test Node](../tests/test_ui_csv_preview.js). [Hướng dẫn chạy](runner-guide.md) ghi lệnh và đầu ra.

**Kiểm chứng thực tế và giới hạn**

Môi trường Ubuntu 24.04.5 ARM64 trên UTM của TV1 dùng Python 3.12.3, Mininet và Open vSwitch từ APT. Codex thao tác qua SSH. Môi trường này tiếp tục là máy của TV1. E09 còn cần người nhận tự chạy trên máy của mình. [Raw, source manifest và mã thoát](https://github.com/Linhlss/Nhom18_HTMMT-backup/blob/codex/tv2-runner-correctness/evidence/tv2-fixes/README.md) cho phép đối chiếu từng lượt với code.

| Phạm vi kiểm tra | Kết quả bản sửa |
|---|---|
| Unit trong tests trên Ubuntu | 52/52, mã 0 |
| Concurrency loopback trên Ubuntu | 5/5, mã 0 |
| 1/2/4/8 flow qua Mininet trên cả A và B | 8/8 lượt đạt, mỗi flow nhận đủ 3 response |
| Hai lượt theo thời lượng, warmup 2 s và measurement 10 s | Mỗi profile có 240/240 response, load_sustained true |
| Profile lệch, thiếu server, Ctrl+C | Mã lỗi lần lượt 1, 1, 130 đúng kỳ vọng; active_commands về 0 |
| Smoke tuần 1 và ca âm tính | Bài kiểm tra tổng trả mã 0 |
| Ping/iperf3 và converter hiện có | Chạy riêng trên profile A, bài kiểm tra tổng trả mã 0 |
| HTML parser và JSON từ Python | Script Node hồi quy đạt |
| Trình duyệt và ứng dụng Windows | Chưa xác minh trực tiếp. Công cụ trình duyệt cục bộ báo không khả dụng trong phiên |

Tỷ lệ test Python cuối đạt 57/57 = 100% trong các bộ nêu trên. Các lượt VM và ca âm tính đạt điều kiện riêng của chúng. Đây là tỷ lệ các kiểm tra đã chạy. Tỷ lệ hoàn thành chức năng được tính ở các bảng tiếp theo.

Lượt đầu ngày 01/12 dừng ở bài measurement do kịch bản gọi probe khi profile B đang hoạt động, trong khi probe yêu cầu A. Đã sửa trình tự xác minh và chạy lại. Raw của lượt lỗi được giữ nguyên. Các lượt sau lưu kết quả thành công và trạng thái cleanup. Dữ liệu A/B hai flow ở đây phục vụ hồi quy kỹ thuật. Đánh giá hiệu năng chính thức cần tải được chốt qua pilot, collector per-link, ma trận 24 lượt và review chéo.

**Tiến độ TV2 theo 12 task P0**

Tổng trọng số TV2 trong checklist là 51 điểm. Quy tắc ước lượng kỹ thuật dùng 1 cho đầu ra đã có đủ bằng chứng trong phạm vi task, 0,5 cho đầu ra đã có một phần và 0 cho đầu ra chưa hiện thực. Tỷ lệ bằng tổng điểm nhân hệ số chia 51. Các hệ số phản ánh đánh giá của lượt này. Trạng thái nghiệm thu chính thức tiếp tục theo checklist và review của nhóm.

| Task | Điểm | TV2 trước lượt sửa | Bản tích hợp sau sửa | Căn cứ và phần còn thiếu |
|---|---:|---:|---:|---|
| N18-002, đặc tả | 2 | 1 | 1 | Spec tuần 1 đã chốt |
| N18-006, client/server | 4 | 1 | 1 | Client/server tuần 1 có evidence và được khôi phục trong #14 |
| N18-010, 1/2/4/8 flow | 4 | 0,5 | 1 | Bản sửa kiểm chứng đủ hai client/hai server trên VM |
| N18-014, giao thức và payload | 5 | 0,5 | 1 | Bản sửa thống nhất framing, ID/size và open-loop |
| N18-018, workload ổn định | 5 | 0,5 | 0,5 | Có rate thực/load_sustained; còn cần pilot chọn tải và khóa điều kiện với TV3 |
| N18-022, chạy lô matrix | 5 | 0 | 0 | Còn thiếu experiments/run_matrix.py và chạy lô 24 lượt |
| N18-026, dashboard | 5 | 0,5 | 0,5 | Có HTML, còn thiếu run/metric/alert thật |
| N18-030, Verify/Compare UI | 5 | 0,5 | 0,5 | Adapter và xem tệp có; còn cần Verify thực và Compare do backend/TV3 kiểm định |
| N18-034, operator end-to-end | 5 | 0 | 0 | Chưa có đường nối trình duyệt tới worker |
| N18-038, full dataset | 4 | 0 | 0 | Chưa có A/B × 1/2/4/8 × 3 lần chính thức |
| N18-042, ổn định UI/demo | 4 | 0,5 | 0,5 | Có giao diện tham chiếu; còn cần lỗi/timeout/cancel trong ứng dụng thực |
| N18-046, đóng gói/hướng dẫn | 3 | 0 | 0,5 | Đã thêm hướng dẫn CLI; cần đóng gói toàn ứng dụng và bàn giao người nhận |
| **Tổng** | **51** | **20/51 = 39,2%** | **26/51 = 51,0%** | Ước lượng tiến độ kỹ thuật |

Theo trạng thái đã được đánh dấu trong checklist, TV2 có N18-002 hoàn thành, tương ứng 1/12 task = 8,3%, hoặc 2/51 điểm = 3,9%. Các task về sau có code và minh chứng kỹ thuật nhưng vẫn cần chốt review. Bản sửa trong lượt này bổ sung công việc của Codex vào nền do TV2 đã gửi.

**Backend web đạt 12,5% theo 8 nhóm đầu ra bằng trọng số**

| Nhóm đầu ra | Đã có | Phần cần thực hiện |
|---|---:|---|
| Adapter CSV và thống kê | 1 | Tiếp tục nối với API, metadata run và Compare của TV3 |
| REST topology và trạng thái thật | 0 | Tạo API trả hợp đồng của TV1 |
| Run/status/cancel và quản lý job | 0 | Danh mục task, trạng thái, lỗi và hủy an toàn |
| SSE sự kiện/metric | 0 | Phát dữ liệu thật tới frontend |
| SQLite danh mục run/artifact | 0 | Lưu liên kết run/config/raw/checksum |
| Worker đặc quyền có allowlist | 0 | Tách quyền khỏi HTTP, giới hạn thao tác |
| Confirm/Ignore/Apply/Verify qua API | 0 | Nối operator với kết quả thực và audit |
| Khởi chạy và kiểm thử HTTP end-to-end | 0 | Entry point, hướng dẫn và smoke API |

Adapter hiện là thư viện/chương trình Python. Các dịch vụ điều khiển networkctl đã hoạt động ở tầng hệ thống. Web backend theo kế hoạch FastAPI/REST/SSE còn cần các nhóm đầu ra phía trên. Điểm 12,5% phản ánh 1/8 nhóm đã có của web backend.

**Frontend đạt 40% theo 5 nhóm đầu ra bằng trọng số trong bản sửa**

| Nhóm đầu ra | Đã có | Bằng chứng |
|---|---:|---|
| Bố cục, topology và tương tác minh họa | 1 | HTML tham chiếu, các tab Studio/Live Map/Compare |
| Xem CSV hiện hành và JSON adapter, hiển thị nguồn/giới hạn | 1 | Bản sửa HTML, JS parser và test Node |
| Cấu hình, start/cancel run thật | 0 | Chưa có API và frontend kết nối |
| Metric/alert/recommend trực tiếp | 0 | Chưa có SSE và collector tích hợp |
| History, lỗi và vòng Verify/Compare thực | 0 | Còn cần database, backend và ca E2E |

Trước lượt sửa, nhóm xem CSV có lỗi đã tái hiện nên mức kỹ thuật theo thang này là 20%. React/TypeScript/Vite theo kế hoạch R2-03/04 còn cần dựng. Kết nối trực tuyến frontend–backend đạt 0% trong luồng operator yêu cầu, do chưa có tuyến HTTP/SSE và chưa có lần chạy từ browser tới Mininet được chứng minh.

**Chuỗi đo và phân tích đạt 45% theo 10 nhóm đầu ra bằng trọng số**

| Nhóm đầu ra | Hệ số | Bằng chứng hoặc việc còn thiếu |
|---|---:|---|
| Spec metric, đơn vị, cửa sổ | 1 | docs/metrics-spec.md |
| Ping baseline và raw | 1 | week1_probe.py, ping raw/CSV đã chạy lại |
| iperf3 diagnostic và converter | 1 | to_csv.py, raw JSON và summary đã chạy lại |
| Thống kê workload, P95, warmup, goodput hai chiều | 1 | CSV adapter và raw request thực |
| Collector từng link/namespace theo cửa sổ monotonic | 0 | Cần measurement/collect_ports.py hoặc tương đương |
| Utilization từ delta counter và capacity tc, xử lý reset | 0 | Cần sampler chạy liên tục, đối chiếu đúng interface |
| Detect bottleneck nhiều tín hiệu | 0 | Cần module detect và ca tải thấp/quá tải |
| Alert/recommend theo rule có bằng chứng | 0 | Cần module và dữ liệu thật tích hợp |
| So sánh A/B | 0,5 | Có validator cặp; còn thiếu analyzer, delta và tổng hợp lặp |
| Dataset 24 lượt và thống kê biến động/RQ1–RQ3 | 0 | Cần matrix chính thức, biểu đồ và kết luận truy nguồn |
| **Tổng** | **4,5/10** | **45%** |

Counter chụp trước/sau từng spine trong evidence và PCAP hạ tầng cũ xác minh được một phần đường đi. Collector TV3 cần lấy mẫu định kỳ từng interface, đúng network namespace, Δt monotonic, capacity từ tc, status counter reset và gắn run_id/config_id/profile. Bảng Live Map hiện dùng mô hình JavaScript. Các phép đo RTT ứng dụng, residual, ICMP và throughput interface cần giữ đúng tên khi đưa vào báo cáo.

**Việc cần làm tiếp để hoàn thành ứng dụng**

1. TV3 review schema và metric của bản sửa, TV4 chạy lại ca âm tính và cancellation, TV1 duyệt PR sau review.
2. TV2 và TV3 tự tái lập trên VM riêng, gửi environment, SHA, raw và kết quả. TV1 hoàn tất interface contract và bộ verify bàn giao ở issue #5/#6.
3. TV2 bổ sung runner chạy lô. TV3 cung cấp collector per-link. Cùng chọn offered load và khóa tham số qua pilot trước dataset chính thức.
4. TV2 dựng FastAPI không đặc quyền, worker allowlist, REST/SSE, SQLite và frontend theo kế hoạch R2-03/04. Nối từng thao tác với kết quả thật của TV1/TV3.
5. TV3 hoàn thiện Detect/Alert/Recommend/Compare. TV4 kiểm thử đủ Confirm/Ignore/Apply/Verify/Compare, gồm busy/timeout/cancel/lỗi áp dụng.
6. Chạy 24 lượt chính thức, thống kê qua ba lần lặp, chuẩn bị demo và báo cáo có nguồn. Các task và gate được cập nhật sau review tương ứng.

Tình trạng re-review của toàn ứng dụng là **REQUEST CHANGES** cho các phần tích hợp còn thiếu. Bộ lỗi runner/parser đã nêu có bản sửa và minh chứng hồi quy. Nhánh sửa này tiếp tục cần review độc lập của người khác trước khi nhóm chốt nghiệm thu.
