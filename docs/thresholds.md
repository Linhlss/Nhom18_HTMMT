# Luật phát hiện và khuyến nghị

Phiên bản `nhom18-link-monitor-v1`, công bố trước khi đo chính thức. Mã nguồn: [tv3_provider.py](../measurement/tv3_provider.py).

## Phát hiện

| Thành phần | Giá trị |
|---|---|
| Tín hiệu bắt buộc | Mức sử dụng **một chiều** của liên kết ≥ **80%** |
| Độ dài | **3** cửa sổ liên tiếp, mỗi cửa sổ khoảng 1 giây |
| Dung lượng | Giới hạn HTB đọc từ hệ thống, không dùng tốc độ 10 Gbit/s mà OVS báo |
| Cửa sổ lỗi | Thiếu số đo, bộ đếm bị đặt lại hoặc đọc chậm thì ngắt chuỗi, không coi là 0 |

Mỗi cảnh báo kèm **tín hiệu hỗ trợ**: số gói rơi trong hàng đợi, goodput so với tải đưa vào, thời gian phản hồi trung bình và P95, số yêu cầu lỗi. Các tín hiệu này giúp giải thích hậu quả, không tự tạo ra cảnh báo và chưa có ngưỡng riêng.

Cảnh báo có nghĩa là *nghi ngờ* nghẽn. Một liên kết có thể tạo nhiều cảnh báo trong một lượt khi tải dao động quanh ngưỡng.

## Khuyến nghị thử B

Chỉ khi đủ cả năm điều kiện: đang ở A; có cảnh báo tại `leaf1-spine1` hoặc `spine1-leaf2`; cả c1 và c2 đều phát tải; nhánh Spine 2 dùng dưới 50%; liên kết của mỗi client dùng dưới 20%. Hệ thống không tự đổi cấu hình.

Lượt quá tải hoặc không duy trì được tải vẫn có khuyến nghị, kèm `load_sustained=false`. Dùng để chẩn đoán, không dùng làm cặp so sánh A/B.

## Vì sao 80% trong 3 cửa sổ

Trên VM ngày 10/12, ở 5 yêu cầu/s mỗi luồng, mức sử dụng cao nhất của A là 11%, 21%, 43% và 91–98% ứng với 1, 2, 4 và 8 luồng. Ngưỡng 80% nằm giữa 43% và 91% nên tách được mức tải gần bão hòa khỏi các mức thấp. Ba cửa sổ giúp bỏ qua một đợt tăng ngắn.
