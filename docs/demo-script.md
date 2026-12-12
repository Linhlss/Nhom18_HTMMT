# Kịch bản demo NetLab

Khoảng 6 phút. Mở giao diện theo [hướng dẫn NetLab](netlab-handoff.md). Testbed đang ở A và không có lượt chạy dở.

| Bước | Thao tác | Phải thấy |
|---:|---|---|
| 1 | **Kết nối**, tự dán token, **Kết nối & kiểm tra** | "Đã kết nối", "Sơ đồ · Profile A" |
| 2 | **Thực nghiệm** → chọn cấu hình 8 luồng (hoặc **Tạo cấu hình**: 8 luồng, 5 yêu cầu/s, 1024/65536 byte, 5 ms) → **Bắt đầu lượt chạy** | Hoàn tất. Mở **Thông tin lượt chạy** để ghi run ID A |
| 3 | **Giám sát** | Hai cảnh báo "Nghi nghẽn" ở `leaf1-spine1` và `spine1-leaf2`; khuyến nghị "Cân nhắc thử Profile B" |
| 4 | **So sánh** → **Điều chỉnh mạng** → chọn Profile B → **Bỏ qua** | Vẫn "Profile A" |
| 5 | Cùng bảng: tích ô xác nhận → **Xác nhận & Apply** | "Profile B". Nút bị khóa khi chưa tích |
| 6 | Cùng bảng: **Kiểm tra mạng** | "verify · Hoàn tất" |
| 7 | **Thực nghiệm** → **đúng cấu hình ở bước 2** → **Bắt đầu lượt chạy** | Hoàn tất, ghi run ID B. **Giám sát** không còn cảnh báo |
| 8 | **So sánh** → chọn đúng hai lượt vừa chạy → **So sánh** | "Đã đối chiếu điều kiện mạng và tải", P95 giảm khoảng một nửa, goodput 0% |

Ở bước 8, ô Profile B có thể đang chọn sẵn một lượt khác. Nếu trang báo "Hai lượt khác cấu hình tải" thì chọn lại.

## Khi trình bày số liệu chính thức

Chọn đúng cặp 8 luồng, lần lặp 1. Danh sách còn hiện cả những lượt đã bị loại, nên phải đối chiếu theo giờ.

| | Trong danh sách | Run ID |
|---|---|---|
| A | 20:28 · matrix-final-f8 | `5f41fe29cde34b7cbe303952c54ba32d` |
| B | 20:32 · matrix-final-f8 | `3da23af81bf94326a2e667cae4e16c80` |

Phải thấy: P95 185 → 97,9 ms, giảm 47,1%.

## Điểm cần nói

B chia tải tĩnh theo client, không phải ECMP. Hệ thống chỉ khuyến nghị, người vận hành quyết định. Goodput không đổi vì A chưa quá tải; lợi ích là thời gian phản hồi.

Nếu có sự cố: báo "Testbed cần khởi động lại" thì mở **Điều khiển testbed**, Dừng rồi Khởi động. Nếu VM vừa được mở lại, chạy `sudo systemctl restart systemd-timesyncd` trước.

Ảnh chụp từng bước của lần chạy ngày 10/12/2026: [evidence/qa/2026-12-10/closeout/netlab](../evidence/qa/2026-12-10/closeout/netlab/).

Lượt kiểm tra lại ngày 12/12/2026 ghi hai run ID và kết quả P95 184,8 → 97,2 ms. [Ảnh Chrome và kết quả](../evidence/qa/2026-12-12/netlab/)
