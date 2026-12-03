# UI-HOVER-20261203 — làm rõ highlight

Theo yêu cầu TV1: “hiệu ứng highlight khi mà tôi di chuyển vào vẫn chưa được làm rõ lắm”.
Nhánh `codex/tv2-enterprise-ui`, phát triển tiếp từ `e924d42`.

- Viền trắng 23 đơn vị SVG và đường xanh steel 11.5 làm rõ nhánh được chọn.
  Overlay nằm dưới artwork, không che chi tiết 10 icon.
- Hai thiết bị đầu cuối có viền tên và vùng sáng rõ hơn; phần không liên quan
  dịu xuống. Rê vào một thiết bị nhấn các liên kết trực tiếp và các láng giềng.
- Vùng bắt chuột rộng 26; chuyển mục vẫn cập nhật khi hộp chi tiết đang được giữ mở.
  Rời mục không ghim đóng sau 140 ms, có khoảng đệm để chuyển vào tooltip.
  Escape hoặc bấm vùng trống trả lại toàn bộ màu ban đầu.
- Hiệu ứng chỉ là lựa chọn UI, không khẳng định đường có lưu lượng; không đổi
  profile, metrics, hoạt họa traffic, API client hoặc action controller.

## Kiểm tra thực hiện

- macOS: `node --test tests/test_ui_presentation.js tests/test_ui_csv_preview.js`:
  16 ca presentation và regression CSV đạt, exit 0. Hai ca mới kiểm tra focus
  đúng liên kết/hai đầu, láng giềng của node, alias và lựa chọn không hợp lệ.
- `node --check ui/screens.js`, `node --check ui/presentation.js`,
  `git diff --check`: từng lệnh exit 0.
- So source với HEAD: artwork, `ui/dashboard.js`, HTTP/SSE client và CSV nguyên vẹn.
- Browser trên frontend thật: click hai nhánh spine lần lượt chọn đúng liên kết
  và hai đầu; bàn phím chọn node leaf1 nhấn đúng ba liên kết; Escape xóa hết
  trạng thái focus và tooltip. Không thấy lỗi JavaScript trong console.
- Dashboard nối lại được backend VM, hiện Đã kết nối. Chỉ kiểm tra giao diện và
  đọc dữ liệu; không chạy hoặc dừng workload/testbed, không Apply.
- `after-link.png`, `after-node.png`: ảnh thật của trình duyệt.
  `browser-check.json`: trạng thái DOM cuối. Ảnh trước giữ cục bộ ở
  `output/ui-highlight/before.png`; không sửa evidence cũ.

Người nhận: TV2 tích hợp; TV4 kiểm tra chéo. Chưa nghiệm thu độc lập hoặc thử
trình duyệt Windows; không chạy lại integration Mininet vì không đổi network/backend.
