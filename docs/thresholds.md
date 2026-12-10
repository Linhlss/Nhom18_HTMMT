# Luật phát hiện và khuyến nghị

Phiên bản **`nhom18-link-monitor-v2`**, khóa trước khi đo chính thức. Mã nguồn: [detect.py](../measurement/detect.py). Test: [test_detect.py](../tests/test_detect.py).

## Khi nào một liên kết bị coi là nghi nghẽn

Cần tín hiệu bắt buộc **và** ít nhất một tín hiệu xác nhận. Cả ba xét **cùng liên kết, cùng chiều, cùng lượt và cùng khoảng thời gian**, chỉ tính yêu cầu thật sự đi qua liên kết đó.

| Tín hiệu | Điều kiện | Vai trò |
|---|---|---|
| Mức sử dụng một chiều | ≥ **80%** trong ít nhất **3** cửa sổ 1 giây liên tiếp | Bắt buộc |
| Thời gian phản hồi ứng dụng | P50 ≥ **2 lần** mức tham chiếu | Xác nhận |
| Goodput so với tải đưa vào | Thấp hơn **90%** tải đưa vào, và thiếu hơn một đợt gửi | Xác nhận |

Tín hiệu xác nhận cần ít nhất **20** yêu cầu trong khoảng đó.

| Kết luận trong cảnh báo (`assessment`) | Nghĩa |
|---|---|
| `suspected_bottleneck` | Đủ tín hiệu bắt buộc và ít nhất một tín hiệu xác nhận |
| `high_utilization_only` | Tải cao nhưng yêu cầu chưa bị ảnh hưởng |
| `insufficient_data` | Tải cao nhưng thiếu mẫu hoặc thiếu mức tham chiếu, chưa kết luận |

Cửa sổ thiếu số đo, bộ đếm bị đặt lại hoặc đọc chậm làm ngắt chuỗi, không coi là 0. Dung lượng lấy từ HTB, không lấy 10 Gbit/s do OVS báo. Chiều `rx` là máy chủ → client, `tx` là client → máy chủ.

Trong mỗi cảnh báo, `signals` và `dropped_pkts` chỉ tính trong khoảng cảnh báo. `run_totals` là số của cả lượt. `raw_reference` trỏ tới dữ liệu gốc.

## Mức tham chiếu thời gian phản hồi

P50 = **32,7 ms**, 150 mẫu, từ lượt `0765f645…` ngày 10/12/2026: profile A, 1 luồng, 5 yêu cầu/s, mạng không có tải khác. Giá trị nằm trong [response_reference.json](../measurement/response_reference.json) và chỉ dùng cho đúng cỡ gói 1024/65536 byte, xử lý 5 ms. Cỡ khác trả `insufficient_data` cho tới khi được đo.

Đây là thời gian phản hồi **ứng dụng**. RTT ICMP lúc rảnh (khoảng 4,5 ms) là đại lượng khác, không dùng trong luật.

## Khuyến nghị thử B

Cần đủ năm điều kiện:

1. Đang ở A.
2. `leaf1-spine1` hoặc `spine1-leaf2` ở mức `suspected_bottleneck`.
3. Cả c1 và c2 đều phát tải.
4. Nhánh Spine 2 dùng dưới 50%.
5. Liên kết của mỗi client dùng dưới 20%, tức tải mỗi client vừa một đường spine.

Hệ thống không tự đổi cấu hình. Lượt không duy trì được tải vẫn có khuyến nghị kèm `load_sustained=false`, chỉ để chẩn đoán.

## Vì sao chọn các ngưỡng này

Áp lại luật lên 20 lượt thử thật ngày 10/12 (5 yêu cầu/s mỗi luồng) và một lượt quá tải:

| Ca | Đỉnh mức sử dụng | P50 phản hồi | Goodput / tải | Kết luận |
|---|---:|---:|---:|---|
| A, 1 / 2 / 4 luồng | 11 / 21 / 43% | 33 / 52 / 93 ms | 1,0 | Không cảnh báo |
| B, 8 luồng | 43–48% | 95 ms | 1,0 | Không cảnh báo |
| A, 8 luồng | 88–98% | 173–180 ms | 1,0 | Nghi nghẽn Spine 1, do phản hồi gấp 5,3 lần |
| A, 8 luồng × 10 yêu cầu/s | 98% | 2879 ms | 0,38 | Nghi nghẽn Spine 1, cả hai tín hiệu xác nhận |

- **80%** nằm giữa 48% và 88%.
- **2 lần** thời gian phản hồi: riêng tín hiệu này chưa đủ, vì các luồng gửi cùng lúc nên A ở 4 luồng đã gấp 2,8 lần mà chưa nghẽn. Do đó nó chỉ dùng để xác nhận.
- **90%** goodput: trong lượt không quá tải, tỷ lệ này dao động 0,93–1,11 trên cửa sổ 3 giây.

Ngưỡng được chọn từ chính testbed này với một kiểu tải, nên không suy rộng ra mạng khác.
