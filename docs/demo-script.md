# Kịch bản demo NetLab

Khoảng 6 phút. Chuẩn bị theo [hướng dẫn backend](web-backend-guide.md), phần mở giao diện. Testbed đang ở A và không có lượt chạy dở.

| Bước | Thao tác | Phải thấy |
|---:|---|---|
| 1 | **Kết nối**, tự dán token | "Đã kết nối", sơ đồ 10 node, Profile A |
| 2 | **Thực nghiệm**: tạo cấu hình 8 luồng, 5 yêu cầu/s, 1024/65536 byte, 5 ms. Chạy | Trạng thái chạy tới thành công |
| 3 | **Giám sát** | `leaf1-spine1` và `spine1-leaf2` khoảng 86%. Cảnh báo "Nghi nghẽn", khuyến nghị thử B kèm lý do |
| 4 | **Điều khiển testbed**: chọn B, **Bỏ qua** | Vẫn ở A |
| 5 | Chạy lại, trong lúc chạy thử **Áp dụng** B | Bị từ chối vì đang có tải. Chờ hoặc hủy lượt |
| 6 | **Áp dụng** B và xác nhận, rồi **Verify** | Profile B, 8/8 ping |
| 7 | Chạy **đúng cấu hình ở bước 2** | Thành công, không có cảnh báo |
| 8 | **So sánh** lượt A ở bước 2 và lượt B | P95 giảm khoảng một nửa, goodput bằng nhau |

Điểm cần nói: B chia tải tĩnh theo client, không phải ECMP. Hệ thống chỉ khuyến nghị, người vận hành quyết định. Goodput không đổi vì A chưa quá tải; lợi ích là thời gian phản hồi.

Nếu có sự cố: báo "Testbed cần khởi động lại" thì Dừng rồi Khởi động. Nếu VM vừa được mở lại, chạy `sudo systemctl restart systemd-timesyncd` trước.
