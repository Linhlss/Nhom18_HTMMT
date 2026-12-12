# Hợp đồng giao diện mạng

TV2 dùng `control/networkctl.py` cho tiến trình trong namespace. TV3 dùng inventory để gắn bộ đếm với đúng liên kết, chiều và run ID. [Bảng 10 liên kết và hai đầu interface](network-handoff.md#hợp-đồng-10-liên-kết) · [Mô hình thực thi](../topology/model.py)

| Phần | Hợp đồng hiện hành |
|---|---|
| Inventory | 6 host Linux, 4 switch OVS và 10 liên kết. Interface host thuộc namespace của host. Interface switch thuộc namespace root. |
| Dung lượng | HTB ở cả hai đầu. Bốn link leaf–spine có 25 Mbit/s mỗi chiều. Sáu link còn lại có 100 Mbit/s mỗi chiều. |
| Chiều đo | Tại interface đầu trái trong inventory, TX đi từ client đến máy chủ và RX đi từ máy chủ về client. Đọc `ip -s -j link` ở đúng namespace và đối chiếu HTB bằng `tc -s class show`. |
| Profile A/B | A chuyển lưu lượng IPv4 client–server qua Spine 1. B dùng OpenFlow tĩnh theo subnet, c1 qua Spine 1 và c2 qua Spine 2. |
| CLI | `status` cung cấp session, profile, config hash, trạng thái datapath và số lệnh đang chạy. `exec` giữ mã thoát của lệnh trong namespace. `verify` đối chiếu inventory, luật, HTB và ping. `apply` yêu cầu xác nhận và testbed rảnh. |

Giữ `session_id` và `config_hash` trong suốt mỗi phép đo. Khi đổi profile, xác minh lại datapath và lưu config hash mới. Dùng [lược đồ lệnh và đầu ra JSON](network-handoff.md#hợp-đồng-lệnh) cùng [kế hoạch QA](../qa/integration-plan.md) để kiểm tra các tích hợp.
