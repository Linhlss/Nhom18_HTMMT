# Bàn giao hoàn thiện kỹ thuật NetLab cho Claude Code

Claude Code tiếp tục vai trò **implementer của PR #21** cho các phần kỹ thuật TV1, TV2, TV3 và chuẩn bị gói QA cho TV4. TV4 kiểm chứng độc lập sau bàn giao. TV1 duyệt và merge theo quy trình nhóm. Phần viết báo cáo môn học, biên tập LaTeX/PDF và làm slide do nhóm giữ lại. [PR #21](https://github.com/Linhlss/Nhom18_HTMMT/pull/21)

## Bắt đầu từ đâu

- Nhánh triển khai là `claude/fix-overload-restart-security`. Bản đã được review độc lập là `d90ddedd89ee946f40f010ebce4c71d57c4ddc13`. Khi bắt đầu, kiểm tra HEAD mới nhất của PR và đối chiếu từng mục dưới đây với mã, test và minh chứng đã có.
- Tại thời điểm review, 146 kiểm thử Python đạt trên cả macOS và Ubuntu, 20 kiểm thử frontend đạt trên macOS. VM trả `datapath_ok=true` ở B trên bản cài từ cây làm việc. Diễn tập có một đợt 8/8 ô và một đợt 4/4 ô sau 6 lần thử. Hai lượt bị loại trong đợt sau đều là A ở 8 luồng, do gửi trễ 227 ms và 105 ms. Ma trận chính thức 24 lượt còn phải thực hiện.
- Đọc [quy tắc repo](../AGENTS.md), [vai trò implementer](../CLAUDE.md), [kế hoạch đo](experiment-plan.md), [đặc tả workload](workload-spec.md), [đặc tả đo](metrics-spec.md) và [rubric E01–E10](scope-rubric.md). Dùng lại runner, collector, API, dashboard và chứng cứ đã có. Các mục dưới đây là việc cần triển khai hoặc xác minh, chưa phải trạng thái nghiệm thu.

Thứ tự thực hiện **chốt hợp đồng TV1 → sửa các lỗi trong PR và chốt luật TV3 → review lại và cài đúng SHA → chạy thử A/B → đo 24 lượt → xuất kết quả và gói QA**. Có thể xử lý runner, detector và UI song song khi dùng chung hợp đồng dữ liệu.

## 1. TV1 — Chốt hạ tầng an toàn và hợp đồng bàn giao

- [ ] **BLOCKER, dọn bridge OVS.** Bổ sung bằng chứng sở hữu rõ ràng khi tạo bridge, rồi kiểm tra quyền sở hữu và tình trạng interface trước khi dọn phần còn sót. Nếu bridge cũ chưa có dấu sở hữu hoặc tình trạng chưa xác định được, dừng với thông báo đủ để operator kiểm tra. Giữ guard khóa phiên và chỉ tác động các bridge của testbed do nhóm sở hữu. Test hồi quy với bridge cũ có dấu sở hữu, bridge còn interface hoạt động và bridge rỗng của lab khác trùng tên/DPID. Test giả lập ở bản review đã tái hiện trường hợp cuối vẫn bị chọn xóa. [Hàm dọn bridge](../topology/runtime.py#L33-L60)
- [ ] Đối chiếu [Issue #5](https://github.com/Linhlss/Nhom18_HTMMT/issues/5) với [handoff mạng](network-handoff.md) và [mô hình topology](../topology/model.py). Chốt tài liệu hợp đồng cho 10 liên kết gồm hai đầu interface, namespace, dung lượng HTB theo chiều, OpenFlow A/B và hợp đồng `status/exec/verify/apply`. Giữ tương thích với API và công cụ đọc của TV2/TV3. B chia luồng tĩnh theo subnet client.
- [ ] Đối chiếu [Issue #6](https://github.com/Linhlss/Nhom18_HTMMT/issues/6) và N18-041. Dùng lại `scripts/verify-network.py` và các smoke check cho gói cài sạch. Có đường chạy unit/static, đường chạy Ubuntu VM, preflight, mã thoát và log có SHA, phiên bản môi trường. Với VM rảnh của nhóm, kiểm tra 10 node/10 link, Verify 8 hướng ping, luật OpenFlow và HTB. Kiểm tra ca Open vSwitch mất luật/HTB, chặn Run/Apply, hiển thị lỗi và khôi phục có chủ đích. Thử lỗi phá trạng thái chỉ trên phiên testbed riêng đã xác nhận quyền sở hữu.
- [ ] Đóng gói hướng dẫn clone và Verify cho TV2/TV3. Với [Issue #7](https://github.com/Linhlss/Nhom18_HTMMT/issues/7) và N18-045, lấy minh chứng chạy thật từ máy thành viên nhận bàn giao, ghi người chạy, OS/kiến trúc, commit, lệnh, exit code và raw log. Lượt trên VM TV1 là minh chứng tích hợp riêng. Với [Issue #8](https://github.com/Linhlss/Nhom18_HTMMT/issues/8), đối chiếu pilot có sẵn rồi bổ sung cặp thử trên bản cài đã chốt ở bước 4.

## 2. TV2 và TV3 — Chặn công bố cặp A/B sai

N18-022, N18-035 và N18-038. TV2 phụ trách runner và trạng thái lượt. TV3 phụ trách hợp đồng Compare và các bảng tổng hợp. [Issue #9](https://github.com/Linhlss/Nhom18_HTMMT/issues/9) · [Issue #10](https://github.com/Linhlss/Nhom18_HTMMT/issues/10)

- [ ] **BLOCKER, điều kiện thành công của ma trận.** Trong test giả lập ở bản review, API từ chối 2 cặp vì sai điều kiện ghép nhưng runner vẫn báo 4/4 và exit `0`. Script tổng hợp cũng exit `0` và sinh bảng so sánh cho cả hai cặp. Sửa runner để lưu hai run ID, trạng thái/lý do Compare và cặp còn thiếu vào manifest. Chỉ báo thành công khi đủ ô và mọi cặp trong kế hoạch có Compare `ready`, xác minh được provenance của đúng hai lượt. Từ chối công bố kết quả chính thức khi Compare thiếu, `invalid` hoặc `unavailable`. [Runner Compare](../scripts/run-matrix.py#L240-L249) · [Script tổng hợp](../analysis/summarize_matrix.py#L233-L264)
- [ ] Để script tổng hợp kiểm tra lại kết quả Compare và hai run ID theo từng mức tải, lần lặp và profile, đồng thời giữ đối chiếu hash/CSV hiện có. Cặp cần cùng config record, workload hash, endpoint/flow, tải gửi thực trong dung sai đã công bố, đủ cửa sổ và số mẫu, cùng boot/session và shaping. Test cặp hợp lệ, khác hash/tải, sai run ID, sai boot/session, Compare 409/503 và thiếu snapshot. Bảng có thể lưu chẩn đoán riêng cho lượt sai, với mã thoát và lý do rõ ràng.
- [ ] Kiểm chứng `--resume` khi bị mất SSH hoặc ngắt runner. Khôi phục đúng job đang dở, giữ mọi lần thử và tránh chạy trùng ô đã có dữ liệu hợp lệ. Nếu boot/session/release đổi thì dùng thư mục ma trận mới. Nếu cặp bị từ chối, xác định dữ liệu cần đo lại trong đúng phiên và giữ lịch sử lần thử.
- [ ] **MAJOR, lý do lượt gửi trễ.** Ghi điều quan sát được là `send_lag_ms` vượt ngưỡng. Test giả lập với một lần ghi socket chậm làm yêu cầu sau trễ khoảng 166 ms và bị gắn nhãn VM khựng. Chỉ quy nguyên nhân cho VM khi có tín hiệu độc lập. Chốt ngưỡng và tiêu chí loại trước khi đo. Áp cùng một tiêu chí cho A/B, lưu thống kê số lần loại theo profile/mức tải và giải thích ảnh hưởng tiềm tàng lên kết luận. [Lịch gửi client](../workload/client.py#L109-L127) · [Kiểm tra gửi trễ](../scripts/run-matrix.py#L51-L65)
- [ ] Xác minh ca quá tải/hủy/lỗi giữ được raw sẵn có và báo đúng trạng thái. Lượt quá tải có cửa sổ hợp lệ vẫn có thể cung cấp telemetry chẩn đoán và khuyến nghị có cờ `load_sustained=false`. Compare loại các lượt này theo hợp đồng.

## 3. TV3 — Hoàn thiện luật phát hiện và đối chiếu telemetry

N18-007, N18-011, N18-015, N18-019, N18-023, N18-027 và N18-031. Tận dụng collector, đường dẫn NetLab và nguồn số đo đang có. [Issue #10](https://github.com/Linhlss/Nhom18_HTMMT/issues/10)

- [ ] **MAJOR, luật đa tín hiệu và cửa sổ.** Phiên bản đang review kích hoạt cảnh báo bằng utilization ≥80% trong 3 cửa sổ liên tiếp. Goodput và thời gian phản hồi mới là dữ liệu đính kèm. Trong test giả lập, 55 gói rơi trước cửa sổ cảnh báo vẫn được cộng vào bằng chứng của cảnh báo. Căn cùng link, chiều, run và mốc cửa sổ cho utilization, throughput/goodput và RTT hoặc app response. Lấy xu hướng throughput so với tải đưa vào và thời gian phản hồi so với baseline làm phần xác nhận nghẽn theo N18-023. Giữ số liệu tổng lượt ở trường có phạm vi rõ. Khi thiếu chuỗi hoặc mẫu không đủ, trả trạng thái chưa đủ dữ liệu. [Detector và bằng chứng](../measurement/tv3_provider.py#L24-L69)
- [ ] Dùng pilot tải thấp và gần bão hòa để chọn, giải thích và khóa ngưỡng trước ma trận. Cập nhật [thresholds.md](thresholds.md) với phiên bản luật, đơn vị, chiều đo, điều kiện đủ mẫu và nguồn baseline. Ghi rõ ICMP RTT lúc rảnh, thời gian phản hồi ứng dụng và goodput tải giả lập trong các trường riêng.
- [ ] Đối chiếu bộ đếm của 10 link, hai chiều, HTB ở 20 đầu interface và dấu thời gian monotonic. Kiểm tra ca thiếu mẫu/reset counter và gói rơi ở hàng đợi theo đúng chiều. Xuất link, chiều, cửa sổ, tiêu chí, giá trị, trạng thái và tham chiếu raw trong cảnh báo.
- [ ] Kiểm tra bốn ca bằng unit test và minh chứng phù hợp trên VM. Tải thấp không báo, nghẽn chỉ đúng link/chiều, thiếu dữ liệu giữ trạng thái chưa đủ, đường còn lại hết dung lượng thì không đề xuất chuyển. Khuyến nghị B có lý do định lượng khi A đang tải cao, hai client hoạt động và Spine 2 còn dư. Operator vẫn thực hiện Ignore hoặc xác nhận Apply.

## 4. TV2 và TV3 — Cài đúng SHA, kiểm thử và chốt thông số

- [ ] Sửa các mục review trên nhánh PR #21, ghi commit tương ứng trong PR và yêu cầu Codex re-review. Trên code đã commit, chạy bộ test hiện có và test hồi quy mới. Ghi lệnh, kết quả và exit code thực tế. [Hướng dẫn backend](web-backend-guide.md)
- [ ] Trên Ubuntu 24.04 VM dành cho nhóm, kiểm tra API/worker/OVS, đồng hồ, đĩa trống, job đang chạy và phiên testbed. Nâng release khi đã xác định phiên thuộc nhóm và các job đã kết thúc. Cài từ checkout sạch của commit đã chốt theo hướng dẫn backend. Đối chiếu `/opt/nhom18/current/RELEASE_SHA`, health/ready, `datapath_ok`, Verify mạng và log. Chạy unit/integration trên VM với đúng commit. Kết quả từ bản cài cây làm việc là dữ liệu diễn tập.
- [ ] Từ bản cài đó, chạy A/B ở **1 và 8 luồng, một lần lặp**. Dùng `scripts/run-matrix.py --flows 1,8 --repeats 1` với thư mục kết quả mới và xác nhận của operator cho chuyển A/B. Mức 1 luồng dùng c1 qua Spine 1 ở cả A và B. Mức 8 luồng dùng cả c1/c2, A qua Spine 1 và B có c1 qua Spine 1, c2 qua Spine 2. Lấy delta OpenFlow và raw HTB/counter, kiểm tra đủ 4 ô và 2 cặp Compare đạt, đầu ra rule/khuyến nghị đúng điều kiện quan sát được.
- [ ] Chốt SHA, config và luật trước khi đo. Theo [cấu hình gốc](../workload/configs/matrix-base.json), giữ 5 yêu cầu/s mỗi luồng, request 1.024 B, response 65.536 B, xử lý giả lập 5 ms, warm-up 10 s, đo 30 s, timeout 5 s và seed 42. Nếu có căn cứ từ pilot để đổi, ghi rõ lý do, cập nhật kế hoạch và chạy lại kiểm thử liên quan trước khi khóa thông số.

Lệnh kiểm tra cho Claude, chạy tại repo với Python đã cài dependency. Đây là lệnh cần thực hiện khi triển khai.

```bash
python -m unittest discover -s tests -v
python workload/test_concurrency.py
node --test tests/test_ui*.js
```

## 5. TV2 — Đo ma trận chính thức và đóng gói demo

- [ ] Chạy **A/B × 1/2/4/8 luồng × 3 lần lặp**, đủ **24 lượt hợp lệ và 12 cặp Compare đạt** trên một release, một VM boot và cùng phiên testbed. Giữ thứ tự trong [kế hoạch đo](experiment-plan.md), Verify và đo idle ping trước mỗi nhóm profile. Đo khi VM đủ tài nguyên, ổn định giờ và tránh gián đoạn.
- [ ] Chỉ nhận từng lượt khi job thành công, giữ tải, đủ cửa sổ và số mẫu, 10 link có số đo hợp lệ và đường qua spine khớp profile. Lưu raw cho lượt đạt, lỗi, bị loại và hủy. `manifest.json` ghi mức tải, lần lặp, profile, run ID, config/hash, release, boot/session, lý do loại và tham chiếu Compare. Một đợt diễn tập hoặc tập hợp số từ nhiều phiên chỉ dùng để chẩn đoán.
- [ ] Kiểm tra NetLab thật theo N18-026, N18-030, N18-034, N18-042 và N18-046. Mở qua [hướng dẫn NetLab](netlab-handoff.md) và `scripts/serve-ui.py`. Demo Run A → link metrics → Detect/Recommend → thử Ignore giữ A → xác nhận Apply B khi rảnh → Verify → Run B → Compare. Kiểm tra UI khóa Apply khi có workload, báo dữ liệu thiếu và tải lại kết nối đúng run/profile/session. Lưu thứ tự thao tác, hai run ID demo, ảnh hoặc clip và lệnh vận hành.

Ví dụ lệnh đo trong VM sau khi qua bước 4 và operator đã đồng ý việc chuyển profile. Dùng unit và thư mục mới cho mỗi đợt chính thức.

```bash
sudo systemd-run --unit=nhom18-matrix-final --collect \
  /usr/bin/python3 /opt/nhom18/current/scripts/run-matrix.py \
  --out /var/tmp/nhom18-matrix-final --label matrix-final --confirm-apply
journalctl -fu nhom18-matrix-final -o cat
```

## 6. TV3 — Xuất kết quả thật, biểu đồ và kết luận kỹ thuật

N18-039, N18-043, N18-047. Chạy `analysis/summarize_matrix.py` trên thư mục raw chính thức, trong môi trường có Matplotlib để xuất hình.

- [ ] Kiểm tra checksum và đối chiếu số mẫu, P50/P95/P99 theo nearest-rank từ request gốc sau warm-up, goodput, link utilization, drop và provenance. Với từng mức tải/profile, xuất n, mean, độ lệch chuẩn mẫu, min/max. Với mỗi mức tải, ghi 3 cặp và delta B so với A, kèm độ dao động và lý do nếu dữ liệu chưa đủ để kết luận.
- [ ] Xuất `summary.csv`, `aggregate.csv`, `comparison.csv`, dữ liệu idle ping, biểu đồ và tệp tổng hợp kỹ thuật do script sinh. RQ1 mô tả hiệu năng thay đổi theo tải. RQ2 đối chiếu link/chiều/cửa sổ nghi nghẽn với counter, ca thấp và ca gần bão hòa. RQ3 so A/B trên các cặp đủ điều kiện, nêu trường hợp B không tốt hơn hoặc chênh lệch nằm trong độ nhiễu nếu thấy trong dữ liệu. Mỗi số liệu chính có run ID/cặp và đường dẫn raw.
- [ ] Bàn giao giới hạn phép đo, lần thử bị loại, phiên bản luật, môi trường và cách tái tạo bảng. Dùng phép đo này làm gói kết quả kỹ thuật để TV4 biên tập báo cáo sau.

## 7. QA kỹ thuật và bàn giao TV4

Claude chuẩn bị script, kịch bản và log kỹ thuật theo [Issue #11](https://github.com/Linhlss/Nhom18_HTMMT/issues/11). TV4 kiểm chứng thực tế sau khi nhận đủ gói. Với các ca có tác động đến testbed, dùng phiên riêng đã xác định quyền sở hữu.

| Rubric | Minh chứng giao TV4 |
|---|---|
| E01–E02 | Verify topology/HTB/ping, flow delta A/B và PCAP có vị trí bắt gói, lệnh và run ID. Đối chiếu đường client qua spine khi thu PCAP. |
| E03 | Request/response và các mức 1/2/4/8 luồng, request ID/size, cửa sổ, tải mục tiêu/tải thực, exit code, log gốc. |
| E04–E06 | Raw counter và ứng dụng, công thức/đơn vị, test ca thấp/nghẽn/thiếu mẫu, khuyến nghị khi B còn dư. |
| E07 | Demo xác nhận Apply/Ignore, Verify sau Apply, ca busy/thiếu xác nhận, lỗi Apply/rollback và audit log. Dùng lại script edge-case/rollback của repo. |
| E08 | Manifest 24 lượt, 12 cặp Compare đạt, raw, checksum, bảng, biểu đồ và kết luận RQ1–RQ3 truy được nguồn. |
| E09 | Hướng dẫn cài từ clone sạch, SHA cài đặt và log xác minh trên máy thành viên nhận bàn giao. |
| E10 | TV4 nhận nguồn số liệu, hình, bảng và AI log để tự hoàn thiện báo cáo. Nhóm giữ phần sản xuất báo cáo và slide. |

- [ ] Trước khi giao, gom vào một chỉ mục có SHA release, môi trường, lệnh và exit code thực, tệp evidence/checksum, kết quả demo, các ca chưa xác minh và người kiểm tra tiếp theo. Bổ sung [AI Prompts & Verification Log](ai-prompts-verification-log.md). Giữ token, khóa SSH, DB/journal và image VM ở nơi lưu trữ đã được nhóm cho phép. Giữ nguyên raw lịch sử.
- [ ] Đẩy commit triển khai, test và tài liệu kỹ thuật lên nhánh PR #21. Gắn bảng đối chiếu từng mục đã thực hiện với commit/test/evidence, yêu cầu Codex review độc lập. Dùng log thực tế để cập nhật đề nghị nghiệm thu. TV4 thực hiện QA độc lập và TV1 quyết định merge. Phần chạy từ máy người nhận cần log do người nhận xác nhận.

## Tin nhắn có thể giao cho Claude

> Bạn là implementer của Nhóm 18 HTMMT. Hãy cập nhật nhánh `claude/fix-overload-restart-security` và thực hiện lần lượt toàn bộ hạng mục kỹ thuật trong `docs/claude-final-technical-handoff.md`. Sửa các lỗi trong PR #21 trước, phối hợp kiểm chứng bản cài đúng SHA, hoàn tất 24 lượt A/B hợp lệ và 12 cặp Compare, rồi đẩy mã, test và chỉ mục minh chứng lên PR. Chuyển gói kỹ thuật cho TV4 kiểm chứng độc lập. Phần viết báo cáo và slide do nhóm thực hiện.
