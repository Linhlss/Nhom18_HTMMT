# Kiểm chứng giao thức trên đường đi A/B

Bắt gói ngày 12/12/2026 trên Ubuntu ARM64, commit `a3c01eb`. Hai lượt dùng cùng một cấu hình 8 luồng và cùng phiên Mininet. Compare trả `ready`. [Run ID, boot/session, lệnh và SHA-256](../evidence/qa/2026-12-12/protocol/report.json) · [Kết quả Compare](../evidence/qa/2026-12-12/protocol/compare.json)

| Profile | c1-eth0 | c2-eth0 | spine1-eth1 | spine2-eth1 |
|---|---:|---:|---:|---:|
| A | 2.500 | 2.500 | 2.500, có c1 và c2 | 0 |
| B | 2.500 | 2.500 | 2.500, chỉ c1 | 2.500, chỉ c2 |

Cổng spine ở phía hướng về leaf1 trong namespace root. Hai cổng client nằm trong namespace riêng. Bộ lọc `tcp port 8000` giữ cả hai chiều. Từng bản bắt có giới hạn 2.500 gói, tối đa 6 giây và snaplen 96 byte. Bản bắt rỗng ở Spine 2 của A vẫn đọc được bằng tcpdump.

## Đọc các lớp giao thức

| Lớp | Cách đối chiếu |
|---|---|
| Ethernet và ARP | Dùng `tcpdump -enn -r` để xem MAC và EtherType tại điểm bắt. Client gửi frame cho MAC của chặng tiếp theo. ARP giúp xác định MAC đó trên từng mạng con và nằm ngoài bộ lọc TCP của bài này. |
| IPv4 | Đối chiếu IP nguồn và IP đích qua các điểm bắt. c1 là `10.18.1.10`, c2 là `10.18.2.10`, hai server là `10.18.3.11` và `10.18.3.12`. |
| TCP | Ở B, mẫu tại c1 ghi `10.18.1.10:45764 → 10.18.3.11:8000`. Mẫu tại c2 ghi `10.18.2.10:49370 → 10.18.3.12:8000`. Cổng client được cấp cho từng kết nối. `seq`, `ack` và hướng IP cho biết bản tin gửi đi hay phản hồi. |
| Ứng dụng | `tcp-binary-v1` đóng khung request và response. Đối chiếu ID, kích thước và thời gian với log ứng dụng theo run ID, vì PCAP chỉ giữ 96 byte đầu mỗi gói. |

Giới hạn số gói giúp kiểm chứng đường đi qua các điểm bắt. Số liệu tải và thời gian phản hồi lấy từ [ma trận chính thức](../results/matrix-final/report.md).

## Tái lập

Trong một phiên QA riêng, bắt ở cửa sổ đo khi job đã chạy và giữ nguyên bộ lọc cho A/B. Tại namespace client, ví dụ với c1:

```bash
sudo /usr/bin/python3 -B control/networkctl.py exec --timeout 12 c1 -- \
  /usr/bin/timeout 6 /usr/bin/tcpdump -nn -i c1-eth0 -s 96 -c 2500 \
  -w /var/tmp/tcp8000-c1.pcap tcp port 8000
```

Tại cổng spine chạy tcpdump từ namespace root. Dùng tên đầu ra riêng cho mỗi interface và profile. Kiểm tra tệp tồn tại, đọc được, không có gói bị kernel bỏ trong lúc bắt và SHA-256 khớp báo cáo. Phiên được dọn sau khi cả hai lượt và Compare kết thúc.
