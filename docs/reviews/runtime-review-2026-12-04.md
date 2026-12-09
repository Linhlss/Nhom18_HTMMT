# Kiểm tra runtime trên VM nhóm trưởng ngày 04/12/2026

Lượt kiểm tra diễn ra trên Ubuntu 24.04 ARM64, kernel 6.8.0-149-generic và Open vSwitch 3.3.9. Dashboard lấy từ commit `cb23056`. Backend đang chạy trong VM ở commit `429abff`.

| Hạng mục | Quan sát |
| --- | --- |
| Kết nối | SSH, API và worker hoạt động. API health/ready trả HTTP 200 với token hợp lệ. |
| Mạng profile B | Verify báo lỗi. Topology có đủ 10 node và 10 liên kết. Cả bốn switch có bảng OpenFlow trống. Tám hướng ping giữa hai client và hai máy chủ đều mất 3/3 gói. |
| Giới hạn băng thông | `leaf1-eth2` và `leaf1-eth3` chỉ báo qdisc `noqueue`, không có lớp HTB. Dung lượng 25 Mbit/s trong mô hình chưa được xác nhận trên hai cổng này. |
| Dữ liệu TV2 | Client HTTP/SSE của frontend chạy qua Node đọc được 29 lượt lịch sử và nhận sự kiện của Verify. CSV của một lượt cũ dài 51.764 byte, có SHA-256 khớp manifest và response header. |
| Dữ liệu TV3 | Telemetry, alerts và recommendations báo `dependency_unavailable`. Điểm vào Compare trả HTTP 503 và nêu provider chưa được cấu hình. |

Log ghi `ovs-vswitchd` đã khởi động lại ngày 03/12/2026 trong khi session B vẫn tồn tại. Đây là một dấu hiệu để điều tra việc mất rule. API status vẫn hiển thị profile B theo session đang tồn tại. Kết quả Verify và cấu hình HTB thực tế mới xác nhận được tình trạng chuyển tiếp và giới hạn băng thông.

Lượt này dừng trước bước chạy tải mới vì Verify thất bại. Số liệu CSV được đọc từ lịch sử. Các thao tác trên trình duyệt và benchmark A/B chưa được kiểm chứng trong lượt này. Kết quả là ghi nhận tại ngày 04/12 để TV4 đối chiếu khi cập nhật báo cáo. Log gốc lưu cục bộ trên máy nhóm trưởng.

TV1 cần xác minh lại rule, ping và HTB sau khi khôi phục testbed. TV2 cần đồng bộ bản triển khai và xác minh API/dashboard. TV3 cần cung cấp dữ liệu từ collector và Compare để TV4 kiểm tra luồng tích hợp.
