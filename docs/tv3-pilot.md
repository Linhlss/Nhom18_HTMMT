# TV3 — giám sát liên kết và đối chiếu một cặp A/B

## Thu số đo từ một lượt NetLab

Dịch vụ worker trên Ubuntu đọc bộ đếm kernel bằng `ip -s -j link` trong namespace của từng thiết bị. Mỗi liên kết dùng đầu thứ nhất theo inventory để thống nhất chiều TX/RX. Bộ đo đối chiếu HTB, delay và giới hạn hàng đợi ở cả 20 đầu interface trước và sau lượt chạy. Luật và delta OpenFlow được lấy từ OVS. Nếu profile, phiên testbed hoặc điều kiện đo thay đổi, worker giữ raw cùng thông báo lỗi xuất dữ liệu.

Bộ đếm được đọc theo chu kỳ một giây. Throughput và mức sử dụng dùng khoảng cách monotonic thực tế giữa hai lần đọc và rate HTB. Chỉ dùng cửa sổ nằm trọn trong khoảng đo sau warm-up. Interface mất dữ liệu, counter đặt lại và cửa sổ đọc quá chậm có trạng thái riêng. NetLab hiển thị cửa sổ gần nhất của từng liên kết khi lượt chạy kết thúc. Bảng Giám sát cho chọn lại lượt A hoặc B để xem đủ mười liên kết, cảnh báo và khuyến nghị.

> Từ 10/12/2026, luật hiện hành là `nhom18-link-monitor-v2`, thêm tín hiệu xác nhận theo thời gian phản hồi và goodput. Xem [thresholds.md](thresholds.md). Đoạn dưới mô tả luật của lượt pilot.

Luật pilot `nhom18-link-monitor-v1` báo tải cao theo chiều ở **ít nhất 80% trong ba cửa sổ liên tiếp**. Cảnh báo chỉ ra liên kết nghi nghẽn. Khuyến nghị thử B cần profile A, cả hai client hoạt động và nhánh Spine 2 có đủ dung lượng theo các cửa sổ quan sát. Operator vẫn thao tác Apply và xác nhận preset. Dữ liệu có dưới ba cửa sổ hợp lệ trên mỗi link hoặc có khoảng mất mẫu chưa được dùng để kết luận có hay không có cảnh báo.

## Chạy pilot trên Ubuntu VM

Cài bản source với [hướng dẫn backend](web-backend-guide.md). Hai service dùng mặc định `/var/lib/nhom18-tv3`. Worker ghi dữ liệu, API chỉ đọc. Kiểm tra VM đang rảnh và đồng hồ UTC khớp máy chủ trước khi bắt đầu.

```bash
sudo /usr/bin/python3 scripts/verify-tv3-pilot.py \
  --out "/var/tmp/nhom18-tv3-pilot-$(date -u +%Y%m%dT%H%M%SZ)" \
  --confirm-apply
```

Lệnh dùng cùng bản ghi cấu hình cho A và B với bốn luồng, 10 yêu cầu/giây mỗi luồng, warm-up hai giây và đo 15 giây. Lệnh kiểm tra quyền sở hữu testbed của worker, profile hiện tại và thao tác đang chạy. Cờ xác nhận cho phép áp dụng lần lượt hai preset. Pilot chạy Verify cho từng profile, đòi số đo hợp lệ của cả mười liên kết, kiểm tra đường đi, cảnh báo, khuyến nghị và gọi Compare bằng API. Kết thúc giữ testbed ở profile B để xem trong NetLab.

## Điều kiện Compare

Lượt quá tải có yêu cầu hết hạn vẫn giữ trạng thái `failed`, nhưng hệ thống vẫn xuất số đo liên kết, cảnh báo và khuyến nghị nếu đã đo hết cửa sổ. Khuyến nghị khi đó ghi `load_sustained=false` và chỉ dùng để chẩn đoán.

Hai lượt phải thành công, cùng bản ghi cấu hình, cùng hash workload, giữ được tải và hoàn tất cửa sổ đo. Bộ so sánh đối chiếu thêm UUID boot, phiên testbed, cấu hình HTB ở 20 đầu interface, đường đi, số mẫu hợp lệ và tốc độ đo trên từng luồng. Phần trăm delta lấy A làm mẫu số. Khi A bằng 0, phần trăm để trống. Kết quả dẫn đến raw và SHA-256 cho từng lượt.

Lượt pilot kiểm tra một cặp. Khi thực hiện ma trận chính thức, giữ cố định cấu hình đo và phiên bản ngưỡng, chạy ít nhất ba lần mỗi tổ hợp, rồi tổng hợp theo mức tải gồm số lần lặp, độ dao động và trường hợp B không cải thiện.

## Kết quả pilot ngày 10/12/2026

| Chỉ số | Profile A | Profile B |
|---|---:|---:|
| Run ID | `6b46ed57ade14944b025de7931265e42` | `a8ecc87b134e414ca3cd5151eb78ac47` |
| Yêu cầu thành công | 680/680 | 680/680 |
| Mẫu ứng dụng sau warm-up | 600 | 600 |
| Cửa sổ liên kết hợp lệ | 140 (14 trên mỗi link) | 140 (14 trên mỗi link) |
| Mức sử dụng đỉnh trên các uplink spine | 91,55% | 44,23% |
| Phản hồi P95 | 255,20 ms | 56,77 ms |
| Goodput phản hồi | 20,97 Mbps | 20,97 Mbps |

A đi qua Spine 1. B đưa c1 qua Spine 1 và c2 qua Spine 2 theo delta bộ đếm OpenFlow. A báo tải cao ở chiều RX trên `leaf1-spine1` và `spine1-leaf2`, đồng thời đề xuất thử B. B trả danh sách cảnh báo và khuyến nghị rỗng. Compare trả HTTP 200, ghi nhận P95 thấp hơn 77,76% trong cặp này với goodput phản hồi bằng nhau. Gói `ab-evidence.tar.gz` và SHA-256 của nguồn raw lưu cục bộ trong `.local/runtime-checks/2026-12-10-tv3-pilot`.
