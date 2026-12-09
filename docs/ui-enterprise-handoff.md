# UI-20261203 — giao diện mới trên frontend tích hợp

> Giao diện chính hiện tại là [NetLab trên main](netlab-handoff.md). Nội dung dưới đây lưu kiểm thử của giao diện ngày 03/12.

> Cập nhật tích hợp 03/12/2026: source chuẩn dùng tiếp là `main`; các tên nhánh/trạng thái dưới đây ghi lại đợt làm trước. Xem [review hợp nhất](review-main-integration-2026-12-03.md) để biết kiểm thử hiện tại và giới hạn VM/TV3.

Ngày 03/12/2026. Nhánh `codex/tv2-enterprise-ui`, dựa trên HEAD PR #18
`e8d264774db8ee54a30f4ee9ed2e6f444f596ed0`. Triển khai theo yêu cầu trực tiếp của TV1
áp dụng bản giao diện đã duyệt; chưa thay thế review độc lập/TV4 và chưa merge.

## Kết quả

- Cả năm trang dùng header trắng ngà, chữ graphite, điểm nhấn steel blue,
  panel trắng trên nền xám. Tổng quan giữ canvas và đủ 10 icon SVG chi tiết gốc.
- Đường thường 6.8, đường spine được cấu hình 9, spine dự phòng 5.6 nét đứt,
  đường đang chọn 10.5 đơn vị SVG. Chấm request/response có bán kính 5.4/4.5.
- Không chép fixture/timer sinh số liệu của prototype vào frontend. Hoạt họa
  LIVE chỉ khi run đang chạy, session/hash/profile khớp, dữ liệu chưa quá 30 giây,
  không yêu cầu hủy và không tạm dừng. Phát lại ghi nhãn riêng.
- Giữ nguyên module HTTP/SSE `ui/api-client.js`, CSV, và khối action handler
  Start/Cancel/Apply/Ignore/Verify/acknowledgement. Backend, topology, runner không đổi.
- Cấu hình server bất biến: chọn bản đã lưu; đổi số luồng trong hộp Tạo cấu hình,
  validate rồi lưu phiên bản mới. Không sửa ngầm cấu hình của lượt đang chạy.
- Giữ API token trong bộ nhớ, idempotency, cursor/reconnect SSE, recovery,
  JSON/provenance, tải artifact có SHA, nhật ký operator và CSV ngoại tuyến.
- Biểu đồ ứng dụng dùng số đo tổng hợp theo lượt chạy. Chưa có chuỗi thời gian
  collector thì không vẽ throughput giả. TX/RX/utilization chỉ lấy telemetry TV3
  hợp lệ; thiếu dữ liệu hiện `—` và lý do. Profile B là phân luồng tĩnh theo client,
  không gọi ECMP. Chênh lệch workload không thay kết luận Compare từ TV3.

## Mở trên máy hiện tại

Frontend đang được phục vụ từ worktree của nhánh này, không phải checkout `main` ở gốc:

```sh
cd /Users/thao/Documents/Nhom18_HTMMT/.local/worktrees/tv2-enterprise-ui-20261203
python3 -m http.server 8080 --bind 127.0.0.1
```

Tunnel chạy trên **macOS**, không nhập đường dẫn macOS bên trong shell Ubuntu:

```sh
ssh -F /Users/thao/Documents/Nhom18_HTMMT/.local/ssh/config \
  -N -L 18080:127.0.0.1:8080 nhom18-w1
```

Mở <http://127.0.0.1:8080/he_thong/index.html>. Trong Kết nối backend, nhập
**API base URL `http://127.0.0.1:18080/api/v1`** và token cục bộ của VM.
URL đã lưu trước đó được giữ; giá trị mặc định cũ vẫn là cổng 8080 để tương thích
cách triển khai trước. Trường hợp này cần đổi sang 18080 vì 8080 đang phục vụ HTML.
Token không được lưu trong repo/localStorage và cần nhập lại sau F5.

Hai tiến trình frontend/tunnel đã được mở trong phiên triển khai; chỉ chạy lại
khi chúng dừng. Backend VM hiện cho phép origin frontend cổng 8080, không cần
mở rộng CORS. Testbed đang tắt; mở Điều khiển testbed để chủ động khởi động.
Không tự Apply hay chạy thí nghiệm khi mở trang.

## Kiểm thử đã thực hiện

| Môi trường / lệnh hoặc thao tác | Kết quả |
|---|---|
| macOS, venv backend: `python -m unittest discover -s tests -q` | 83 tests, exit 0, 15.035 s |
| `node --test tests/test_ui_presentation.js tests/test_ui_csv_preview.js` | 14 ca presentation và regression CSV, exit 0 |
| `node tests/test_ui_api_client.js` | HTTP/SSE/401/idempotency/SHA regression, exit 0 |
| `node --check ui/dashboard.js`, `ui/screens.js`, `ui/presentation.js`; `python3 -m py_compile tests/ui_contract_server.py`; `git diff --check` | Mỗi lệnh exit 0 |
| Kiểm tra nội dung so với PR #18 và SVG gốc | API/CSV/action block nguyên vẹn; 10 SVG giữ hình học/chi tiết; 156 ID duy nhất, 124 binding literal có đích |
| Browser → API Ubuntu ARM64 qua SSH | Ready; 28 run cũ; lọc lịch sử, chi tiết/provenance, validate cấu hình, SHA khớp, replay B và pause đạt |
| Browser → VM Compare A/B cùng tải | Đọc được metrics thật; báo thiếu Compare provider, không kết luận nghiệm thu |
| Browser với API/catalog/SSE thật và worker fixture riêng | 401; lưu cấu hình; Start → running → Cancel; khóa Apply trong run; buộc Confirm; Apply A→B; audit; Verify; Ignore; reload nối đúng run; recovery checkbox/ack đạt |
| Responsive 390×844 CSS và desktop | Năm trang không tràn ngang toàn tài liệu; bảng và canvas cuộn trong vùng riêng; xem `design-qa.md` |
| Console các trang và fixture | Không thấy lỗi JavaScript |

Harness tái chạy bằng venv web backend: `python tests/ui_contract_server.py`,
phục vụ repo ở 8081, API 18082. Token trong script **chỉ là chuỗi fixture**.
SQLite tạm và worker trong bộ nhớ; không mở socket networkctl, không chạy Mininet,
không tạo measurement. Không dùng kết quả fixture làm bằng chứng mạng thật.

## Giới hạn và bàn giao

[Minh chứng](../evidence/ui/2026-12-03-enterprise/README.md),
[đối chiếu giao diện](../evidence/ui/2026-12-03-enterprise/design-qa.md).
Các báo cáo backend/UI cũ là lịch sử; kết quả VM đọc dữ liệu ở trên bổ sung cho
chúng, không xác nhận lại toàn bộ control plane bằng thí nghiệm VM mới.

TV2 nhận frontend và kiểm tra nhánh; TV3 cung cấp collector/alerts/recommendations/
Compare thật; TV4 chạy nghiệm thu độc lập, bao gồm Windows và các thao tác mạng
trong VM khi được nhóm bố trí testbed trống. Chưa thử trình duyệt Windows,
chưa audit accessibility đầy đủ. Chart.js và font vẫn dùng CDN như bản thiết kế.
Chưa đổi trạng thái task/gate hoặc tự xác nhận TV4 đã đạt.
