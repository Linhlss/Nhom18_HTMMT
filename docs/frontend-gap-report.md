# Frontend sau khi có backend web TV2

> **Cập nhật 02/12/2026 (nhánh `claude/tv2-dashboard-integration`).** Trang Studio minh họa đã bị xoá; dashboard `he_thong/index.html` (từ PR #17) được nối với API qua `ui/api-client.js`. Bảng dưới đây giữ nguyên bản rà soát ngày 01/12 để truy vết; số dòng HTML trong đó trỏ tới file Studio cũ. Trạng thái từng mục sau khi nối:
>
> | Mục | Trạng thái |
> |---|---|
> | FE-01, 02, 03, 07, 08, 09, 13, 15 | Đã nối; đạt kiểm thử trình duyệt với harness local (worker giả lập). **Chưa chạy trên VM thật.** |
> | FE-04 | Apply/Ignore/Verify đã nối và đạt với harness. Ca 409 khi đang có workload phụ thuộc worker thật, chờ thử trên VM. |
> | FE-05, 11, 12 | Phần workload metric đã nối. Telemetry/alerts/recommendations hiện `data_status` của provider; chờ TV3 bàn giao nguồn. |
> | FE-06 | POST /compare đã nối, hiện 503/invalid_pair đúng lý do; kết luận chờ TV3. Bảng số đo hai run ghi rõ không phải kết luận. |
> | FE-10 | Dashboard không còn điều khiển mô hình (thêm node/đổi capacity); chỉ có profile A/B và cấu hình 1/2/4/8 luồng. |
> | FE-14 | Checkbox xác nhận có nhãn truy cập; chưa audit bàn phím/Windows, chờ TV4. |
>
> Chi tiết và giới hạn: `docs/frontend-integration-report.md`.

Task TV2-WEB-07, rà soát source ngày 01/12/2026. Phạm vi kiểm tra là HTML/JavaScript trong repo và đối chiếu OpenAPI/backend. Chưa có browser E2E hoặc kiểm chứng giao diện trên Windows trong môi trường này. Không coi kiểm thử HTTP/Node là bằng chứng thao tác trình duyệt đã đạt.

## Kết luận và phần đã dùng được

Frontend hiện có là trang Studio/Live Map/Compare minh họa và công cụ nhập CSV/JSON offline. Banner tại HTML dòng 83 ghi đúng phạm vi. Bộ đọc `ui/csv-preview.js` đã xử lý CSV chuẩn, warmup, nearest-rank P95, thiếu dữ liệu và goodput hai chiều; giữ được để xem nhanh file xuất. Backend đã cung cấp đường vận hành thật, nhưng HTML chưa có HTTP client, Bearer token, Start/Cancel workload, SSE hay lịch sử từ server. Vì vậy chưa nghiệm thu được một lượt browser → Mininet → kết quả.

**Backend sẵn sàng để TV2 nối frontend theo hợp đồng**, còn collector/Detect/Recommend/Compare thực của TV3 là phụ thuộc riêng. Không đánh dấu hệ thống end-to-end hoặc các task UI đã hoàn thành.

Nguồn chính: `nh_m_18_spine_leaf_interactive_network_studio_mi4060.html` (ký hiệu HTML dưới đây), `ui/csv-preview.js`, `backend/openapi.json`, `docs/web-backend-guide.md`. Line tham chiếu dựa trên HTML không thay đổi trong đợt này.

## BLOCKER — cần làm trước demo điều khiển thật

| ID / màn hình | Bằng chứng hiện tại | Công việc cụ thể | API và điều kiện đạt |
|---|---|---|---|
| FE-01 Kết nối dịch vụ | Không có `fetch`, WebSocket hay EventSource trong HTML. Các nút chạy local JS | Thêm API client dùng base URL localhost/tunnel, nhập token vào bộ nhớ, lỗi auth/worker/storage rõ; cấu hình CORS Origin cho nơi serve UI | health/ready, network/status, OpenAPI. Token sai hiện 401, VM/worker mất kết nối hiện unavailable, không giữ đèn xanh giả; không đặt token trong URL/HTML/log |
| FE-02 Studio cấu hình | `evaluateNetwork()` dòng 590–705 tính mô hình từ `state.*`; không lưu config chuẩn | Form tạo JSON đúng schema; validate phía server rồi lưu record bất biến. Hiện config_id/version/hash cùng record được chọn | POST configs/validate, POST/GET configs. Số flow smoke 1…8, benchmark 1/2/4/8; giữ cap + duration + warmup và endpoint order. Test cấu hình sai không Start được |
| FE-03 Start/Cancel | Play/Pause/Replay dòng 1548–1561 điều khiển animation | Tách điều khiển animation và workload. Start với record/profile/session/hash, giữ một Idempotency-Key cho một ý định; Cancel dùng run ID | POST runs, GET runs/{id}, POST cancel. Hiện queued/preparing/running/cancelling/finalizing/succeeded/failed/cancelled/recovery_required. Nhận 202 chỉ là đã ghi nhận; Cancel chỉ báo xong sau cleanup verified |
| FE-04 Operator | Apply dòng 1563–1577 gán `state.profile = nextP`; Ignore dòng 1579–1584 thêm audit trong RAM | Gửi decision với confirmed/actor/expected session/hash. Đợi operation và status thật mới cập nhật profile; hiển thị before/after, verify/rollback/unknown và lý do lỗi | network/decisions, network/verify, operations/{id}. Bỏ Confirm không gọi Apply; active workload bị 409; Ignore giữ forwarding; mất response dùng lại key đối soát, không tự Apply lại |
| FE-05 Live Map dữ liệu thật | Dòng 613–639 ước lượng utilization/goodput/RTT bằng công thức; dòng 647–686 tự tạo cảnh báo/khuyến nghị | Chế độ live lấy inventory/profile/session/hash thật và workload metrics; TV3 telemetry/alerts/recommendations đi qua provider. Giữ chế độ minh họa có nhãn riêng | topology, network/status, runs/{id}/metrics, /telemetry, /alerts, /recommendations. Thiếu TV3 hiện pending/dependency_unavailable, không hiện “không nghẽn” hoặc 0% thay null. Capacity configured khác tc verified |
| FE-06 Compare nghiệm thu | Snapshot dòng 1586–1602 lấy mô hình; mẫu dòng 1617–1626 là simulated; nhập file dòng 1629–1640 là offline preview | Chọn hai run thật từ server, gửi Compare, hiện tiêu chí hợp lệ/không hợp lệ và provenance; không tự tính cải thiện từ snapshot minh họa để nghiệm thu | POST compare và history/artifacts. Thiếu TV3 trả 503 dependency_unavailable. Chặn/lý giải sai A/B/hash/window/load; chỉ hiển thị kết luận có nguồn TV3. Bộ đọc CSV offline vẫn giữ nhãn preview |

## MAJOR — cần cho vận hành và kiểm thử lặp lại

| ID | Việc còn thiếu | Cách triển khai và test |
|---|---|---|
| FE-07 History/artifact | Không có danh sách run/operation bền vững, raw/SHA hoặc liên kết từ số đo về nguồn | Dùng GET runs, run detail, artifacts và download theo artifact ID. Refresh trang vẫn tìm được run cũ; file lỗi/mất/hash khác hiện lỗi, không dùng lại kết quả cache thành công |
| FE-08 SSE/reconnect | `requestAnimationFrame` dòng 954 vẽ animation; không phải event thực thi | Dùng `fetch` stream có Authorization, parse SSE frame/id, nhớ cursor. Lấy snapshot + event_cursor trước, replay sau cursor; reconnect không tự tạo run. Không dùng native EventSource khi cần Bearer header. Ngắt tab/refresh không hủy job |
| FE-09 Trạng thái và lỗi | UI chưa xử lý API down, worker down, DB locked, recovery_required, profile null hay stale session | Ma trận trạng thái loading/empty/pending/ready/invalid/unavailable, mã 401/403/404/409/422/503 và request_id. Giữ thông báo cũ chỉ như lịch sử; không giữ dữ liệu stale thành current |
| FE-10 Giới hạn cấu hình thật | UI cho thêm client/spine, đổi port/capacity trong mô hình; backend hiện cố định 10 node, TCP/8000, A/B | Trong mode live, khóa các điều khiển chưa có API. Gắn nhãn “cấu hình mô hình” ở mode demo. Không suy ra Mininet đã thêm node chỉ vì SVG thay đổi |
| FE-11 Phân biệt metric | Mô hình có nhãn Net RTT và thông lượng tổng. Backend CSV có app response, server processing, residual ước lượng, goodput hai chiều | Hiển thị đúng tên/đơn vị, warmup/window/sample count/source/hash và trạng thái validity. Residual không được gọi RTT mạng thuần; goodput hai chiều không cộng thành capacity của link full duplex |
| FE-12 Quy trình nhận nguồn TV3 | UI đang tính “khuyến nghị” cục bộ | Khi live, Consume provider theo schema_version/raw_source/validity. Cảnh báo rỗng chỉ khi provider đã đo và xác nhận []; dependency_unavailable phải có data=null. TV3 cung cấp algorithm; TV2 không chép công thức mô hình thành detector thật |

## MINOR — hoàn thiện sau khi luồng thật chạy ổn

- FE-13 Hiển thị run ID/config version/hash rút gọn có sao chép và timestamp UTC/local rõ; metric thiếu hiện “chưa có dữ liệu”.
- FE-14 Có trạng thái focus/bàn phím cho nút Confirm/Cancel và thông báo lỗi đọc được; cần kiểm tra bằng browser thực trước khi kết luận accessibility đạt.
- FE-15 Tách module API/state/SSE khỏi phần animation để tránh cập nhật mô hình ghi đè trạng thái server; giữ các hàm preview đã có test.

## Trình tự giao TV2 và test chấp nhận

1. FE-01/02/03: dựng API client và một lượt smoke từ form. Tạo config, Start, poll/SSE, xem kết quả và tải CSV đúng SHA. Ghi video/screenshot, run ID, commit, log thật.
2. FE-07/08/09: thêm lịch sử và reconnect. Thử refresh, ngắt mạng, API restart, Cancel ở preparing/running, gửi trùng Start và conflict. Mỗi ý định chỉ có một run; chỉ nhận trạng thái server làm kết quả.
3. FE-04/10: nối operator và giới hạn live. Test Confirm/Ignore, busy, stale session, rollback/unknown; không đổi profile UI trước khi backend xác minh.
4. FE-05/11/12: nối workload metric có sẵn; tiếp nhận nguồn TV3 khi họ bàn giao. Không đợi TV3 mới làm Start/Cancel/history, nhưng không giả nguồn TV3.
5. FE-06: nối Compare đã kiểm tra provenance của TV3. Giữ offline import như chức năng preview riêng. Chạy pilot A/B cùng load, sau đó ma trận 3 repeats khi TV3/TV4 sẵn sàng.
6. TV4 kiểm chứng trên Windows qua SSH tunnel và browser thật. Kịch bản phải có run/event/operation ID, error states và đường từ biểu đồ về raw. TV1 mới duyệt nghiệm thu/merge.

Tiêu chí kết thúc phần frontend là thao tác browser điều khiển VM thật và tìm lại kết quả sau refresh. Số màn hình hoặc animation đẹp không thay các điều kiện trên. Bản báo cáo này là danh sách triển khai UI, chưa phải chứng nhận UI đã hoàn thành.
