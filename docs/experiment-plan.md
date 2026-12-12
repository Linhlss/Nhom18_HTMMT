# Kế hoạch đo A/B chính thức (N18-020)

> Đã đo ngày 10/12/2026. Kết quả: [qa-handoff.md](qa-handoff.md).

Chốt tham số trước khi đo. Sau khi bắt đầu đo, không đổi cấu hình, ngưỡng hoặc mã nguồn giữa chừng.

## Ma trận

Hai profile (A, B) × 4 mức tải (1, 2, 4, 8 luồng) × 3 lần lặp = **24 lượt**, khoảng 30 phút.

| Tham số | Giá trị | Lý do |
|---|---|---|
| Tốc độ gửi | 5 yêu cầu/s mỗi luồng | 8 luồng tạo khoảng 21 Mbit/s, A gần bão hòa nhưng mọi yêu cầu vẫn xong. Ở 10 yêu cầu/s, 8 luồng tạo khoảng 42 Mbit/s, vượt 25 Mbit/s của A: thử trên VM ngày 10/12 chỉ 512/1360 yêu cầu thành công, không ghép cặp với B được |
| Yêu cầu / phản hồi | 1024 / 65536 byte | Giữ như pilot |
| Thời gian xử lý giả lập | 5 ms | Giữ như pilot |
| Khởi động / đo | 10 s / 30 s | Đủ 150 mẫu mỗi lượt ở mức 1 luồng. Khởi động 5 s là quá ngắn: khi thử ngày 10/12, một lượt bị khựng lúc khởi động và phần ùn kéo sang 3 giây đầu của cửa sổ đo, đẩy P95 từ khoảng 215 lên 330 ms |
| Hết hạn | 5000 ms | Giữ như pilot |

Cấu hình gốc là [matrix-base.json](../workload/configs/matrix-base.json). Công cụ chỉ thay số luồng.

Tải đưa vào theo chiều máy chủ → client là 2,6 / 5,2 / 10,5 / 21,0 Mbit/s, tương ứng khoảng 11 / 21 / 43 / 86% dung lượng của một liên kết leaf–spine.

## Thứ tự đo

Lần 1 đo A rồi B, lần 2 đo B rồi A, lần 3 đo A rồi B. Lần 2 đảo cả thứ tự số luồng. Cách này giúp sự thay đổi dần của máy ảo không dồn vào một profile. Trước mỗi nhóm, công cụ Verify mạng và đo ping lúc rảnh.

**1 luồng là phép đối chứng.** Luồng duy nhất đi c1 → a1 nên A và B dùng cùng một đường. Chênh lệch ở mức này cho biết độ nhiễu của phép đo. Chênh lệch ở mức khác chỉ đáng kể khi lớn hơn rõ rệt.

## Điều kiện nhận một lượt

Lượt thành công, duy trì được tải, đo hết cửa sổ, đủ số đo của 10 liên kết, và đường đi thật đúng với profile. Toàn bộ 24 lượt phải cùng phiên mạng, cùng lần khởi động VM và cùng bản cài.

**Không yêu cầu nào được gửi trễ quá 100 ms** so với lịch, kể cả lúc khởi động. Đây là ngưỡng nửa khoảng gửi đã có trong [workload-spec](workload-spec.md), nay áp cho từng yêu cầu thay vì P95. Luật áp như nhau cho A và B.

Công cụ chỉ ghi điều quan sát được là `send_lag_ms` vượt ngưỡng. Nguyên nhân có thể là VM bị khựng, CPU bận, hoặc lệnh gửi bị mạng giữ lại. Để giúp phân biệt, mỗi lượt có thêm `heartbeat_worst_ms`: độ trễ của một đồng hồ 20 ms chạy độc lập với mạng.

**Ảnh hưởng lên kết luận:** nếu luật loại lượt chậm của A nhiều hơn của B, phần còn lại của A trông tốt hơn thực tế, tức lợi ích của B bị **đánh giá thấp**. Số lần loại theo profile nằm ở `rejected_runs`, số đo của lượt bị loại nằm ở `attempts.csv`.

Lượt không đạt được chạy lại, tối đa ba lần cho mỗi ô. Mọi lượt đều được lưu kèm lý do. Không xóa lượt xấu.

## Điều kiện nhận một cặp A/B

Compare phải trả `ready` cho đúng hai lượt đó. Công cụ tổng hợp kiểm tra lại từ dữ liệu đã lưu: cùng bản ghi cấu hình và hash tải, cùng số mẫu, cùng phiên mạng, lần khởi động và HTB, tốc độ gửi thật của từng luồng lệch không quá **10%**. Luật nằm trong [pairs.py](../analysis/pairs.py).

Chỉ cần một ô hoặc một cặp không đạt, `run-matrix.py` thoát mã 1 và `summarize_matrix.py` thoát mã 2, **không xuất bảng kết quả**, chỉ có `diagnostic.md` và `attempts.csv`. Chạy lại với `--resume`:

- Cặp bị Compare xác nhận là không tương thích (`invalid_pair`) được đo lại cả hai lượt, dữ liệu cũ vẫn giữ.
- Lỗi khác như HTTP 503 chỉ được hỏi lại, không đo lại.
- Cặp đã đạt được giữ nguyên.
- Nếu VM, phiên mạng hoặc bản cài đã đổi, công cụ dừng và không sửa gì trong thư mục kết quả.

Bảng kết quả chỉ dùng đúng những cặp đã qua kiểm tra. Lượt có nhãn khác với kế hoạch đo sẽ bị từ chối.

## A ở 8 luồng dao động nhiều

Liên kết chạy gần bão hòa và luôn rơi gói. Bảy lượt thử ngày 10/12 cho P95 của A là 185, 211, 219, 330 ms (khởi động 5 s) và 187, 395, 185 ms (khởi động 10 s). Lượt 395 ms có yêu cầu gửi trễ 286 ms nên bị loại. P95 của B nằm trong 97–118 ms. Báo cáo phải ghi cả độ lệch chuẩn.

## Cách chạy

Trên máy Mac, cắm sạc, đóng các ứng dụng nặng và không dùng máy trong lúc đo. Giữ máy không ngủ, vì VM bị tạm dừng sẽ làm hỏng lượt đang chạy:

```bash
caffeinate -dims -t 3600
```

Trong VM, đồng bộ giờ rồi chạy ở nền để mất SSH cũng không sao:

```bash
sudo systemctl restart systemd-timesyncd
```

```bash
sudo systemd-run --unit=nhom18-matrix --collect /usr/bin/python3 /opt/nhom18/current/scripts/run-matrix.py --out /var/tmp/nhom18-matrix-01 --label matrix-01 --confirm-apply
```

```bash
journalctl -fu nhom18-matrix -o cat
```

Nếu bị ngắt, chạy lại đúng lệnh và thêm `--resume`. Nếu công cụ báo mạng mất luật hoặc giới hạn băng thông, dừng rồi khởi động lại testbed và đo lại từ đầu trong thư mục mới.

Không đo vào khoảng 13:00–14:00 giờ Việt Nam. Ubuntu tự cập nhật vào khoảng này.

## Sau khi đo

Chép thư mục kết quả về `results/raw/` trên máy Mac rồi chạy:

```bash
python3 analysis/summarize_matrix.py results/raw/nhom18-matrix-01 --out results/matrix-01
```

Thư mục `--out` phải mới hoặc rỗng. Kết quả gồm:

| Tệp | Nội dung |
|---|---|
| `report.md` | Bảng tổng hợp, so sánh, điểm nghi nghẽn |
| `summary.csv` | Từng lượt |
| `aggregate.csv` | Trung bình, độ lệch chuẩn, nhỏ nhất, lớn nhất |
| `pairs.csv`, `comparison.csv` | Từng cặp và tổng hợp B so với A |
| `alerts.csv` | Cảnh báo kèm liên kết, chiều và tín hiệu |
| `attempts.csv` | Mọi lượt, kể cả lượt bị loại |
| `*.pdf`, `*.png` | Biểu đồ, cần Matplotlib |

Công cụ tính lại P95 từ từng yêu cầu gốc và dừng nếu dữ liệu không khớp.

## Trả lời câu hỏi nghiên cứu

| Câu hỏi | Dữ liệu |
|---|---|
| RQ1: hiệu năng thay đổi thế nào theo tải | `aggregate.csv`, profile A, 1 → 8 luồng |
| RQ2: có phát hiện đúng điểm nghẽn không | `alerts.csv`: A ở 8 luồng phải báo đúng liên kết Spine 1 và chiều máy chủ → client, các mức thấp không được báo. Luật: [thresholds.md](thresholds.md) |
| RQ3: B có tốt hơn A không | `comparison.csv`. Chỉ kết luận khi cả ba lần lặp cùng chiều và chênh lệch lớn hơn nhiễu đo ở 1 luồng |

## Giới hạn phải ghi trong báo cáo

- Mọi luồng gửi cùng lúc theo một lịch cố định, nên mỗi đợt gửi là trường hợp dồn tải nặng. Thời gian phản hồi phản ánh kiểu tải này.
- A và B có cùng goodput khi chưa quá tải. Lợi ích của B là thời gian phản hồi và mức sử dụng liên kết, không phải goodput.
- Hai spine không phải đường dự phòng: ARP luôn đi qua Spine 1.
- Toàn bộ chạy trên một máy ảo, nên kết quả không đại diện cho thiết bị mạng thật.
