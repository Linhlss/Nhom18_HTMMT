# Phép thử quá tải 8 luồng × 10 yêu cầu/giây, 23/12/2026

Claude Code chạy theo yêu cầu của thành viên nhóm, để kiểm lại số liệu quá tải trước khi đưa lên slide. Phép thử nằm ngoài 24 lượt chính thức.

- Máy: Ubuntu 24.04 x86_64, 4 vCPU, 4 GiB RAM, Hyper-V trên Windows. Mã đã cài ghi ở `release` trong [report.json](report.json).
- Tải: 1 KiB / 64 KiB, chờ 5 ms, khởi động 5 s, đo 30 s, thời hạn chờ 5 s. Tải phản hồi dự kiến 41,94 Mbit/s, vượt 25 Mbit/s của một nhánh.
- Thứ tự: A B, B A, A B.

| Lần | A thành công trong 30 s đo | B thành công trong 30 s đo |
|---:|---:|---:|
| 1 | 188/2.400 | 2.400/2.400 |
| 2 | 172/2.400 | 2.400/2.400 |
| 3 | 210/2.400 | 2.400/2.400 |
| Tổng | **570/7.200 (7,9%)** | **7.200/7.200** |

P95 của B từ 96,1 đến 96,2 ms. Không tính P95 của A vì phần lớn yêu cầu hết hạn.

Báo cáo cuối kỳ ghi A 0/2.400 và B 2.400/2.400 từ một lượt trước đó trên máy khác. Cả hai cùng cho thấy A quá tải và B trả lời đủ, nhưng số yêu cầu thành công của A không giống nhau.

Chạy lại trong VM: `sudo /usr/bin/python3 -B overload.py`. Từng yêu cầu nằm trong [requests.tgz](requests.tgz), mã kiểm tra ở [SHA256SUMS](SHA256SUMS).
