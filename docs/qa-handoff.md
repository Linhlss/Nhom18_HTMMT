# Gói kỹ thuật bàn giao TV4

Trạng thái: **đã đo xong, chờ TV4 nghiệm thu.** Không mục nào ở đây tự coi là đã nghiệm thu.

## Đối chiếu bản bàn giao ngày 12/12/2026

Codex thực hiện kiểm thử và ghi minh chứng trên Ubuntu VM của TV1 và môi trường độc lập. Mỗi lượt ghi SHA thực thi. [PR #21](https://github.com/Linhlss/Nhom18_HTMMT/pull/21) · [Kế hoạch QA E01–E10](../qa/integration-plan.md) · [Slide và kịch bản nộp](../slides/README.md)

| Mục | SHA và lệnh | Kết quả kiểm chứng |
|---|---|---|
| 7 — Resume | `9ef444e`, `scripts/qa/qa07.py` | Exit 0, 7/7, 4 ô và 2 cặp, 0 lượt bị loại. Job A 8 luồng đang chạy được thu đúng một lần. [Báo cáo](../evidence/qa/2026-12-12/resume/report.json) · [Manifest trước](../evidence/qa/2026-12-12/resume/manifest-before.json) · [Manifest sau](../evidence/qa/2026-12-12/resume/manifest-after.json) |
| 13 — Cảnh báo | `9ef444e`, `scripts/qa/qa13_24.py` | Exit 0. Thiếu tham chiếu báo `insufficient_data`, Spine 2 bận chặn khuyến nghị, Verify đạt sau khi dừng tải nền. [QA cảnh báo](../evidence/qa/2026-12-12/pcap/report.json) |
| 20 — NetLab | `9ef444e`, [kịch bản](demo-script.md) trên Chrome | Ignore giữ A, xác nhận để Apply B, Verify 8/8, Run B và Compare đúng hai lượt. P95 184,8 → 97,2 ms, goodput 21 Mbit/s cả hai lượt. [Run ID và ảnh](../evidence/qa/2026-12-12/netlab/) |
| 23 — Loại lượt | `9ef444e`, `analysis/summarize_matrix.py` | 916 checksum khớp, tái tạo đúng tám tệp đã công bố, 24 lượt/12 cặp. Lý do của hai lượt bị loại theo [attempts.csv](../results/matrix-final/attempts.csv). |
| 24 — PCAP | `9ef444e`, `scripts/qa/qa13_24.py` | Bốn PCAP TCP/8000. A bắt được 2.500 gói ở Spine 1 và 0 ở Spine 2. B bắt được 2.500 ở mỗi spine, đúng client. [Run ID, lệnh và SHA-256](../evidence/qa/2026-12-12/pcap/report.json) |
| 25 — Chỉ mục PR | [QA](../qa/integration-plan.md), [log AI](ai-prompts-verification-log.md) và bộ slide | Có lệnh chạy, tiêu chí, SHA và đường dẫn minh chứng. Gói chính thức truy về bản đo `43d78dc`. |

Sau khi Ubuntu VM khởi động lại sạch, độ trễ gửi tối đa của A 8 luồng là 4,53 ms và B 1 luồng là 11,37 ms với ngưỡng 100 ms. Log cũ ghi đồng hồ độc lập cũng bị trễ cùng lúc. Phạm vi quan sát được là lịch chạy trong VM. [Đối chiếu resume](../evidence/qa/2026-12-12/resume/verification.json)

Bản `a3c01eb` giữ kiểm tra quyền của worker và tránh tạo bytecode trong release. Trên Ubuntu VM của nhóm, cài bản này thành công. 195 bài Python, 5 bài concurrency, edge-case và rollback đều đạt. [Kết quả Ubuntu](../evidence/qa/2026-12-12/ubuntu-checks.json)

Bài kiểm chứng trên `a3c01eb` bổ sung tám PCAP TCP/8000 tại c1, c2 và hai spine. Hai lượt dùng cùng bản ghi cấu hình và Compare trả `ready`. [Phân tích giao thức và lệnh bắt gói](../qa/protocol-capture.md)

### Cài sạch trên máy Ubuntu độc lập

GitHub Actions checkout `a3c01eb` trên Ubuntu 24.04 x86_64. Setup, Verify 8 hướng, smoke, probe, operator 13/13, PCAP 9/9 và resume 7/7 đều chạy thành công. Cả 4 ô và 2 cặp Compare trong bài resume đạt. Workflow chuẩn hóa quyền thư mục `/opt` trong máy dùng một lần trước khi chạy installer. [Log GitHub](https://github.com/Linhlss/Nhom18_HTMMT/actions/runs/48933504204) · [Minh chứng lưu trong repo](../evidence/qa/2026-12-12/hosted-ubuntu/)

## Kết quả chính thức

| | |
|---|---|
| Số liệu | [results/matrix-final/report.md](../results/matrix-final/report.md), kèm CSV và biểu đồ |
| Quy mô | 24/24 lượt hợp lệ, 12/12 cặp Compare đạt, 26 lượt đã chạy |
| Bản cài khi đo | commit `43d78dc8fdc3e740c1a44800c4c3077b9b35924b`, cài từ clone sạch |
| Môi trường | Ubuntu 24.04 ARM64, kernel 6.8.0-155, VM của TV1 |
| Phiên mạng / lần khởi động | `1b8ab5aaa034dc8c` / `2f9d52ab-8968-4e36-ae84-ab63ac4a730f` |
| Thời gian | 10/12/2026, 13:26–13:47 UTC |
| Dữ liệu gốc | [nhom18-matrix-final.tgz](../results/raw/nhom18-matrix-final.tgz), 916 tệp, [SHA-256](../results/raw/nhom18-matrix-final.tgz.sha256) |

Số liệu thuộc về bản `43d78dc`. Các sửa đổi sau đó không đổi bảng hiệu năng nào. Riêng cảnh báo được tính lại từ dữ liệu gốc bằng luật v3, và ra cùng 12 đoạn cảnh báo.

Dựng lại toàn bộ bảng và biểu đồ:

```bash
tar xzf results/raw/nhom18-matrix-final.tgz -C results/raw
```

```bash
python3 analysis/summarize_matrix.py results/raw/nhom18-matrix-final --out /tmp/nhom18-kiem-tra
```

Lệnh thứ hai tính lại P95 từ từng yêu cầu, tính lại cảnh báo từ bộ đếm, đối chiếu checksum và kiểm tra 12 cặp. Biểu đồ cần Matplotlib.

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

Ở 2, 4 và 8 luồng, cả ba lần lặp cùng chiều, và mức giảm lớn hơn chênh lệch lớn nhất quan sát được giữa A và B ở 1 luồng (10,8%). **B không cải thiện khi chỉ có 1 luồng**, vì luồng đó vẫn đi Spine 1.

## Giới hạn phải ghi trong báo cáo

- Ngưỡng phát hiện được chọn trên chính testbed này với cùng kiểu tải. Luật v3 còn được sửa sau khi đã có số liệu. RQ2 cho thấy luật nhất quán, **chưa phải kiểm chứng độc lập**.
- P95 của A ở 8 luồng tăng dần qua ba lần lặp: 185, 207, 232 ms. Chỉ có ba lần nên chưa biết là ngẫu nhiên hay do máy chậm dần.
- Hai lượt bị loại rồi đo lại. **Chưa xác định được nguyên nhân gốc**, và không đủ dữ liệu để nói việc loại làm kết quả lệch về phía nào:

| Lượt | Job | Lý do ghi trong manifest | Quan sát kèm theo |
|---|---|---|---|
| `r3-A-f8` lần 1 | `e4ba6f6dd6604882a36089be6fd6d81e` | Không có số đo liên kết, lỗi `EAGAIN` | gửi trễ tối đa 114 ms, P95 299 ms |
| `r3-B-f8` lần 1 | `c410632a972c4b95876de11ac2df1e0d` | Gửi trễ 157,9 ms, ngưỡng 100 ms | đồng hồ độc lập trễ tới 178 ms |

- Mọi luồng gửi cùng lúc theo lịch cố định, nên mỗi đợt là trường hợp dồn tải nặng.
- Một VM, một kiểu tải, tối đa 21 Mbit/s. Không suy rộng ra thiết bị thật.

## Sáu mục Codex giao

Yêu cầu gốc: [claude-qa-closeout.md](claude-qa-closeout.md). Bản cài khi thử: `acdaaa480c8d15b12afa072375feb86e49c5ac6b`, phiên `45ba44ea5aa1a631`.

| Mục | Kết quả | Minh chứng |
|---|---|---|
| 7. Ngắt và tiếp tục | Ngắt khi job `a703c3be…` đang chạy (exit 130). `--resume` thu đúng job đó một lần, giữ lượt đã xong, hoàn tất 4 ô và 2 cặp (exit 0) | [report](../evidence/qa/2026-12-10/closeout/qa07/report.json), [manifest trước](../evidence/qa/2026-12-10/closeout/qa07/manifest-before.json), [sau](../evidence/qa/2026-12-10/closeout/qa07/manifest-after.json), [script](../scripts/qa/qa07.py) |
| 13. Thiếu dữ liệu | Tải 85–88% nhưng cỡ gói chưa có mức tham chiếu: cảnh báo `insufficient_data`, không đề xuất B. Lượt `f7e95fc2…` | [report](../evidence/qa/2026-12-10/closeout/qa13-24/report.json), mục `insufficient_data` |
| 13. Spine 2 hết dư địa | Spine 1 nghi nghẽn (88–93%), `leaf1-spine2` chạm 64% nên **không** đề xuất B. Lượt `000b80a1…` | cùng tệp, mục `spine2_busy`; [script](../scripts/qa/qa13_24.py) |
| 20. Demo NetLab | Đủ vòng trên giao diện: A `a194f7af…` → cảnh báo → Bỏ qua → Apply B → Verify 8/8 → B `67629970…` → Compare. P95 202,6 → 100,2 ms | [12 ảnh và mã thao tác](../evidence/qa/2026-12-10/closeout/netlab/) |
| 23. Lý do loại lượt | Đã sửa ở phần giới hạn phía trên | [attempts.csv](../results/matrix-final/attempts.csv) |
| 24. PCAP TCP/8000 | Bốn tệp, xem bảng dưới | [thư mục](../evidence/qa/2026-12-10/closeout/qa13-24/) |

**Điều cần biết khi nghiệm thu:**

- Ở ca Spine 2, profile A không đưa luồng nào qua Spine 2. Tải ở đó là **tải nền tạo riêng cho phép thử**: khung Ethernet 15 Mbit/s phát ra cổng `leaf1-eth3`, Spine 2 không chuyển tiếp khung nào. Bộ đếm và HTB là thật. Tải nền cũng làm lượt này chậm hơn bình thường, nên không dùng P95 của nó.
- Demo NetLab do **Claude Code thao tác theo yêu cầu của TV1**, nhãn người thao tác ghi "TV1". Lần demo dùng token thử tạo riêng, đã hủy; token của nhóm không bị đụng tới. TV4 vẫn cần tự chạy lại.

**PCAP TCP/8000.** Bắt ở cổng hướng về leaf1, network namespace `root`, cả hai chiều, bộ lọc `tcp port 8000`, 96 byte đầu mỗi gói, tối đa 2500 gói.

| Profile, lượt | Cổng | Client thấy được | Gói | SHA-256 |
|---|---|---|---:|---|
| A `89dd804e…` | `spine1-eth1` | c1 và c2 | 2500 | `60b1220e…` |
| A `89dd804e…` | `spine2-eth1` | không có | 0 | `e6e921a5…` |
| B `de0dd8ca…` | `spine1-eth1` | chỉ c1 | 2500 | `902eb50e…` |
| B `de0dd8ca…` | `spine2-eth1` | chỉ c2 | 2500 | `e6649036…` |

12 PCAP ICMP trong `verify-network` là minh chứng đường đi; bốn PCAP trên là minh chứng của chính tải ứng dụng.

## Chạy lại các bài QA

Chạy trong Ubuntu VM, ở thư mục clone, sau khi đã cài bản web. Không cần tệp nào ngoài repo. Script tự khởi động testbed hoặc chuyển về A; `--confirm-apply` là xác nhận của người vận hành. `--out` phải là thư mục chưa có.

| Bài | Thời gian | Lệnh |
|---|---|---|
| Mục 7 | 4–7 phút | `sudo python3 -B scripts/qa/qa07.py --out /var/tmp/qa07 --confirm-apply` |
| Mục 13 và 24 | 3 phút | `sudo python3 -B scripts/qa/qa13_24.py --out /var/tmp/qa13 --confirm-apply` |
| Vòng vận hành qua API | 2 phút | `sudo python3 -B scripts/qa/operator_cycle.py --out /var/tmp/operator --confirm-apply` |
| Tranh chấp bridge | 10 giây | Dừng testbed trước, rồi `sudo python3 -B scripts/qa/bridge_race.py` |

Đạt khi exit 0. Kết quả nằm trong `report.json` hoặc `operator-cycle.json`. Exit 1 nghĩa là có điều kiện không đạt, xem mục `checks`. Mục 7 còn exit 1 nếu VM quá bận làm một lượt gửi trễ ba lần liên tiếp; khi đó chạy lại với thư mục mới. Trên `85480c2` mục 7 đã [không đạt vì lý do này](../evidence/qa/2026-12-11/resume-85480c2/qa07-mac-qua-tai/report.json): Mac đang chạy thêm một máy ảo Windows, hết RAM và phải dùng bộ nhớ swap. **Trước khi đo hoặc demo, tắt các máy ảo và ứng dụng nặng khác.**

Ngày 11/12 cả bốn script chạy lại từ clone sạch của `e80c6fa` trên Ubuntu VM, đều exit 0: [mục 7](../evidence/qa/2026-12-11/qa07/report.json), [mục 13 và 24](../evidence/qa/2026-12-11/qa13/report.json), [vòng vận hành](../evidence/qa/2026-12-11/operator/operator-cycle.json), [tranh chấp bridge](../evidence/qa/2026-12-11/bridge_race.log). Trong lúc chạy, helper cũ trên VM được giấu đi để chắc script không còn cần nó.

## Đối chiếu rubric

| Mã | Minh chứng | Còn lại |
|---|---|---|
| E01, E02 | [verify-network](../evidence/qa/2026-12-10/verify-network/): 10 node, HTB 20 đầu, ping, PCAP và bộ đếm cho A/B ba lượt; PCAP TCP ở trên | TV4 kiểm tra |
| E03 | [summary.csv](../results/matrix-final/summary.csv), log yêu cầu trong gói dữ liệu gốc | TV4 kiểm tra |
| E04 | [metrics-spec.md](metrics-spec.md), [idle-ping.csv](../results/matrix-final/idle-ping.csv), bộ đếm trong gói dữ liệu gốc | TV1 kiểm tra |
| E05, E06 | [thresholds.md](thresholds.md), [test_detect.py](../tests/test_detect.py), [alerts.csv](../results/matrix-final/alerts.csv), mục 13 ở trên | TV3 xác nhận luật v3, TV4 kiểm tra |
| E07 | [operator-cycle.json](../evidence/qa/2026-12-10/operator-cycle.json), [edge](../evidence/qa/2026-12-10/edge/report.json), [rollback](../evidence/qa/2026-12-10/rollback/report.json), mục 20 ở trên | TV4 kiểm tra |
| E08 | [report.md](../results/matrix-final/report.md), [pairs.csv](../results/matrix-final/pairs.csv) | TV1 kiểm tra |
| E09 | [Cài và chạy từ clone sạch trên Ubuntu x86_64 của GitHub](../evidence/qa/2026-12-12/hosted-ubuntu/) | [Xác nhận theo thành viên nhận bàn giao](https://github.com/Linhlss/Nhom18_HTMMT/issues/7) |
| E10 | Bảng, biểu đồ và [nhật ký AI](ai-prompts-verification-log.md) | TV4 viết báo cáo |

## Lệnh đã chạy

Các dòng ghi ngày 11/12 chạy trên `e80c6fa` hoặc `85480c2`, các dòng Ubuntu VM khác chạy trên `acdaaa4`. Các kết quả mới hơn nằm ở phần đối chiếu ngày 12/12 phía trên.

| Kiểm tra | Nơi chạy | Kết quả |
|---|---|---|
| `python -m unittest discover -s tests` | macOS và [Ubuntu VM, 11/12](../evidence/qa/2026-12-11/resume-85480c2/unittest.log), `85480c2` | 192 đạt, exit 0 |
| `python workload/test_concurrency.py` | macOS và Ubuntu VM | 5 đạt, exit 0 |
| `node --test tests/test_ui*.js` | macOS | 20 đạt |
| `scripts/verify-network.py` | Ubuntu VM | exit 0 |
| `scripts/verify-web-edge-cases.py`, `verify-web-rollback.py` | Ubuntu VM | exit 0 |
| Vòng vận hành đầy đủ qua API | Ubuntu VM | [exit 0](../evidence/qa/2026-12-10/log-demo.txt) |
| Bridge bị thay ngay trước lúc xóa, trên Open vSwitch thật | Ubuntu VM | [5/5 ca](../evidence/qa/2026-12-10/log-bridge-race.txt) |
| Xóa, rồi sửa tệp Compare của một ma trận thật, sau đó `--resume` | [Ubuntu VM, 11/12](../evidence/qa/2026-12-11/compare-repair.log) | exit 0, tệp được hỏi lại, bước tổng hợp đạt |
| Làm mất hoặc sửa tệp gốc của một lượt, sau đó `--resume` | [Ubuntu VM, 11/12](../evidence/qa/2026-12-11/resume-85480c2/damaged-files.log), `85480c2` | 7/7 ca đúng: tệp Compare được lấy lại, tệp khác thì báo chưa đạt |
| Tắt VM đột ngột rồi khởi động lại testbed | Ubuntu VM | [đạt, Verify 8/8](../evidence/qa/2026-12-10/log-reset3.txt) |

Codex review lại: [bản `81eac4f`, REQUEST CHANGES](../evidence/qa/2026-12-10/codex-re-review-81eac4f.md). Bảy phát hiện đã sửa, xem mô tả PR #21.

## Chưa xác minh

- Xác nhận E09 từ máy thuộc thành viên nhận bàn giao. [Issue #7](https://github.com/Linhlss/Nhom18_HTMMT/issues/7)
- Xác nhận của thành viên khi nghiệm thu và báo cáo do nhóm hoàn thiện. Lượt demo kỹ thuật ngày 12/12 ghi rõ Codex thao tác.
