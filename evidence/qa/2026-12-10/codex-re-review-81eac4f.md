## Re-review PR #21 tại `81eac4f`

Tôi đối chiếu PR với nhánh gốc `caea7af`, tập trung vào thay đổi từ bản đã review `d90dded`. Hai lỗi mức **BLOCKER** vẫn tái hiện được bằng test cục bộ. Gói số liệu chính thức tái tạo đúng từ raw, và hai cặp ghép sai dưới đây chỉ xuất hiện trên bản sao dùng để kiểm thử.

### Bốn góp ý cũ

| Góp ý | Trạng thái | Kết quả kiểm chứng |
|---|---|---|
| Dọn bridge có dấu sở hữu | **CHƯA ĐỦ** | Qua sáu ca giả lập, bridge ổn định chỉ bị dọn khi có dấu và các interface đã mất. Lệnh xóa vẫn dùng tên sau khi kiểm tra, nên có thể tác động lên bridge thay thế. |
| Cặp A/B, `--resume` và mã thoát | **CHƯA ĐỦ** | Runner trả `1` khi Compare từ chối. Summarizer trả `2` và chỉ xuất chẩn đoán khi cặp trong kế hoạch bị từ chối, thiếu hoặc sai ID. Vẫn có đường xuất cặp chưa được Compare với mã `0`, và `--resume` có thể làm mất trạng thái đã lưu. |
| Lý do lượt gửi trễ | **ĐÃ SỬA** | Giả lập một lần `sendall` chậm làm yêu cầu kế tiếp trễ 166 ms. Runner ghi ngưỡng 100 ms và `cause not determined`, kèm số đo heartbeat nếu có. Quy tắc áp như nhau cho A/B. Tài liệu QA vẫn cần sửa cách diễn giải. |
| Luật v2, cửa sổ, chiều và tín hiệu | **CHƯA ĐỦ** | Đã có ngưỡng utilization liên tiếp, tín hiệu xác nhận và trạng thái thiếu dữ liệu. Test vẫn tái hiện goodput `tx` bị suy ra từ phản hồi chiều ngược, và drop của đầu đối diện bị gán sai cửa sổ. |

### Phát hiện

1. **BLOCKER — Kiểm tra sở hữu và xóa bridge tách rời.** `remove_dead_bridges()` đọc dấu phiên rồi gọi `del-br` theo tên. Khi giả lập một lab khác thay bridge cùng tên sau bước kiểm tra, lệnh xóa tác động lên bridge mới không có dấu. Chỉ được xóa đúng bản ghi đã xác minh quyền sở hữu. Đề xuất giữ UUID của bridge và ràng buộc UUID cùng dấu phiên trong giao dịch xóa OVSDB, hủy giao dịch nếu trạng thái đã đổi. **Đã tái hiện bằng mock**, chưa chạy trên OVS thật. [topology/runtime.py:63](topology/runtime.py:63)

2. **BLOCKER — Cặp được kiểm tra khác cặp được công bố.** Bước kiểm tra ghép theo tên ô, còn bước sinh CSV ghép lại theo `flows`, `repeat` và `profile` trên các lượt được đánh dấu hợp lệ. Chỉ đổi trường `repeat` của `r1-A-f8` và `r2-A-f8` trong manifest bản sao, giữ nguyên raw và Compare, script vẫn thoát `0` và xuất hai cặp chéo chưa từng được API chấp nhận. Bỏ hai ô khỏi `plan` nhưng giữ lượt và đánh dấu cặp tương ứng `invalid` cũng cho mã `0`. Đề xuất xác thực các trường của lượt với đúng ô trong kế hoạch, từ chối lượt ngoài kế hoạch và truyền trực tiếp danh sách cặp đã kiểm chứng sang bước xuất báo cáo. **Đã chạy CLI trên bản sao.** [analysis/summarize_matrix.py:139](analysis/summarize_matrix.py:139) · [analysis/summarize_matrix.py:176](analysis/summarize_matrix.py:176) · [analysis/summarize_matrix.py:345](analysis/summarize_matrix.py:345)

3. **MAJOR — `--resume` làm mất thông tin phục hồi.** Khi POST lại gặp lỗi tạm thời và chưa biết server đã nhận job hay chưa, runner lưu `pending=null`, mất khóa idempotency để tiếp tục đúng job. Trong ca thứ hai, resume trên phiên mạng khác bị từ chối nhưng manifest đã mất cả 12 cặp `ready` và vẫn ghi `complete=true`. Đề xuất giữ `pending` qua lỗi chưa rõ kết quả, kiểm tra boot/session/release trước khi sửa manifest, và giữ các cặp `ready` cho đến khi có kết quả thay thế. **Đã tái hiện cả hai ca bằng mock.** [scripts/run-matrix.py:266](scripts/run-matrix.py:266) · [scripts/run-matrix.py:337](scripts/run-matrix.py:337)

4. **MAJOR — HTTP `503 storage_unavailable` làm đo lại hai lượt hợp lệ.** Runner chỉ nhận diện mã lỗi `dependency_unavailable` là tạm thời. Giả lập `503 storage_unavailable` từ Compare, cặp bị ghi `invalid` và resume tăng từ 4 lên 6 lượt dù lỗi chỉ ở bước đọc dữ liệu. Đề xuất giữ mã HTTP, phân loại `503` là lỗi có thể thử lại và chỉ mở lại hai ô khi Compare xác nhận dữ liệu không tương thích. **Đã tái hiện bằng mock.** [scripts/run-matrix.py:324](scripts/run-matrix.py:324) · [backend/web/api.py:147](backend/web/api.py:147)

5. **MAJOR — Tín hiệu v2 có thể xác nhận nghẽn sai chiều và sai cửa sổ.** Với cả `tx` và `rx`, bộ đếm hoàn tất dựa trên thời điểm client nhận phản hồi. Trong test, server nhận đủ 20 request trong cửa sổ 3 giây, phản hồi đến sau cửa sổ, và luật kết luận nghẽn `tx` với goodput bằng 0. P50 cũng tính cả các phản hồi đến sau cửa sổ. Đề xuất dùng mốc nhận request phía server cho `tx`, mốc nhận phản hồi phía client cho `rx`, quy định rõ mốc dùng cho P50 và trả `insufficient_data` khi thiếu tín hiệu cùng chiều. **Đã tái hiện bằng dữ liệu giả lập.** [measurement/detect.py:54](measurement/detect.py:54) · [measurement/detect.py:74](measurement/detect.py:74)

6. **MAJOR — Drop `rx` của đầu đối diện thiếu kiểm tra thời gian và reset.** Trên `c1-gw`, test gán 55 drop từ mẫu phía `gw` ở giây 4–5 vào cửa sổ phía `c1` ở giây 2–3. Test khác đổi `ifindex` phía `gw` nhưng vẫn xuất delta 53. Đề xuất đối chiếu mốc monotonic, độ lệch cho phép và `ifindex` của đầu phát trước khi cộng drop, trả giá trị thiếu nếu không xác minh được. **Đã tái hiện bằng snapshot giả lập.** [measurement/link_monitor.py:183](measurement/link_monitor.py:183)

7. **MINOR — Tài liệu QA quy nguyên nhân và chiều thiên lệch quá mức dữ liệu.** Lượt A bị loại vì telemetry báo `EAGAIN`, đồng thời có send lag 113,95 ms. Lượt B bị loại vì send lag 157,89 ms, heartbeat trễ 177,75 ms. Dữ liệu xác nhận hai lượt được chạy lại. Nguyên nhân VM khựng và chiều thiên lệch chung chưa được xác lập. Đề xuất ghi đúng lý do từng lượt và mô tả “vượt nhiễu đo” cụ thể là vượt biên quan sát của đối chứng 1 luồng. **Đã đối chiếu raw và bảng kết quả.** [docs/qa-handoff.md:44](docs/qa-handoff.md:44) · [results/matrix-final/attempts.csv:21](results/matrix-final/attempts.csv:21)

### Đối chiếu số liệu chính thức

Checksum gói nén và **916 tệp** khớp. Tôi giải nén vào thư mục tạm và chạy `analysis/summarize_matrix.py` bằng Python hệ thống, exit `0`. Cả 7 CSV, `report.md` và 3 PNG khớp từng byte. Ba PDF chỉ khác trường `CreationDate`. Tôi tính lại P95 và goodput từ **13.500 request sau warm-up**, dựng lại cửa sổ counter và kiểm tra **24/26 lượt hợp lệ, 12/12 cặp Compare đạt**. [Báo cáo tái tạo](chỉ có trên máy chạy review) · [Log đối chiếu raw](chỉ có trên máy chạy review)

- **RQ1:** A tăng từ 31,4 lên 176,1 ms trung bình và từ 34,7 lên 208,0 ms P95. Goodput khớp tải đưa vào theo cách tính của bài đo, tối đa 20,97 Mbit/s. Spine 1 tăng từ 10,5% lên 85,9%.
- **RQ2:** Chỉ ba lượt A/8 luồng có cảnh báo nghi nghẽn, ở hai link Spine 1 theo chiều `rx`. Cả 12 đoạn cảnh báo vẫn vượt ngưỡng P50 khi chỉ lấy request có cả mốc gửi và nhận nằm trong đoạn. Drop toàn lượt trên `spine1-leaf2` là 138, 158 và 150 gói, trung bình 148,7.
- **RQ3:** B giảm P95 **38,4%, 44,1% và 51,7%** ở 2, 4 và 8 luồng. Cả ba lần lặp ở mỗi mức đều cùng chiều. Ở 1 luồng, chênh lệch độ trễ đổi dấu giữa các lần lặp. Goodput giữ nguyên.

**Chưa cần đo lại toàn bộ để sử dụng kết quả của `43d78dc`.** Hai ô bị loại đã được chạy lại trên cùng boot/session, và 12 cặp được giữ đều vượt kiểm tra khi đọc lại raw. Có thể sửa khâu ghép và tính lại RQ2 từ dữ liệu đã lưu. Nếu bàn giao số liệu mang SHA `81eac4f`, cần đo trên SHA đó. Gói hiện tại ghi `43d78dc`, trước thay đổi hàng chờ `networkctl` liên quan đến lỗi telemetry `EAGAIN`.

**Môi trường và bàn giao.** Trên macOS ARM64, bộ 52 test trọng tâm và các test tái hiện tạm đều exit `0`. Full suite chạy 173 test, exit `1` với 7 lỗi mở socket và 2 skip. Test concurrency và Node cũng exit `1` do sandbox chặn loopback. Yêu cầu cấp quyền chạy lại không thành công. Chưa xác minh trên Ubuntu VM việc tạo/dọn bridge thật, Apply/rollback, hàng chờ mới và luồng NetLab. Cây làm việc sạch. Bàn giao các lỗi mã cho TV1–TV3 và các bước kiểm chứng VM cho TV4. [Log test trọng tâm](chỉ có trên máy chạy review) · [Log test toàn bộ](chỉ có trên máy chạy review)

REQUEST CHANGES