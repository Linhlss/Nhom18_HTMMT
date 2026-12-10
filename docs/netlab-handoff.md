# NetLab — giao diện chính của Nhóm 18

NetLab dùng trang `he_thong/index.html` cùng các mô-đun trong `ui/`. Bản này kết hợp giao diện NetLab của TV2 và baseline chẩn đoán của TV3 với backend và runner hiện có.

## Mở giao diện

Với cách bố trí đã kiểm tra trên máy TV1, frontend dùng localhost:8080 và backend Ubuntu được chuyển tiếp bằng SSH tới localhost:18080. Nếu cổng frontend 8080 đang rảnh, phục vụ các file cần dùng từ một thư mục riêng trong Git Bash, macOS hoặc Ubuntu:

```bash
preview=$(mktemp -d)
git archive HEAD he_thong ui workload/configs | tar -xf - -C "$preview"
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$preview"
```

Mở `http://127.0.0.1:8080/he_thong/index.html`, chọn **Kết nối**, nhập API base URL `http://127.0.0.1:18080/api/v1` và token cục bộ. Origin frontend phải có trong cấu hình backend. Xem [cách mở tunnel và kiểm tra API](web-backend-guide.md#3-truy-cập-từ-windows-hoặc-mac) nếu dùng cổng hoặc VM khác.

- **Tổng quan** ghi profile hiện tại và ghi riêng lượt đã lưu. Màu và xếp hạng liên kết cần số đo phù hợp session, profile và cấu hình. Khi thiếu hoặc lệch phiên, NetLab hiển thị trạng thái thay cho số đo.
- **Khám phá tuyến A/B** mô phỏng đường đi ngoại tuyến. Chọn c2 để thấy Spine 1 ở A và Spine 2 ở B. Hộp mô phỏng không phát tải hoặc đổi profile VM.
- **Thực nghiệm, Giám sát, So sánh, Lịch sử** dùng backend của VM. Chạy bằng Terminal tạo log riêng trên VM. Dùng chức năng xem CSV ngoại tuyến để đọc hai lượt CLI; so sánh tự động qua API cần job của dashboard và TV3 provider.

## TV3 và TV4 kiểm chứng

[Baseline N18-007](metrics-spec.md#81-kịch-bản-baseline-tuần-2--measurementbaselinepy-n18-007) đo ping lúc rảnh và iperf3 theo từng cặp. Collector xuất số đo sau warm-up cho mười liên kết. Mở [hướng dẫn pilot TV3](tv3-pilot.md) để chạy và đối chiếu cảnh báo, khuyến nghị và Compare. TV4 dùng rubric và log VM để chốt nghiệm thu chéo.

Ngày 09/12/2026, NetLab đã mở đủ năm trang với API trên Ubuntu VM. Baseline B `20261209T132920262252Z-tv3-netlab-v2` đạt bốn cặp ping 20/20, bốn lượt iperf3 và xác minh dọn cổng, mã thoát 0. Xem [nhật ký kiểm chứng](ai-prompts-verification-log.md#09122026--netlab-tv2-và-baseline-n18-007-tv3) để biết phiên bản và phạm vi kiểm thử.
