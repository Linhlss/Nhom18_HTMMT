# Kết quả ma trận `matrix-final`

Đo từ 2026-12-10T13:26:27Z trên kernel `6.8.0-155-generic`, phiên mạng `1b8ab5aaa034dc8c`, bản cài `43d78dc8fdc3e740c1a44800c4c3077b9b35924b`. 24 lượt hợp lệ, 12 cặp Compare đạt, 2 lượt không đạt.

Giá trị là trung bình ± độ lệch chuẩn mẫu giữa các lần lặp. P95 tính theo hạng gần nhất trong từng lượt.

| Luồng | Profile | Lượt | Tải đưa vào (Mbit/s) | Phản hồi TB (ms) | P95 (ms) | Goodput (Mbit/s) | Spine 1 TB (%) | Spine 2 TB (%) | Đỉnh tải spine (%) | Gói rơi | Lượt có cảnh báo |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | A | 3 | 2,6 | 31,4 ± 0,9 | 34,7 ± 2,2 | 2,6 ± 0,0 | 10,5 ± 0,0 | 0,0 ± 0,0 | 10,8 ± 0,2 | 0 | 0/3 |
| 1 | B | 3 | 2,6 | 31,3 ± 1,0 | 34,2 ± 1,6 | 2,6 ± 0,0 | 10,5 ± 0,0 | 0,0 ± 0,0 | 11,0 ± 0,5 | 0 | 0/3 |
| 2 | A | 3 | 5,2 | 51,0 ± 0,8 | 53,9 ± 1,0 | 5,2 ± 0,0 | 21,2 ± 0,0 | 0,0 ± 0,0 | 21,5 ± 0,3 | 0 | 0/3 |
| 2 | B | 3 | 5,2 | 32,1 ± 2,8 | 33,2 ± 1,6 | 5,2 ± 0,0 | 10,5 ± 0,0 | 10,5 ± 0,0 | 10,9 ± 0,3 | 0 | 0/3 |
| 4 | A | 3 | 10,5 | 91,7 ± 0,4 | 97,3 ± 0,3 | 10,5 ± 0,0 | 42,9 ± 0,0 | 0,0 ± 0,0 | 43,1 ± 0,1 | 0 | 0/3 |
| 4 | B | 3 | 10,5 | 48,8 ± 0,2 | 54,4 ± 0,8 | 10,5 ± 0,0 | 21,2 ± 0,0 | 21,2 ± 0,0 | 21,4 ± 0,1 | 0 | 0/3 |
| 8 | A | 3 | 21,0 | 176,1 ± 2,9 | 208,0 ± 23,7 | 21,0 ± 0,0 | 85,9 ± 0,0 | 0,0 ± 0,0 | 93,0 ± 0,7 | 149 | 3/3 |
| 8 | B | 3 | 21,0 | 91,6 ± 0,4 | 100,4 ± 4,7 | 21,0 ± 0,0 | 42,9 ± 0,0 | 42,9 ± 0,0 | 43,6 ± 1,0 | 0 | 0/3 |

## B so với A ở cùng mức tải

Khoảng là thay đổi nhỏ nhất và lớn nhất giữa các cặp lặp. Chỉ kết luận tăng hoặc giảm khi mọi lần lặp cùng chiều. Ở 1 luồng, A và B đi cùng một đường. Cột cuối cho biết thay đổi có lớn hơn chênh lệch lớn nhất quan sát được ở 1 luồng hay không.

| Luồng | Chỉ số | A | B | Thay đổi | Khoảng | Xu hướng ở B | Lớn hơn chênh lệch ở 1 luồng |
|---:|---|---:|---:|---:|---:|---|---|
| 1 | Phản hồi TB (ms) | 31,4 | 31,3 | -0,3% | -6,1% đến 5,3% | không nhất quán | — |
| 1 | P95 (ms) | 34,7 | 34,2 | -1,6% | -10,8% đến 7,2% | không nhất quán | — |
| 1 | Goodput (Mbit/s) | 2,6 | 2,6 | 0,0% | 0,0% đến 0,0% | không đổi | — |
| 1 | Đỉnh tải spine (%) | 10,8 | 11,0 | 1,3% | -3,5% đến 7,9% | không nhất quán | — |
| 2 | Phản hồi TB (ms) | 51,0 | 32,1 | -37,0% | -41,9% đến -30,1% | giảm | có |
| 2 | P95 (ms) | 53,9 | 33,2 | -38,4% | -41,8% đến -34,9% | giảm | có |
| 2 | Goodput (Mbit/s) | 5,2 | 5,2 | 0,0% | 0,0% đến 0,0% | không đổi | không |
| 2 | Đỉnh tải spine (%) | 21,5 | 10,9 | -49,3% | -50,8% đến -47,0% | giảm | có |
| 4 | Phản hồi TB (ms) | 91,7 | 48,8 | -46,8% | -46,9% đến -46,7% | giảm | có |
| 4 | P95 (ms) | 97,3 | 54,4 | -44,1% | -44,7% đến -43,4% | giảm | có |
| 4 | Goodput (Mbit/s) | 10,5 | 10,5 | 0,0% | 0,0% đến 0,0% | không đổi | không |
| 4 | Đỉnh tải spine (%) | 43,1 | 21,4 | -50,4% | -50,6% đến -50,1% | giảm | có |
| 8 | Phản hồi TB (ms) | 176,1 | 91,6 | -48,0% | -48,6% đến -47,3% | giảm | có |
| 8 | P95 (ms) | 208,0 | 100,4 | -51,7% | -54,4% đến -47,1% | giảm | có |
| 8 | Goodput (Mbit/s) | 21,0 | 21,0 | 0,0% | 0,0% đến 0,0% | không đổi | không |
| 8 | Đỉnh tải spine (%) | 93,0 | 43,6 | -53,1% | -54,1% đến -51,9% | giảm | có |

## Điểm nghi nghẽn

Tính lại từ bộ đếm và nhật ký gốc bằng luật `nhom18-link-monitor-v3`.

| Profile và tải | Liên kết | Chiều | Lượt có cảnh báo |
|---|---|---|---:|
| A-f8 | leaf1-spine1 | máy chủ → client | 3 |
| A-f8 | spine1-leaf2 | máy chủ → client | 3 |

RTT ICMP khi chưa có tải: trung bình 5,11 ms trên 24 phép đo, từ 4,37 đến 10,10 ms.

## Lượt không đạt

Số đo của các lượt này nằm trong `attempts.csv`, không tính vào các bảng trên.

- `r3-A-f8` lần 1 (e4ba6f6dd6604882a36089be6fd6d81e): telemetry is unavailable: [Errno 11] Resource temporarily unavailable
- `r3-B-f8` lần 1 (c410632a972c4b95876de11ac2df1e0d): send_lag_ms reached 158, limit 100; cause not determined; an independent 20 ms timer was late by up to 178 ms
