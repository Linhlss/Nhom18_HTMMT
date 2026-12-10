# Gói kỹ thuật bàn giao TV4 — 10/12/2026

Trạng thái: **đã đo xong, chờ Codex re-review và TV4 nghiệm thu.** Không mục nào ở đây tự coi là đã nghiệm thu.

## Kết quả chính thức

| | |
|---|---|
| Số liệu | [results/matrix-final/report.md](../results/matrix-final/report.md), kèm CSV và biểu đồ |
| Quy mô | 24/24 lượt hợp lệ, 12/12 cặp Compare đạt, 26 lượt đã chạy |
| Bản cài | commit `43d78dc8fdc3e740c1a44800c4c3077b9b35924b`, cài từ clone sạch |
| Môi trường | Ubuntu 24.04 ARM64, kernel 6.8.0-155, VM của TV1 |
| Phiên mạng / lần khởi động | `1b8ab5aaa034dc8c` / `2f9d52ab-8968-4e36-ae84-ab63ac4a730f` |
| Thời gian | 10/12/2026, 13:26–13:47 UTC |
| Dữ liệu gốc | [nhom18-matrix-final.tgz](../results/raw/nhom18-matrix-final.tgz), SHA-256 cạnh tệp |

Dựng lại toàn bộ bảng và biểu đồ:

```bash
tar xzf results/raw/nhom18-matrix-final.tgz -C results/raw
```

```bash
python3 analysis/summarize_matrix.py results/raw/nhom18-matrix-final --out /tmp/nhom18-kiem-tra
```

Lệnh thứ hai tự tính lại P95 từ từng yêu cầu, đối chiếu checksum và kiểm tra lại 12 cặp. Biểu đồ cần Matplotlib.

## Kết luận kỹ thuật

**RQ1, hiệu năng theo tải (A).** Từ 1 lên 8 luồng, phản hồi trung bình tăng 31 → 51 → 92 → 176 ms, P95 tăng 35 → 54 → 97 → 208 ms. Goodput luôn bằng tải đưa vào (tối đa 21 Mbit/s). Spine 1 dùng trung bình từ 11% lên 86%.

**RQ2, phát hiện điểm nghẽn.** Cả 3 lượt A ở 8 luồng đều báo `leaf1-spine1` và `spine1-leaf2`, chiều máy chủ → client. 21 lượt còn lại không báo. Hai liên kết cùng bị báo vì chúng nối tiếp trên một đường. Gói rơi chỉ thấy ở `spine1-leaf2`, khoảng 149 gói mỗi lượt, nên hàng đợi hình thành ở cổng leaf2 hướng về Spine 1.

**RQ3, B so với A.**

| Luồng | Phản hồi trung bình | P95 | Goodput |
|---:|---:|---:|---|
| 1 | không khác biệt | không khác biệt | không đổi |
| 2 | giảm 37% | giảm 38% | không đổi |
| 4 | giảm 47% | giảm 44% | không đổi |
| 8 | giảm 48% | giảm 52% | không đổi |

Ở 2, 4 và 8 luồng, cả ba lần lặp cùng chiều và vượt nhiễu đo. **B không cải thiện khi chỉ có 1 luồng**, vì luồng đó vẫn đi Spine 1.

## Giới hạn phải ghi trong báo cáo

- Ngưỡng phát hiện được chọn trên chính testbed này với cùng kiểu tải. RQ2 cho thấy luật nhất quán, **chưa phải kiểm chứng độc lập**.
- P95 của A ở 8 luồng tăng dần qua ba lần lặp: 185, 207, 232 ms. Chỉ có ba lần nên chưa biết là ngẫu nhiên hay do máy chậm dần.
- VM thỉnh thoảng bị khựng. Hai lượt bị loại và đo lại, mỗi profile một lượt. Lượt A bị loại có P95 299 ms, cao hơn các lượt được giữ, nên lợi ích của B nếu lệch thì lệch về phía thấp.
- Mọi luồng gửi cùng lúc theo lịch cố định, nên mỗi đợt là trường hợp dồn tải nặng.
- Một VM, một kiểu tải, tối đa 21 Mbit/s. Không suy rộng ra thiết bị thật.

## Đối chiếu rubric

| Mã | Minh chứng | Còn lại |
|---|---|---|
| E01, E02 | [verify-network](../evidence/qa/2026-12-10/verify-network/result.json): 10 node, HTB 20 đầu, ping, PCAP và bộ đếm cho A/B ba lượt | TV4 kiểm tra |
| E03 | [summary.csv](../results/matrix-final/summary.csv), log yêu cầu trong gói dữ liệu gốc | TV4 kiểm tra |
| E04 | [metrics-spec.md](metrics-spec.md), [idle-ping.csv](../results/matrix-final/idle-ping.csv), bộ đếm trong gói dữ liệu gốc | TV1 kiểm tra |
| E05, E06 | [thresholds.md](thresholds.md), [test_detect.py](../tests/test_detect.py), [alerts.csv](../results/matrix-final/alerts.csv) | TV3 xác nhận luật, TV4 kiểm tra |
| E07 | [operator-cycle.json](../evidence/qa/2026-12-10/operator-cycle.json), [edge](../evidence/qa/2026-12-10/edge/report.json), [rollback](../evidence/qa/2026-12-10/rollback/report.json) | TV4 kiểm tra |
| E08 | [report.md](../results/matrix-final/report.md), [pairs.csv](../results/matrix-final/pairs.csv) | TV1 kiểm tra |
| E09 | Cài từ clone sạch trên VM TV1 | **Thành viên khác phải chạy trên máy mình** |
| E10 | Bảng, biểu đồ và [nhật ký AI](ai-prompts-verification-log.md) | TV4 viết báo cáo |

## Lệnh đã chạy

| Kiểm tra | Nơi chạy | Commit | Kết quả |
|---|---|---|---|
| `python -m unittest discover -s tests` | macOS và Ubuntu VM | `41f9919` | 173 đạt, exit 0 |
| `python workload/test_concurrency.py` | macOS và Ubuntu VM | `0d2990a` | 5 đạt, exit 0 |
| `node --test tests/test_ui*.js` | macOS | `0d2990a` | 20 đạt |
| `scripts/verify-network.py` | Ubuntu VM | `43d78dc` | exit 0 |
| `scripts/verify-web-edge-cases.py`, `verify-web-rollback.py` | Ubuntu VM | `23d31b3` | exit 0 |
| Vòng vận hành đầy đủ qua API | Ubuntu VM | `41f9919` | 13/13 bước đạt |
| Tắt VM đột ngột, dọn bridge có dấu, giữ bridge lạ | Ubuntu VM | `0d2990a` | [log](../evidence/qa/2026-12-10/log-reset.txt), [log](../evidence/qa/2026-12-10/log-bridge.txt) |

Sau khi đo, mã chỉ đổi một chỗ: hàng chờ kết nối của `networkctl.py`. Thay đổi đó không ảnh hưởng số liệu.

## Chưa xác minh

- Giao diện NetLab nối với VM thật ở bản này. Cần một người nhập token và làm theo [kịch bản demo](demo-script.md).
- Cài và chạy trên máy của thành viên khác.
