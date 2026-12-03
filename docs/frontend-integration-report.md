# Báo cáo nối dashboard TV2 với backend web TV2

> Cập nhật tích hợp 03/12/2026: source chuẩn dùng tiếp là `main`; các tên nhánh/trạng thái dưới đây ghi lại đợt làm trước. Xem [review hợp nhất](review-main-integration-2026-12-03.md) để biết kiểm thử hiện tại và giới hạn VM/TV3.

Ngày 02/12/2026, nhánh `claude/tv2-dashboard-integration`, dựa trên `codex/tv2-web-backend` (PR #16) và lấy `he_thong/index.html` từ `tv2-ui` (PR #17). Người triển khai: Claude Code (implementer). Báo cáo này chưa có review của Codex/TV4 và chưa có kết quả chạy trên VM thật.

## 1. Kết quả chính

- Dashboard `he_thong/index.html` không còn dữ liệu fixture, `setInterval` giả hay đường dẫn API sai. Mọi số liệu và trạng thái hiển thị đều lấy từ API `/api/v1`. Khi chưa có dữ liệu, dashboard hiện lý do (`dependency_unavailable`, `pending`, `testbed chưa chạy`…) thay vì hiện 0.
- Thêm `ui/api-client.js`, một module chung cho trình duyệt và Node. Module gồm:
  - Bearer token giữ trong bộ nhớ.
  - Lỗi được phân loại thành `ApiError` theo status/code/request_id.
  - Idempotency-Key gắn theo ý định để retry không tạo hai job.
  - SSE dùng `fetch` stream có header Authorization, nhớ cursor và tự nối lại với backoff.
  - Tải artifact rồi kiểm SHA-256 bằng WebCrypto trước khi lưu.
- Xoá trang Studio minh họa cũ `nh_m_18_spine_leaf_interactive_network_studio_mi4060.html` theo quyết định của người dùng.
- Sửa một lỗi tích hợp ở backend (`backend/web/api.py`). Trước đây các phản hồi bị chặn sớm (401, 403 host, 411, 413, OPTIONS) không có header CORS, nên trình duyệt chỉ báo "không tới được API" thay vì 401. Middleware nay gắn `X-Request-ID`, Cache-Control, nosniff cho mọi phản hồi, và chỉ gắn CORS khi Origin nằm trong `NHOM18_ORIGINS`. Có thêm test `test_browser_can_read_rejections_from_allowed_origin`. `backend/openapi.json` không đổi.

## 2. Ma trận chức năng

| Màn hình | Giữ / nối lại | Bỏ (thừa) | Thêm (thiếu) |
|---|---|---|---|
| Header | Huy hiệu kết nối theo `/health/ready`: sẵn sàng / 401 / 403 / 503 / mất kết nối | Chọn Fixture/Live, nhãn "Backend TV1" | Modal base URL + token (ô mật khẩu) + actor; tự kiểm tra lại mỗi 15 s khi 503 hoặc mất kết nối |
| 1. Tổng quan | Phiên testbed từ `/network/status`; topology tô theo profile thật; inspector theo `topology/model.py`; KPI từ `/runs/{id}/metrics` | 5 nút giả lập trạng thái UI, session cứng `sess-tv1-01`, màu nghẽn tính từ fixture, "OVS 3.3.9" | Khởi động testbed A/B, Dừng testbed (bấm 2 lần trong 5 s); KPI utilization hiện `data_status` TV3 |
| 2. Thực nghiệm | Danh sách cấu hình từ `GET /configs`; Start (`POST /runs`, guard session/hash, Idempotency-Key); Cancel | Danh sách cấu hình cứng, hash giả, 4 pha và thanh % giả | Tạo cấu hình: mẫu + 1/2/4/8 luồng → validate → lưu; stepper theo trạng thái thật; thẻ kết quả; nối lại sau F5; xác nhận `recovery_required` có checkbox |
| 3. Giám sát | Ribbon map theo flow plan của run | Chuỗi thời gian nhân hằng số | Biểu đồ P95 và phần dư trung bình của tối đa 10 run thành công gần nhất; panel telemetry/alerts/recommendations TV3 theo `data_status` |
| 4. Điều chỉnh & So sánh | Apply/Ignore qua `POST /network/decisions` (bắt buộc tick xác nhận); nhật ký từ `GET /operations` | Gọi `/operator/decision` (sai đường dẫn), audit lưu trong localStorage, "Nạp cặp minh hoạ" | "Verify mạng" (`POST /network/verify`); So sánh A/B gọi `POST /compare` (hiện 503/invalid_pair kèm lý do); bảng số đo hai run kèm kiểm tra điều kiện ghép cặp. Xem trước CSV offline thu vào mục riêng có nhãn "không dùng nghiệm thu" |
| 5. Lịch sử | Tìm kiếm/lọc | Bảng `FIXTURE_HISTORY` | Bảng `GET /runs`; chi tiết run; danh sách artifact tải về có kiểm SHA; JSON run/metrics; Phát lại số đo lên Tổng quan |

## 3. Lệnh đã chạy (macOS, venv Python của harness)

| Lệnh | Kết quả |
|---|---|
| `python -m unittest discover -s tests` | Ran 83 tests, OK, exit 0 (82 test cũ + 1 test CORS mới) |
| `node tests/test_ui_csv_preview.js` | exit 0 |
| `node tests/test_ui_api_client.js` | exit 0 (stub HTTP Node: parse SSE, 401, Idempotency-Key, 409, status 0, SHA, SSE nối lại từ id cuối, token không vào URL) |
| Kiểm tra cú pháp script nội tuyến của `he_thong/index.html` bằng Node | parse OK |

## 4. Kiểm thử trình duyệt với harness local (không phải số đo)

Harness chạy `create_app` thật cùng một worker giả lập trong scratchpad. Harness không được commit. Artifact dùng lại CSV smoke tuần 1, `data_source="simulated"`. Dashboard được phục vụ ở `127.0.0.1:8081` và chạy trong trình duyệt tích hợp của Claude desktop.

| Ca | Kết quả |
|---|---|
| Token sai | Huy hiệu "TOKEN SAI (401)" (đạt sau khi sửa CORS) |
| Kết nối, khởi động testbed A qua SSE | Đạt |
| Validate cấu hình smoke 1 luồng | Hiện hash server và tải c2s 0,041 / s2c 0,164 Mbit/s; lưu được |
| Bấm Start hai lần liên tiếp | Chỉ tạo 1 run (kiểm bằng `GET /runs`) |
| F5 khi đang chạy, nhập lại token | Nối lại đúng run, hiện succeeded và KPI |
| Apply khi chưa tick | Bị chặn ở UI. Khi tick: Apply B thành công, nhật ký ghi "trước A → sau B" |
| Start profile B, So sánh A/B | Hiện 503 `dependency_unavailable` và bảng số đo hai run |
| Lịch sử → chi tiết → tải `requests.csv` | "SHA-256 khớp" (lệnh lưu file bị chặn trong lúc test, không ghi ra đĩa) |
| Cancel khi đang running | Run kết thúc `cancelled` |
| Cờ `recovery` | Run dừng ở `recovery_required`, Start bị khoá. Chưa tick thì bị chặn; tick rồi xác nhận thì run chuyển `failed/recovery_acknowledged` |
| Cờ `worker_down` | Huy hiệu "BACKEND: 503", nút ghi bị khoá, lịch sử vẫn đọc được; gỡ cờ thì tự về "SẴN SÀNG" trong ≤ 15 s |
| Verify mạng, Ignore, Dừng testbed | Đạt; nhật ký operator đủ 4 thao tác |
| Màn Giám sát | Biểu đồ 2 run; telemetry TV3 `dependency_unavailable` |
| Console | Không có lỗi JavaScript. Chỉ có log mạng 503 của ca cố ý làm worker sập |

### Lỗi phát hiện và đã sửa trong lúc thử

1. CORS thiếu trên phản hồi lỗi sớm: sửa ở backend, có test (mục 1).
2. `recovery_required` không tô ô stepper nào và thẻ kết quả vẫn ghi "Đang chờ worker". Đã sửa để hiện như trạng thái dừng kèm mã lỗi.
3. Khi backend trả 503, mỗi lần SSE mở lại thì `connect()` chạy, `connect()` lại mở stream mới, tạo vòng lặp hàng nghìn request. Đã sửa: chỉ một `connect()` chạy tại một thời điểm và cách nhau tối thiểu 15 s. Kiểm lại thì 20 s chỉ còn 2 lượt kiểm tra.
4. Checkbox có tên truy cập "on": đã thêm `aria-label`. Đơn vị goodput ở KPI ghi "Mb": đã đổi thành "Mbit/s".
5. Hộp `confirm()` khi Dừng testbed: thay bằng xác nhận bấm 2 lần ngay trên trang.

## 5. Chưa xác minh / giới hạn

- **Chưa chạy trên Ubuntu VM thật.** Harness không chặn Apply khi còn workload, nên ca 409 busy chưa được thử. Bản VM cần code của nhánh này vì có bản sửa CORS.
- Chưa có nguồn TV3 (telemetry/alerts/recommendations/compare). Dashboard chỉ hiện `data_status` và lý do.
- Chưa kiểm thử trên Windows, chưa audit bàn phím/accessibility (chờ TV4).
- Bảng Lịch sử rộng, phải cuộn ngang ở cửa sổ khoảng 800 px.

## 6. Kịch bản thử trên VM (người dùng tự nhập token)

1. Trong VM: checkout nhánh này, chạy `install-web-backend.sh`, thêm `NHOM18_ORIGINS=http://127.0.0.1:8081,http://localhost:8081` vào `/etc/nhom18/api.env`, rồi `sudo systemctl restart nhom18-api`.
2. Trên Mac: `ssh -N -L 8080:127.0.0.1:8080 …` và `python3 -m http.server 8081 --bind 127.0.0.1` tại gốc repo.
3. Lặp lại các ca ở mục 4 với Mininet thật. Thêm ca: Apply B khi run đang chạy phải trả 409. Ghi run ID, operation ID, ảnh chụp và log `journalctl` vào evidence.
