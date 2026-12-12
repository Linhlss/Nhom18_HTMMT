# Kiểm thử tích hợp NetLab

Dùng bản cài Ubuntu từ commit đang nghiệm thu. Ghi SHA của checkout và `/opt/nhom18/current/RELEASE_SHA`, phiên mạng, boot ID, OS, kiến trúc, lệnh và mã thoát. Ghép từng nhận định với đúng run ID. [Chỉ mục kết quả](../docs/qa-handoff.md)

## Tiêu chí đạt

| Rubric | Kiểm tra | Dấu hiệu đạt |
|---|---|---|
| E01–E02 | `scripts/verify-network.py` và `scripts/qa/qa13_24.py` | 10 node, 10 liên kết, HTB đúng 20 đầu interface, Verify đủ 8 chiều ping. PCAP TCP/8000 profile A có cả hai client ở Spine 1. Profile B có c1 ở Spine 1 và c2 ở Spine 2. |
| E03 | `workload/smoke_test.py --negative` và manifest ma trận | 10/10 request hợp lệ ở smoke, ca sai ID/kích thước/timeout trả mã dự kiến. Ma trận lưu đúng cấu hình, lịch gửi, warm-up và run ID riêng. |
| E04 | `tc -s class show`, bộ đếm kernel và CSV gốc | Capacity theo HTB. Tốc độ tính theo delta byte và thời gian đo thật. TX/RX đúng chiều. Mẫu thiếu hoặc reset giữ trạng thái thiếu hoặc không hợp lệ. |
| E05–E06 | `tests/test_detect.py` và `scripts/qa/qa13_24.py` | A tải cao có tín hiệu hỗ trợ sinh cảnh báo đúng cổng/chiều. Tải thấp qua kiểm tra không báo. Thiếu tham chiếu hoặc Spine 2 bận không đề xuất B. |
| E07 | `scripts/qa/operator_cycle.py`, `verify-web-edge-cases.py`, `verify-web-rollback.py` và [demo trình duyệt](../docs/demo-script.md) | Ignore giữ A. Apply yêu cầu xác nhận, bị chặn khi bận, Verify đạt sau Apply. Lỗi Apply có rollback hoặc trạng thái yêu cầu phục hồi. |
| E08 | `analysis/summarize_matrix.py` và `scripts/qa/qa07.py` | Bộ số liệu chính thức có 24 lượt/12 cặp và tái tạo được từ raw. QA resume thu một lần đúng job dở, giữ ID ô đã xong và đạt 4 ô/2 cặp. |
| E09 | Cài từ clone sạch trên môi trường Ubuntu riêng | Ghi người thao tác, SHA, OS/kiến trúc, log setup, status, Verify, smoke workload và số đo liên kết. Ghi rõ VM do ai quản lý để người nghiệm thu xác nhận phạm vi. |
| E10 | [Gói số liệu và nhật ký sử dụng AI](../docs/qa-handoff.md) | Bảng và hình truy được về dữ liệu, thuật ngữ và giới hạn đo. Bản báo cáo do nhóm kiểm tra và hoàn thiện. |

Python và frontend test chạy bằng dữ liệu dựng sẵn hoặc loopback. Kết quả Ubuntu đính kèm trong chỉ mục có mã thoát, nguồn đầu vào và các phép đo trên Mininet/Open vSwitch thật.

[Đối chiếu Ethernet, IPv4, TCP và PCAP tại c1/c2 và hai spine](protocol-capture.md)

## Tái lập trên Ubuntu 24.04

Chọn commit trong chỉ mục và chạy trên VM dành riêng cho bài thử, khi không có workload đang hoạt động. Cài, kiểm tra topology, rồi dùng đúng nhánh đó cho phép thử web và demo.

```bash
git clone https://github.com/Linhlss/Nhom18_HTMMT.git
cd Nhom18_HTMMT
git checkout --detach a3c01ebf7493b16c8c9fbb349b5e53881bfa5fdf
git rev-parse HEAD
uname -a
sudo bash scripts/setup-ubuntu.sh
sudo /usr/bin/python3 -B scripts/verify-network.py --quick --label receiver
sudo /usr/bin/python3 -B control/networkctl.py start --profile A
sudo /usr/bin/python3 -B control/networkctl.py status
sudo /usr/bin/python3 -B control/networkctl.py verify
sudo /usr/bin/python3 -B workload/smoke_test.py --negative --label receiver
sudo /usr/bin/python3 -B measurement/week1_probe.py --label receiver
sudo tc -s class show dev leaf1-eth2
sudo tc -s class show dev leaf1-eth3
ip -s -j link show dev leaf1-eth2
ip -s -j link show dev leaf1-eth3
sudo /usr/bin/python3 -B control/networkctl.py stop
```

Giữ log trong các thư mục mà script in ra và ghi lại mã thoát. Nếu cần chạy phần web, dùng [hướng dẫn backend](../docs/web-backend-guide.md) và [lệnh kiểm thử](../docs/qa-handoff.md#chạy-lại-các-bài-qa) trong thư mục kết quả mới. Chỉ áp dụng hoặc dừng phiên mà người chạy đã dựng cho bài thử.
