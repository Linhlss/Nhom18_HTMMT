# Sáu mục kỹ thuật cần Claude hoàn tất trước khi bàn giao TV4

Thực hiện trên nhánh `claude/fix-overload-restart-security`, PR #21. Phạm vi lần này gồm đúng **7, 13, 20, 23, 24 và 25** trong [checklist kỹ thuật](claude-final-technical-handoff.md). Claude Code triển khai và lưu minh chứng. Codex review độc lập, TV4 nghiệm thu và TV1 quyết định merge. [PR #21](https://github.com/Linhlss/Nhom18_HTMMT/pull/21)

## Phần trước đã được xác minh lại

| Hạng mục | Kết quả đối chiếu ngày 10/12/2026 |
|---|---|
| Mã đã kiểm tra | PR #21 và checkout khớp `81eac4fdc7f60d7cd642507e2e68c02f6e1b2e69`. Chạy lại 173 bài Python, 5 bài concurrency và 20 bài frontend trên macOS, đều đạt. |
| Số liệu chính thức | **24/24 lượt A/B hợp lệ, 12/12 cặp Compare đạt**, 26 lượt kể cả hai lượt bị loại. Bản đo là `43d78dc`. Đã đối chiếu SHA-256 của 916 tệp trong gói raw và tái tạo tám tệp bảng/tóm tắt khớp bản đã đẩy. |
| Đối chiếu VM | Manifest trên VM và gói raw cùng SHA-256 `6bc79f7808d90bb6d6e5947f4d3a071324400adcc33bff50e577c99ec8c2151c`. VM đang cài `41f9919`. API ready HTTP 200, testbed ở B, `datapath_ok=true`, `active_commands=0` tại thời điểm kiểm tra. |
| Minh chứng sẵn có | Chu kỳ qua API đạt 13/13 bước. Chrome đã đọc được 10 liên kết thật, cảnh báo/khuyến nghị ở A và cặp Compare chính thức trên VM. Độ bao phủ của lần kiểm tra Chrome này là phần đọc dữ liệu và Compare. |

[Ma trận chính thức](../results/matrix-final/report.md) · [Cặp Compare](../results/matrix-final/pairs.csv) · [Gói raw và SHA-256](../results/raw/nhom18-matrix-final.tgz.sha256) · [Gói QA hiện tại](qa-handoff.md)

Khi hoàn tất sáu mục, Claude xác nhận lại phần trước trên commit bàn giao. Chạy những bài hồi quy liên quan, đối chiếu các bảng với gói raw đã công bố và ghi SHA của bản thực sự dùng cho từng kiểm tra VM. Các lượt thử mới dùng thư mục và nhãn riêng. Số liệu chính thức truy về bản đo `43d78dc`.

## Mục 7 — Kiểm tra ngắt và tiếp tục trên Ubuntu VM

1. Dùng bản cài chứa code cần bàn giao, giữ worker và testbed hoạt động. Khi testbed dành cho buổi kiểm thử đang rảnh, mở đợt thử nhỏ với `--flows 1,8 --repeats 1`, thư mục kết quả mới và xác nhận chuyển profile của operator.
2. Sau khi có ít nhất một ô hợp lệ, đợi ô tiếp theo đã được nhận và manifest ghi `pending`. Ngắt riêng tiến trình runner. Ghi run ID đã hoàn tất, thông tin job đang dở và trạng thái manifest trước khi ngắt.
3. Tiếp tục cùng thư mục với `--resume`, cùng cấu hình, boot, release và phiên testbed. So log trước/sau để xác nhận runner thu đúng job đang dở, giữ nguyên run ID ô đã xong và chỉ đo phần còn thiếu.
4. Lưu lệnh, SHA, boot/session, manifest trước/sau, exit code và kết quả. Đợt thử hoàn tất đủ **4 ô và 2 cặp Compare**. [Runner](../scripts/run-matrix.py) · [Test hồi quy hiện có](../tests/test_matrix.py)

## Mục 13 — Bổ sung minh chứng VM cho hai ca cảnh báo

- **Thiếu dữ liệu.** Tái hiện ca thiếu telemetry hoặc thiếu mẫu hỗ trợ trong phiên thử riêng. Ghi rõ nguồn thiếu và đầu ra thực. Khâu thu/đọc trả trạng thái thiếu dữ liệu phù hợp. Nếu detector có cửa sổ tải cao nhưng thiếu tín hiệu hỗ trợ, ghi `insufficient_data`. Không sinh khuyến nghị B cho ca này.
- **Spine 2 hết dư địa.** Kiểm tra tình huống A có cảnh báo nghi nghẽn trên Spine 1 trong khi Spine 2 chạm ngưỡng loại khuyến nghị của luật hiện hành. Ghi đúng link, chiều, cửa sổ, utilization của hai nhánh, capacity HTB và kết quả không đề xuất B. Một lượt ở B không có cảnh báo chưa kiểm chứng điều kiện này của A.
- Dùng dữ liệu thu được trên VM, ghi cách kích hoạt và khôi phục ca thử. Nếu một ca chỉ chạy được bằng fixture, ghi phạm vi `unit/integration fixture` và giữ phần VM ở trạng thái chưa xác minh. [Luật phát hiện](thresholds.md) · [Mã detector](../measurement/detect.py) · [Unit test](../tests/test_detect.py)

## Mục 20 — Demo đầy đủ trên NetLab

1. Mở NetLab theo hướng dẫn vận hành, kết nối tới Ubuntu VM và xác nhận testbed dành cho demo ở A. Chạy workload demo rồi ghi run ID A, trạng thái và cảnh báo/khuyến nghị.
2. Chọn **Bỏ qua** với đề xuất chuyển B. Ghi profile A và kết quả đối chiếu trước/sau từ màn hình hoặc audit log.
3. Khi workload đã kết thúc, operator xác nhận **Áp dụng B**. Chạy **Verify** và ghi profile B, kết quả Verify, rồi chạy lại cùng bản ghi cấu hình. Ghi run ID B.
4. Mở **So sánh** đúng hai run ID demo và lưu ảnh hoặc clip của vòng thao tác. Khi trình bày số liệu chính thức, dùng đúng cặp 8 luồng, lần lặp 1 trong `pairs.csv`. Run A là `5f41fe29cde34b7cbe303952c54ba32d` và B là `3da23af81bf94326a2e667cae4e16c80`. Ghim hai ID này trong kịch bản vì bộ chọn Compare thông thường còn hiển thị các lượt đã bị loại khỏi ma trận.
5. Lưu kết quả màn hình với cấu hình, profile, run ID và trạng thái Compare. [Kịch bản demo](demo-script.md) · [Hướng dẫn chạy NetLab](netlab-handoff.md) · [Chu kỳ API hiện có](../evidence/qa/2026-12-10/operator-cycle.json)

## Mục 23 — Sửa cách ghi lý do loại lượt

Cập nhật phần giới hạn của gói QA theo manifest. Lượt `r3-A-f8`, job `e4ba6f6dd6604882a36089be6fd6d81e`, bị loại vì telemetry không khả dụng với `EAGAIN`. Lượt `r3-B-f8`, job `c410632a972c4b95876de11ac2df1e0d`, bị loại vì gửi trễ **157,9 ms**, vượt ngưỡng **100 ms**. Giữ kết luận nguyên nhân ở mức minh chứng cho phép và giữ nguyên hai log gốc. [Đoạn cần cập nhật](qa-handoff.md#L50) · [Lý do trong attempts.csv](../results/matrix-final/attempts.csv)

## Mục 24 — Gom chỉ mục minh chứng và capture TCP/8000

- Trong hai lượt demo hoặc hai lượt thử A/B được ghi riêng, thu PCAP **TCP/8000 của workload Mininet** ở đúng interface gắn với Spine 1 và Spine 2. Ghi profile, run ID, interface, namespace, hướng gói, thời gian, bộ lọc và lệnh thực tế. Mở lại PCAP để xác nhận có gói TCP/8000 đúng client/server và đường đi tương ứng.
- Gắn PCAP, checksum, log, clip/ảnh, hai run ID và SHA trong chỉ mục QA. Ghi rõ 12 PCAP ICMP hiện có là minh chứng đường đi và các PCAP TCP mới là minh chứng workload. Giữ thông tin truy cập ngoài log và ảnh.
- Chỉ mục phải giúp TV4 đi từ một mục nghiệm thu tới đúng commit, lệnh, exit code và tệp minh chứng. [Gói QA](qa-handoff.md) · [Kết quả kiểm tra mạng hiện có](../evidence/qa/2026-12-10/verify-network/result.json)

## Mục 25 — Hoàn tất đối chiếu trên PR #21

Cập nhật PR bằng sáu dòng tương ứng **7, 13, 20, 23, 24, 25**, mỗi dòng có commit, lệnh/exit code đã chạy, đường dẫn bằng chứng và trạng thái còn chờ nếu có. Thêm đoạn xác nhận phần trước với số lượt/cặp, checksum và test thực đã kiểm tra lại. Ghi lại phần dùng AI và xác minh trong [AI Prompts & Verification Log](ai-prompts-verification-log.md). Đẩy thay đổi và minh chứng lên nhánh của PR #21, chuyển cho Codex review và TV4 kiểm chứng. TV1 duyệt merge sau nghiệm thu.

## Prompt giao cho Claude Code

> Bạn tiếp tục làm implementer trên PR #21. Thực hiện đúng các mục 7, 13, 20, 23, 24 và 25 trong `docs/claude-qa-closeout.md`, kiểm chứng lại các phần trước đã nêu và đẩy commit kèm minh chứng lên cùng nhánh để TV4 kiểm tra độc lập.
