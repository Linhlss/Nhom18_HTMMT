# Luật phát hiện và khuyến nghị

Phiên bản **`nhom18-link-monitor-v3`**. Mã nguồn: [detect.py](../measurement/detect.py). Test: [test_detect.py](../tests/test_detect.py).

## Khi nào một liên kết bị coi là nghi nghẽn

Cần tín hiệu bắt buộc **và** ít nhất một tín hiệu xác nhận. Cả ba xét **cùng liên kết, cùng chiều, cùng lượt và cùng khoảng thời gian**, chỉ tính yêu cầu thật sự đi qua liên kết đó.

| Tín hiệu | Điều kiện | Vai trò |
|---|---|---|
| Mức sử dụng một chiều | ≥ **80%** trong ít nhất **3** cửa sổ 1 giây liên tiếp | Bắt buộc |
| Thời gian truyền theo chiều đó | P50 ≥ **2 lần** mức tham chiếu | Xác nhận |
| Goodput so với tải đưa vào | Thấp hơn **90%** tải đưa vào, và thiếu hơn một đợt gửi | Xác nhận |

Tín hiệu xác nhận cần ít nhất **20** mẫu trong khoảng đó.

Mỗi chiều dùng mốc thời gian của chính nó:

| Chiều | Gửi đi | Đến nơi |
|---|---|---|
| `tx`, client → máy chủ | client gửi yêu cầu | máy chủ nhận đủ yêu cầu |
| `rx`, máy chủ → client | máy chủ gửi phản hồi | client nhận đủ phản hồi |

Các tiến trình chạy trên cùng một kernel nên dùng chung đồng hồ monotonic. Thời gian truyền chỉ tính bản tin **gửi đi và đến nơi đều trong khoảng cảnh báo**. Bản tin quá chậm, đến sau khoảng đó, bị bỏ ra; điều này chỉ làm P50 thấp hơn thực tế. Nếu nhật ký máy chủ không cho biết mọi yêu cầu đã đến lúc nào thì goodput chiều `tx` không được kết luận.

| Kết luận trong cảnh báo (`assessment`) | Nghĩa |
|---|---|
| `suspected_bottleneck` | Đủ tín hiệu bắt buộc và ít nhất một tín hiệu xác nhận |
| `high_utilization_only` | Tải cao nhưng yêu cầu chưa bị ảnh hưởng |
| `insufficient_data` | Tải cao nhưng thiếu mẫu cùng chiều hoặc thiếu mức tham chiếu, chưa kết luận |

Cửa sổ thiếu số đo, bộ đếm bị đặt lại hoặc đọc chậm làm ngắt chuỗi, không coi là 0. Dung lượng lấy từ HTB, không lấy 10 Gbit/s do OVS báo. Chiều `rx` là máy chủ → client, `tx` là client → máy chủ.

Gói rơi ở đầu bên kia của liên kết chỉ được cộng khi hai đầu được đọc cách nhau không quá 100 ms và giao diện không bị tạo lại. Không đủ điều kiện thì để trống.

Trong mỗi cảnh báo, `signals` và `dropped_pkts` chỉ tính trong khoảng cảnh báo. `run_totals` là số của cả lượt. `raw_reference` trỏ tới dữ liệu gốc.

## Mức tham chiếu

P50 thời gian truyền: `tx` **2,52 ms**, `rx` **23,86 ms**, 150 mẫu, từ lượt `0765f645…` ngày 10/12/2026: profile A, 1 luồng, 5 yêu cầu/s, mạng không có tải khác. Giá trị nằm trong [response_reference.json](../measurement/response_reference.json) và chỉ dùng cho đúng cỡ gói 1024/65536 byte, xử lý 5 ms. Cỡ khác trả `insufficient_data` cho tới khi được đo.

Hai số này đo ở tầng ứng dụng. RTT ICMP lúc rảnh (khoảng 4,5 ms) là đại lượng khác, không dùng trong luật.

## Khuyến nghị thử B

Cần đủ năm điều kiện:

1. Đang ở A.
2. `leaf1-spine1` hoặc `spine1-leaf2` ở mức `suspected_bottleneck`.
3. Cả c1 và c2 đều phát tải.
4. Nhánh Spine 2 dùng dưới 50%.
5. Liên kết của mỗi client dùng dưới 20%, tức tải mỗi client vừa một đường spine.

Hệ thống không tự đổi cấu hình. Lượt không duy trì được tải vẫn có khuyến nghị kèm `load_sustained=false`, chỉ để chẩn đoán.

## Vì sao chọn các ngưỡng này

Ba ngưỡng 80%, 2 lần và 90% được chọn từ các lượt thử **trước** khi đo chính thức và không đổi ở v3. Bảng dưới áp luật v3 lên các lượt đã đo ngày 10/12 (5 yêu cầu/s mỗi luồng) và một lượt quá tải:

| Ca | Đỉnh mức sử dụng | Thời gian truyền `rx` (P50) | Goodput / tải | Kết luận |
|---|---:|---:|---:|---|
| A, 1 / 2 / 4 luồng | 11 / 21 / 43% | 21 / 43 / 85 ms | 1,0 | Không cảnh báo |
| B, 8 luồng | 43–48% | 87 ms | 1,0 | Không cảnh báo |
| A, 8 luồng | 88–98% | 165–171 ms | 1,0 | Nghi nghẽn Spine 1, do truyền chậm gấp 7 lần |
| A, 8 luồng × 10 yêu cầu/s | 98% | 995 ms | 0,38 | Nghi nghẽn Spine 1, cả hai tín hiệu xác nhận |

Chiều `tx` ở mọi lượt đạt chỉ 2,3–2,9 ms, kể cả khi `rx` bị nghẽn. Vì vậy phải tách hai chiều.

- **80%** nằm giữa 48% và 88%.
- **2 lần** thời gian truyền: riêng tín hiệu này chưa đủ, vì các luồng gửi cùng lúc nên A ở 4 luồng đã gấp 3,5 lần mà chưa nghẽn. Do đó nó chỉ dùng để xác nhận.
- **90%** goodput: trong lượt không quá tải, tỷ lệ này dao động 0,93–1,11 trên cửa sổ 3 giây.

Ngưỡng được chọn từ chính testbed này với một kiểu tải, nên không suy rộng ra mạng khác.

## Các phiên bản

| Phiên bản | Khác biệt |
|---|---|
| v1 | Chỉ xét mức sử dụng |
| v2 | Thêm tín hiệu xác nhận. 24 lượt chính thức được đo khi bản cài dùng v2 |
| v3 | Xét riêng từng chiều, bỏ bản tin đến sau khoảng cảnh báo, kiểm tra gói rơi ở đầu bên kia |

Báo cáo kết quả tính lại cảnh báo bằng v3 từ dữ liệu gốc của 24 lượt đó. v2 và v3 cho **cùng** 12 đoạn cảnh báo.

v3 được sửa theo Codex review **sau** khi đã có số liệu chính thức, nên kết quả RQ2 không phải là kiểm chứng độc lập của v3.
