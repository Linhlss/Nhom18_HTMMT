# Đối chiếu thiết kế — UI-20261203

Reference: bản đã duyệt trong `output/design/2026-12-03-flow-preview` và
`code.html` gốc, sau yêu cầu làm đường nối dày thêm. Đã xem ảnh reference và
frontend tích hợp, kiểm tra năm trang desktop/mobile và trạng thái dữ liệu thật.

| Hạng mục | Kết quả / khác biệt có chủ đích |
|---|---|
| Header / nền / chữ | Giữ trắng ngà #f8fafc, graphite #202d3a, steel blue #376581; nav năm trang. Thay avatar/minh họa bằng trạng thái kết nối và nút API/testbed thật |
| Bố cục | Cùng container và tỷ lệ cột, border/radius/spacing của bản duyệt. Đã đối chiếu vùng nội dung rộng 1200 px; không so pixel toàn ảnh khác viewport/dữ liệu |
| Topology | 10 g SVG chi tiết giữ nguyên phần tử/thuộc tính artwork, chỉ thêm data-node để bind sự kiện; giữ tọa độ, màu và canvas |
| Đường nối / tooltip | Thường 6.8, active spine 9, dự phòng 5.6, hover 10.5; dots 5.4/4.5. Tooltip giữ TX/RX chia cột, utilization và nguồn đo; thiếu số đo hiện — |
| Thực nghiệm | Bố cục đã duyệt; 5 pha theo backend thay 4 pha minh họa. Thay nút chỉnh trực tiếp preset bằng hộp validate/save để giữ phiên bản bất biến |
| Monitor | Giữ grid/chart/card. Vẽ bar theo số đo từng run hiện có, không dùng timeline throughput fixture. TV3 chưa có thì hiện trạng thái thiếu |
| Compare / History | Giữ hai profile, hai chart, bảng và drawer. Hiển thị điều kiện cặp, kết luận provider riêng, artifact/provenance và audit thật |
| Responsive | Đã kiểm tra năm trang ở 390×844 CSS; scrollWidth toàn tài liệu ≤ viewport. Canvas/bảng giữ cuộn nội bộ để không co nhỏ icon/cột |
| Tương tác | Tab, modal đóng/mở, focus bàn phím liên kết, Escape tooltip, pause/replay và các control workflow đã thử. Chưa audit accessibility đầy đủ |

Đã sửa khi QA: trạng thái kết nối bị ẩn ở tablet; config rỗng bị chia cột;
chọn run đang hoạt động sau tải lại; dừng animation khi SSE cũ/mất kết nối;
không đưa run không có mẫu vào biểu đồ; hướng dẫn khi Start bị khóa do testbed tắt.

Không còn vấn đề P0/P1/P2 về độ khớp thiết kế đã quan sát trong phạm vi này.
Kết quả này không thay review độc lập, kiểm thử Windows hoặc nghiệm thu collector TV3.
