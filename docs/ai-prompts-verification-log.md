# AI Prompts & Verification Log

## Phạm vi và yêu cầu

- Ngày thực hiện: 12/11/2026, múi giờ Việt Nam; log máy kiểm thử ghi UTC.
- Công cụ hỗ trợ: Codex.
- Yêu cầu người dùng: hoàn thiện N18-001 của TV1, tạo Ubuntu 24.04 ARM64 trong UTM, cài Mininet/OVS, lấy log hai host và sau reboot, chuẩn bị bàn giao TV2, commit/push lên GitHub.
- Ràng buộc: dùng dữ liệu chạy thật; N18-001 chỉ ở **Chờ kiểm tra** cho đến khi TV4 review; giữ các task của TV2–TV4 và G1 theo trạng thái thực tế.

## Các yêu cầu dành cho AI khi xây dựng script

1. Setup chỉ chạy trên Ubuntu 24.04 arm64/amd64 với quyền root; dùng APT, kiểm tra Mininet 2.3.x / OVS 3.3.x / Python 3.12.x; chạy lại được.
2. Verify tạo hai host và một OVS bridge, kiểm tra số node/link/port, ping cả hai chiều, trả lỗi khi mất gói và dọn đúng topology vừa tạo.
3. Tạo negative control bằng cách ngắt link h1–s1 trong bài thử; kết quả phải thất bại và cleanup vẫn đạt.
4. Lưu phiên bản, boot ID, timestamp, raw log và JSON kết quả; không tạo dữ liệu đo bằng tay.

Các mục trên tóm tắt yêu cầu đã dùng, không phải bản ghi nguyên văn mọi thông điệp nội bộ.

## Lỗi gặp và cách kiểm chứng bản sửa

| Vấn đề quan sát | Điều chỉnh | Kiểm chứng |
|---|---|---|
| AppleScript không ép được record cấu hình UTM có enum trùng tên | Dùng enum UTM tường minh cho các trường xung đột | Cấu hình UTM xác nhận 4 CPU, 4096 MiB, hypervisor và NAT localhost:2222 |
| `qemu-img` trong framework UTM không phải chương trình CLI chạy trực tiếp | Dùng chức năng Resize của UTM sau khi import image | Header QCow2 và `lsblk` trong guest đều xác nhận 34,359,738,368 byte (32 GiB) |
| Seed gắn CD USB chưa được áp dụng; guest vẫn tên `ubuntu` và không có SSH như yêu cầu | Bổ sung cấu hình mạng NoCloud theo MAC; import seed thành ổ VirtIO chỉ đọc | `cloud-init status --long`: done, không có errors; `DataSourceNoCloud [seed=/dev/vdb]`; hostname `nhom18-w1`, SSH hoạt động |
| Setup ban đầu cài gói thành công nhưng từ chối phiên bản Mininet | `mn --version` ghi stderr; sửa phần kiểm tra để thu cả stdout/stderr | Chạy lại setup: 0 gói mới, kết thúc SETUP PASS; giữ log lần lỗi để đối chiếu |

Không khẳng định riêng nguyên nhân kernel/USB của lỗi seed khi chưa kiểm tra độc lập; kết quả xác nhận là seed trên VirtIO đã được nhận.

## Xác minh mã và kết quả

- `bash -n` cho hai shell script và kiểm tra cú pháp Python đã đạt.
- Setup từ chối chạy native macOS bằng exit code 2, đúng ràng buộc môi trường.
- Setup đã chạy lại trong Ubuntu với 0 gói mới và kết thúc thành công.
- Ping trước và sau reboot: 0% mất gói; mỗi chiều 5/5 gói; cleanup đạt.
- Negative control: mất kết nối, exit code 1, cleanup đạt; đây là lỗi có chủ đích.
- Boot ID trước/sau khác nhau; checksum script lấy từ guest khớp file nguồn trong repo.
- Tracker được cập nhật bằng công cụ spreadsheet và kiểm tra lại sau export: chỉ ba ô K2/L2/N2 của sheet Công việc đổi; công thức, giá trị các task khác, định dạng, validation và conditional formatting được giữ nguyên. Đã xem ảnh render hàng cập nhật và Tổng quan; không thấy lỗi công thức.

Xem [evidence tuần 1](../evidence/week1/README.md) và [checksum mã đã chạy](../evidence/week1/scripts.sha256). Review chéo của TV4 và việc tái lập trên Windows/Mac Intel chưa được thực hiện trong phiên này. Các số RTT trong raw log chỉ mô tả bài thử VM, chưa được dùng làm kết quả nghiên cứu A/B.

## Bổ sung ngày 16/11/2026 — hoàn thiện hạ tầng TV1

### Yêu cầu và quyết định

- Người dùng yêu cầu hoàn thiện topology/routing/firewall, profile A/B và Apply để bàn giao cho TV2, commit/push lên repo. Người dùng xác nhận TV4 đã nghiệm thu N18-001.
- Kế hoạch được người dùng yêu cầu triển khai: 10 node; A single-path; B phân luồng tĩnh theo client subnet; operator Confirm/Ignore; verify, rollback khi thao tác thất bại; kiểm thử trước/sau reboot và clone sạch.
- Người dùng chọn chỉ đưa hạ tầng và gói bàn giao lên repo, giữ bộ báo cáo LaTeX/PDF trên máy.
- Không làm thay workload, dashboard hoặc detection/analysis của TV2–TV3; fixture TCP và iperf3 chỉ phục vụ kiểm thử mạng.

Các dòng trên tóm tắt yêu cầu và quyết định trong phiên, không phải bản chép mọi trao đổi nội bộ.

### Lỗi gặp và cách kiểm chứng bản sửa

| Quan sát thực tế | Bản sửa | Kiểm chứng |
|---|---|---|
| `ovs-ofctl barrier` không phải subcommand của bản cài đặt | Bỏ lời gọi không hợp lệ; soát flow dump sau `replace-flows` | Runtime khởi động và bộ soát rule đạt |
| Mã chép vào VM bằng archive không có `.git`, metadata làm bộ test dừng | Cho phép metadata Git trống; SHA256 source manifest luôn bắt buộc | Bản archive chạy đủ bộ; clone sạch có commit thực |
| `tc` không thấy `c1-eth0` ở root namespace | Đọc interface host qua namespace của host | Cả 20 interface đều được kiểm tra rate thực tế |
| Counter OVSDB bằng 0 trong probe ngắn dù capture có packet | Dùng counter kernel trực tiếp trên interface/OVS port tương ứng | PCAP + delta RX/TX đồng nhất ở ba lượt A/B |
| Chương trình TCP timeout in stderr nhưng returncode bị trả 0 | Không dùng detach kép: Python tạo session, Mininet dùng `mnexec -a` | Lệnh `exit 7` trả 7; TCP/9000 bị chặn trả thất bại; bộ test không chấp nhận false success |
| Lặp stop/start gặp socket cũ chưa kịp giải phóng | `stop` chờ socket và owner lock được giải phóng trước khi trả | Hai vòng start/verify/stop bổ sung đều đạt ở cả hai boot |
| So sánh font bằng StyleProxy báo khác dù hình và thuộc tính giống | So sánh bản sao đối tượng style thay vì proxy | Không có thay đổi font/fill/alignment/border/protection ngoài phạm vi |

Log các lần test thất bại được giữ nguyên trong [evidence mạng](../evidence/network/README.md); không đổi cờ thất bại thành PASS. HTB có cảnh báo quantum trong runtime log; bộ test vẫn yêu cầu lệnh thành công, class rate đúng và số liệu chẩn đoán thực, không bỏ qua lỗi bằng cách lọc stderr.

### Kết quả xác minh

- 10 unit tests cho topology, hướng chuyển tiếp, ARP không vòng lặp, soát rule/counter, xác nhận/Ignore, idempotency và rollback.
- Bộ đầy đủ trước reboot: 33 checks PASS; sau reboot: 33 checks PASS, boot ID khác nhau, checksum nguồn của hai lượt khớp code commit `084189b5d27eeec5fdb2fa6edb13a634316b7c5c`.
- Clone sạch từ Git bundle của cùng commit trong thư mục mới: setup chạy lại thành công, 10 unit tests và 8 kiểm tra quick PASS; source manifest của cả ba lượt đạt được so trực tiếp với Git blob trong commit.
- Ping verify hai chiều 3/3, probe từng đường 40/40; ba lượt kiểm chứng mỗi profile bằng capture và counter.
- Firewall được kiểm tra với server thực sự mở cả cổng cho phép và cổng chặn. Ngắt đường Spine 2 làm Apply B thất bại và khôi phục A được xác minh lại.
- Các phép đo iperf3 8 kết nối cho kết quả được giữ trong raw JSON, không được trình bày như benchmark workload AI inference.
- Tracker được author bằng Artifact Tool: 40 ô trạng thái/link/ghi chú thay đổi; mọi giá trị/công thức khác và style giữ nguyên, không mất ZIP part, số conditional-format/validation/extLst giữ nguyên. Đã recalculate, quét lỗi công thức và xem ảnh render vùng thay đổi/Tổng quan.
- N18-001 hoàn thành theo xác nhận người dùng; các task mạng mới chờ TV4 review. Chưa xác minh cài mới Ubuntu trên OS sạch hoặc chạy trên máy thành viên khác; N18-041/N18-045 không được báo hoàn thành.

Hướng dẫn tích hợp và phạm vi: [bàn giao TV2](network-handoff.md). Commit chứa mã hạ tầng: `084189b5d27eeec5fdb2fa6edb13a634316b7c5c`; commit bổ sung tài liệu/minh chứng được lưu trong lịch sử Git khi xuất bản.

## Bổ sung ngày 18/11/2026 — hoàn thiện tuần 1 cho TV2, TV3, TV4

### Yêu cầu và quyết định

- Công cụ: Claude Code (Opus 5.5), phiên làm việc trong worktree nhánh `claude/complete-week1-n18-3fc6c1`.
- Người dùng dán kế hoạch “Hoàn thiện tuần 1 cho TV2, TV3 và TV4 trong 2 ngày làm việc” và yêu cầu xem xét kỹ, thực hiện các công việc theo checklist. Bản nháp v0 của ba thành viên là PDF trong thư mục “Sản phẩm của 3 thành viên còn lại” (không đưa vào Git).
- Quyết định giữ trung thực: bài thử chạy trên VM `Nhom18-W1` của TV1 và ghi đúng máy; không coi là TV2/TV3/TV4 tự chạy; không điền thay review của thành viên; N18-002/003/004 chỉ ở **Chờ kiểm tra**, G1 chưa chốt; không sửa evidence cũ của TV1.
- Cấu hình workload dùng JSON (Python hệ thống Ubuntu không có YAML sẵn).

Các dòng trên tóm tắt yêu cầu và quyết định, không phải bản chép nguyên văn mọi trao đổi.

### Mã do AI hỗ trợ viết

`workload/` (framing, protocol, config, client, server, smoke_test), `measurement/` (week1_probe, to_csv), `qa/check_week1_logs.py`, `tools/` (evidence, stats), `tests/test_workload.py`, `tests/test_measurement.py`.

### Lỗi gặp và cách kiểm chứng bản sửa

| Quan sát thực tế | Điều chỉnh | Kiểm chứng |
|---|---|---|
| Bản nháp cho phép size ≥ 128 B; metadata request/response dài nhất cần 474/529 B | Ngưỡng tối thiểu tính trực tiếp từ hàm tạo metadata; encode báo lỗi khi thiếu chỗ | Unit test `test_size_below_metadata_rejected`, `test_size_too_small_is_an_error` |
| Unit test để lại socket/file chưa đóng (ResourceWarning) | Đóng socket bằng `addCleanup`, đọc CSV bằng context manager | `python3 -W error::ResourceWarning -m unittest` không cảnh báo |
| Checker so min/mean ping bằng tuyệt đối, KHÔNG ĐẠT trên dữ liệu thật (F1) | Dung sai ±0,005 ms do ping làm tròn từng reply | Lượt kiểm tra lại ĐẠT; ghi metrics-spec §5.3 |
| iperf3 3.16 báo interval đầu sau `-O` có `seconds≈2,0`, converter tính khoảng đo 11,0 s (F2) | Dùng `end.sum_*`; cột `timing_suspect`; đối chiếu byte với `sum_sent` | Test `test_iperf3_post_omit_interval_flagged`; lượt TV3 rerun và checker ĐẠT |

### Kết quả xác minh

- macOS: 30 unit test OK (gồm loopback client/server và 2 ca lỗi). VM: 30 unit test OK, log tại `evidence/tv4-week1/20261118T113030251138Z-unit-tests/`.
- TV2: 2 lượt `smoke_test.py --negative` PASS (10/10 OK, 3/3 ca âm tính đúng mã). TV3: 2 lượt `week1_probe.py` PASS (lượt đầu có lỗi CSV F2, giữ nguyên). TV4: checker lần đầu 22/24, sau sửa 25/25.
- `source-manifest.json` của 4 lượt TV2/TV3 khớp Git blob của commit tương ứng (`6d7df69`, `af83849`).
- Tracker: chỉ đổi 9 ô K/L/N hàng N18-002…004 sheet `Công việc` bằng sửa XML trực tiếp; các phần khác của file xlsx giữ nguyên byte (xem commit).
- Chưa làm: chạy trên máy thành viên khác; review/phê duyệt của TV1–TV3; tạo issue/board trên GitHub.

### Cập nhật trạng thái sau review (18/11/2026)

- Người dùng (nhóm trưởng TV1) xác nhận mọi review tuần 1 đã đạt: TV3 review N18-002, TV1 review N18-003, TV2 review N18-004, TV1 phê duyệt phạm vi/rubric; TV4 review 9 task hạ tầng của TV1. Review được thực hiện ngoài repository; phiên AI chỉ ghi nhận theo xác nhận này, không tự điền thay chữ ký.
- Tracker: 12 task `Chờ kiểm tra` → `Hoàn thành`; E01, E02, E07 → `Hoàn thành`; giá trị tổng hợp của sheet `Tổng quan` được tính lại từ dữ liệu (13/48 P0) và bật `fullCalcOnLoad` để Excel/LibreOffice tính lại công thức khi mở. Kiểm tra lại bằng so sánh XML: chỉ các ô trạng thái/ghi chú/cờ hoàn thành và giá trị cache của công thức thay đổi; số ô mỗi sheet không đổi.
- Việc chạy lại bài thử trên máy từng thành viên vẫn để mở, thuộc kiểm tra tái lập (E09).

## Bổ sung ngày 01/12/2026 — sửa lỗi TV2 và đánh giá tích hợp

Yêu cầu trực tiếp của TV1 là sửa các lỗi còn tồn đọng, kiểm tra lại phần TV2 đã làm, đánh giá backend/frontend/kết nối và bộ đo, viết báo cáo chi tiết kèm tỷ lệ phần trăm. Theo yêu cầu mới này, Codex trực tiếp sửa mã trên nhánh `codex/tv2-runner-correctness`. Phần kiểm tra trong lượt này là tự xác minh kỹ thuật của tác giả. TV3/TV4 tiếp tục review độc lập và TV1 quyết định merge/nghiệm thu.

Nguồn ban đầu gồm main e55d0f3, runner ở PR #14 d5cc227, CSV adapter ở PR #13 5166fa5 và HTML ở PR #12 ff8dfe2. Tích hợp các đầu ra vào nhánh sửa, giữ client/server tuần 1, dùng lại Flow/Server/framing và các helper evidence của repo.

Các lỗi đã tái hiện trước khi sửa gồm response 83 byte được ghi OK dù yêu cầu 4096 byte và lịch gửi 50 request/s bị response 100 ms kéo xuống khoảng 10 request/s. Bản sửa kiểm tra ID/size, giữ lịch open-loop, đồng bộ c1/c2, bảo vệ raw, hỗ trợ hủy lượt, ghi config/network state và sửa parser/HTML xem trước. Test đối chứng open-loop buộc server nhận đủ ba request trước khi trả bất kỳ response nào.

Các lệnh thực sự đã chạy trên macOS và Ubuntu VM của TV1 gồm `python3 -m unittest discover -s tests -v` đạt 52 test, mã 0; `python3 -m unittest discover -s workload -p test_concurrency.py -v` đạt 5 test, mã 0. `node tests/test_ui_csv_preview.js` đạt trên macOS. Trên Ubuntu dùng `/usr/bin/python3`, Python 3.12.3, kernel 6.8.0-149-generic, Mininet 2.3.0-1.1 và OVS 3.3.9-0ubuntu0.24.04.1.

Bộ driver thực tế ở evidence/tv2-fixes chạy 1/2/4/8 flow trên A và B, hai lượt duration 240/240 response, smoke âm tính, baseline ping/iperf3 và ca profile lệch/thiếu server/Ctrl+C. Mã 1, 1, 130 của ba ca âm tính đúng kỳ vọng. Trạng thái active_commands về 0 và cleanup chỉ dọn phiên do lượt kiểm tra tạo. Lượt đầu gọi probe trên B bị từ chối đúng precondition; giữ nguyên raw, sửa trình tự sang A và chạy lại.

Đối chiếu source manifest với 31 Git blob xác minh commit 955ee6c cho bộ tích hợp và cc27f7c cho lần kiểm tra parser cuối. Node kiểm tra trực tiếp JSON do Python adapter tạo. Công cụ browser báo `Local browser access is unavailable for this chat`, nên thao tác giao diện trong browser và trên máy Windows còn cần kiểm chứng.

Minh chứng, tỷ lệ theo tiêu chí và giới hạn được ghi trong [README evidence](https://github.com/Linhlss/Nhom18_HTMMT-backup/blob/codex/tv2-runner-correctness/evidence/tv2-fixes/README.md), [báo cáo đánh giá](review-tv2-integration-2026-12-01.md) và [hướng dẫn runner](runner-guide.md). Các tỷ lệ tiến độ là phép tính từ checklist và thang hệ số công bố trong báo cáo. Backend HTTP, SSE, SQLite, worker allowlist, frontend nối dữ liệu thật, collector per-link và dataset chính thức tiếp tục là đầu việc triển khai theo kế hoạch TV2/TV3.

### 2026-12-01 — TV2-WEB-01 — cấu hình runner chuẩn (đang triển khai)

- Yêu cầu trực tiếp của TV1: duyệt kế hoạch backend web TV2 trong Ubuntu VM, cho phép Codex triển khai, kiểm thử, lưu repo và rà soát frontend. Đây là ngoại lệ theo yêu cầu người dùng so với vai trò reviewer mặc định; không thay thế TV4/TV1 nghiệm thu và merge.
- Nguồn kế hoạch: https://chatgpt.com/space/page_f131b4fe40508191985e4eb5a0f24014 và tài liệu thiết kế con.
- Thay đổi đầu tiên: nhận JSON config trong runner, giữ cap/duration/warmup/endpoint order, hash có phiên bản và kiểm tra budget dùng chung giới hạn 600 s.
- Thực chạy macOS ARM64/Python 3.13: baseline 52 tests exit 0 khi được cấp quyền TCP loopback. Lần chạy sandbox trước đó exit 1 do cấm bind loopback, không phải lỗi chức năng. Canonical regression 5 tests exit 0.
- VM Ubuntu SSH được xác minh, testbed chưa hoạt động. Chưa ghi nhận integration backend PASS. Nơi nhận: TV2; TV3 review contract, TV4 QA, TV1 duyệt merge.

### 2026-12-01 — TV2-WEB-02…06 — bản backend đầu tiên, chuẩn bị VM

- Thực hiện theo kế hoạch đã duyệt: FastAPI localhost/token/origin, cấu hình bất biến, SQLite outbox + replay sự kiện worker, RPC allowlist riêng, ownership journal và process guard, Start/Cancel/operator, artifact SHA256, SSE và nguồn TV3 có trạng thái rõ.
- Unit contract dùng fixture có nhãn, không coi là measurement. 15 tests backend đầu tiên exit 0 trên macOS. Năm test cấu hình chuẩn exit 0. Lỗi SQL số placeholder trong lần test đầu đã được sửa trước cài đặt VM; không dùng kết quả lỗi đó làm PASS.
- Thêm CAS session/hash trong networkctl để thao tác operator không đổi phiên mạng sau preflight. Root socket không được expose, worker không nhận argv/path từ HTTP.
- Có service/install script tách API account và root release. Còn phải kiểm chứng thực tế VM, fault injection, rà soát contract/frontend và độc lập TV4; task/gate không đổi trạng thái.

### 2026-12-01 — TV2-WEB-03…07 — integration v1 và tăng cường contract

- Release eb0f0ea được cài trong Ubuntu 24.04 ARM64, Python 3.12.3, API chạy user nhom18-api và worker root. Driver v1 HTTP/Mininet exit 0: A/B × 1/2/4/8 flows, duration 2 s/cap 3, artifact SHA, metrics, SSE replay, Confirm/Ignore/Verify, Cancel, API restart, SIGKILL runner/worker; cleanup active_commands=0 và chỉ stop session tự tạo.
- Unit VM lần đầu gọi từ sai cwd exit 1 do module path; chạy lại từ checkout đúng đạt 72 tests exit 0. Giữ cả log lỗi và log sửa. Không coi log lỗi là PASS.
- Bổ sung schema OpenAPI, snapshot/cursor cùng transaction, replay khi worker down, v0 catalog migration, provider raw-source checksum, journal write failure và DB lock tests. 22 backend contracts exit 0 trên macOS. Vòng full regression và VM benchmark warmup/window đang được thực hiện; không dùng fixture để chứng nhận TV3 measurement.
- Rà soát frontend bằng source/OpenAPI trong docs/frontend-gap-report.md. Chưa xác minh browser E2E/Windows. TV2 nhận phần nối UI; TV3 nhận review schema/provider; TV4 kiểm chứng độc lập, TV1 duyệt merge.

- VM benchmark v2: workload A/1 flow đạt; assertion “spine2 interface delta=0” thất bại do counter chứa 230 byte lưu lượng nền. Log failure giữ nguyên và session tự tạo đã dọn. Driver chuyển sang PCAP IPv4 TCP/8000 cho path assertion; kernel byte counter vẫn ghi lại để đối chiếu, không sửa topology hay số đo để ép PASS.

- Audit rollback phát hiện Stop API cần chấp nhận network_config_hash=null khi networkctl báo profile unknown sau rollback thất bại. Đã bổ sung StopRequest riêng và guard chỉ cho stop; run/Apply/Verify vẫn cần hash biết rõ. Thêm unit test và driver VM rollback-success/rollback-failure, chỉ tác động session do driver tự tạo.

- VM rollback exit 0: Apply B với Spine2 bị ngắt rollback về A thành công; chặn ICMP có kiểm soát làm verify/rollback thất bại, API báo profile/hash null và Stop đúng session với null hash đạt. Rule/link test đã phục hồi, topology tự tạo đã dọn.
- Reboot VM exit 0: API user nhom18-api và worker root tự khởi động, 26 run và toàn bộ artifact manifest giữ nguyên; 37 file runtime khớp HEAD tại thời điểm probe. Tunnel Mac→VM truy cập được. So schema phát hiện khác reason phrase 422 giữa Python 3.12/3.13; đã cố định mô tả lỗi trong OpenAPI để xuất nhất quán.
- Guard bổ sung: nếu mất kết quả một thao tác operator do timeout/transport, job giữ recovery_required thay vì cho phép lặp tác động; acknowledgement chặn khi socket còn tồn tại nhưng chưa đọc được trạng thái. Budget Apply đủ cho cả verify và rollback; có unit fixture mất response.

- Audit metadata cũ: kết quả thiếu measurement windows trả unavailable/measurement_metadata_missing; không coi hai hash thiếu là “cùng cấu hình”. Thêm test chặn Compare khi thiếu hoặc lệch hash schema. Thay đổi chỉ ở adapter đọc kết quả, không thay runner/forwarding.

### 2026-12-01 — TV2-WEB — bàn giao kiểm thử

- Bản cuối: 82 unit trên macOS/Python 3.13 và Ubuntu/Python 3.12 exit 0; 5 concurrency tests exit 0; Node CSV preview exit 0. Lệnh Python hệ thống không cài global FastAPI vẫn đạt (HTTP tests skip rõ ràng), không phá CLI cũ.
- HTTP benchmark v3 164 assertion exit 0, edge cases 22 assertion exit 0, rollback 18 assertion exit 0; final edge/rollback được chạy lại trên release 7b38455, exit 0. Adapter 429abff được chạy lại full unit và đọc toàn bộ metric của run thành công qua tunnel thật.
- Reboot giữ 28 run + manifest; 37 file runtime đối chiếu nguồn; 542 artifact backup đúng size/SHA và SQLite integrity=ok. API nonroot, worker root, testbed cuối đã dừng; services giữ chạy trong VM. Minh chứng riêng tư, PR #16 code/test/docs công khai; chưa merge.
- Giới hạn: chưa browser E2E/Windows, chưa collector/Detect/Recommend/Compare thực của TV3. Tài liệu TV2-WEB-07 phân loại frontend còn thiếu và ca nghiệm thu. Không tự đổi task/gate hay thay TV4 review.

- Upload code/test/docs public PR #16 thành công, commit đối chiếu đúng. Upload 1.405 file evidence + snapshot DB/journal lên kho minh chứng riêng tư (đã xác minh PRIVATE) bị automatic approval review từ chối sensitive egress vì thiếu ủy quyền trực tiếp payload/đích cụ thể. Không bypass, không thử lại raw push. Gói đã commit cục bộ ở private checkout, HEAD (tham chiếu giữ riêng), 1.405 checksum Git blob khớp; chờ người dùng cho phép upload gói cụ thể.

- Người dùng sau đó trả lời trực tiếp: “Cho phép upload gói này vào repo backup riêng tư”, xác định gói 1.405 file raw/log/PCAP/metadata/SQLite/journal, repo PRIVATE kho minh chứng riêng tư và nhánh codex/tv2-web-backend. Push thực hiện sau ủy quyền này thành công, exit 0. GitHub private HEAD (tham chiếu giữ riêng) khớp cục bộ; không upload token/key/image VM. Trạng thái chờ upload trước đó đã được giải quyết, giữ lại lịch sử từ chối trong log này.

- Automatic review không cho đưa định danh/link/commit của kho riêng tư vào PR công khai; dùng mô tả backup tổng quát trên public docs/PR và bàn giao chi tiết riêng cho TV1. Không đổi quyền truy cập kho hoặc công khai raw.

### 2026-12-02 — TV2 dashboard ↔ backend web (Claude Code, implementer)

- Yêu cầu của người dùng: lập kế hoạch nối backend với dashboard hiện tại, sửa để chức năng không thiếu/thừa, rồi báo cáo. Người dùng chốt: chỉ giữ dashboard mới, bỏ fixture (giữ xem trước CSV offline có nhãn), sẽ tự bật VM và tunnel để thử thật.
- Đã làm: thêm `ui/api-client.js` + `tests/test_ui_api_client.js`; viết lại script `he_thong/index.html` theo API; xoá trang Studio cũ; sửa CORS cho phản hồi lỗi sớm ở `backend/web/api.py` kèm test. `openapi.json` không đổi.
- Kiểm chứng đã chạy trên macOS: unittest 83 tests OK exit 0; Node CSV preview exit 0; Node API client exit 0. Kiểm thử trình duyệt với harness local (worker giả lập, `data_source=simulated`, không commit, không phải số đo) đi qua 5 màn hình và các ca 401/503/recovery/cancel/double-start. Trong lúc thử phát hiện và sửa 3 lỗi: CORS 401, hiển thị recovery_required, vòng lặp reconnect khi 503.
- Chưa xác minh: Ubuntu VM thật, ca 409 busy của worker thật, nguồn TV3, Windows/TV4. Chi tiết trong `docs/frontend-integration-report.md`. Chưa có Codex review; không push/merge.


## 03/12/2026 — UI-20261203: áp dụng giao diện đã duyệt vào frontend thật

- Người yêu cầu: TV1. Prompt: “áp dụng toàn bộ giao diện này vào frontend thật … giữ nguyên các chức năng và kết nối backend hiện tại”; bổ sung “dày hơn nữa đi”.
- Codex triển khai UI theo yêu cầu trực tiếp này trên `codex/tv2-enterprise-ui`, base HEAD PR #18 `e8d2647`. Đây không phải review độc lập hoặc nghiệm thu TV4. Không merge/đóng issue/đổi gate.
- Đầu vào: thiết kế đã duyệt, SVG `code.html`, frontend HTTP/SSE của PR #18 và hợp đồng backend hiện có. Giữ nguyên artwork; dùng bản thiết kế làm trình bày, không nhập fixture/timer sinh số liệu.
- Thay đổi: `he_thong/index.html`, `ui/dashboard.css`, controller trích xuất `ui/dashboard.js`, render `ui/screens.js`, helper `ui/presentation.js`, `tests/test_ui_presentation.js`, fixture thủ công `tests/ui_contract_server.py`; tài liệu và evidence UI. API client/CSV/action handlers/backend/network/runner không đổi.
- Verification macOS thực chạy: 83 unit Python exit 0 (15.035 s); 14 presentation tests và CSV regression exit 0; API HTTP/SSE regression exit 0; Node syntax, Python compile, git diff --check exit 0. Một lượt syntax check trỏ nhầm checkout gốc đã báo MODULE_NOT_FOUND; chạy lại từng lệnh đúng worktree đều exit 0. Bộ kiểm tra SVG/ID được chỉnh để bỏ group legend và ID ghép động trước khi xác nhận.
- Browser/VM thật: ready, 28 run, lọc history, chi tiết/provenance, validate cấu hình, tải artifact có SHA khớp, replay B/pause, đọc metrics A/B và thiếu TV3 provider đúng thực trạng. Token giữ trong bộ nhớ; không vào repo. VM release `429abffb30fd2db8a300a9a16075fbf2b6301c8a`; testbed tắt, không thay profile/chạy workload mới.
- Browser/harness riêng: 401, validate/save config, Start/running/Cancel, khóa Apply khi run, buộc Confirm, Apply A→B/audit, Verify/Ignore, reload theo đúng run, recovery/ack. Worker trong bộ nhớ và SQLite tạm; không phải measurement/Mininet. Snapshot cuối xác nhận cancelled + failed/recovery_acknowledged và 3 operation succeeded.
- Visual QA: năm trang desktop/mobile, không lỗi JS quan sát được; đường 6.8/5.6/9/10.5 và dots lớn hơn theo yêu cầu; thiếu số đo không đổi thành 0. [Báo cáo](ui-enterprise-handoff.md), [evidence](../evidence/ui/2026-12-03-enterprise/README.md).
- Chưa xác minh: Windows, audit accessibility đầy đủ, collector/Detect/Recommend/Compare TV3 thật và control workflow mới trên VM. Người nhận TV2/TV3/TV4; TV1 duyệt sau review chéo.


## 03/12/2026 — UI-CONNECT: khôi phục đăng nhập sau tải lại

- Prompt: ảnh hộp Kết nối backend báo không tới được API. Không sửa code/merge hoặc thay cấu hình dịch vụ.
- Thực kiểm tra macOS: socket localhost 2222/8080/18080 reachable; `utmctl list` xác nhận đúng VM backend đang chạy; SSH `systemctl is-active nhom18-api nhom18-worker` đều active. Các lệnh exit 0.
- HTTP: `/health/live` 200; `/health/ready` không token trả 401 thiếu Access-Control-Allow-Origin; có token hiện có của VM trả 200 ready, origin đúng, cursor 266. Backend deploy hiện còn lỗi CORS trên phản hồi xác thực sớm nên browser hiển thị lỗi mạng.
- Browser: ô token trống; nhập lại token cục bộ hiện có, xác nhận Đã kết nối, modal đóng, 28 run lịch sử; ô nhập token được xóa. Token chỉ ở bộ nhớ, không ghi log/repo; file trung gian 0600 đã xóa.
- Kết quả chẩn đoán nằm cục bộ `output/ui-integration/reconnect-check.json`. Người nhận: TV2/TV1. Khi deploy backend, cần đưa bản sửa CORS của PR #18 qua review; đợt này không tự deploy hoặc xác nhận nghiệm thu.


## 03/12/2026 — UI-HOVER: làm rõ highlight của topology

- Prompt TV1: “hiệu ứng highlight khi mà tôi di chuyển vào vẫn chưa được làm rõ lắm”. Triển khai UI theo yêu cầu trực tiếp, không đóng vai reviewer độc lập cho thay đổi này.
- File: `he_thong/index.html`, `ui/dashboard.css`, `ui/screens.js`, `ui/presentation.js`, `tests/test_ui_presentation.js`; [minh chứng](../evidence/ui/2026-12-03-hover/README.md).
- Đường chọn có halo trắng + nét xanh tương phản, nhấn hai thiết bị, làm dịu phần khác; node focus nhấn liên kết trực tiếp; vùng bắt chuột rộng hơn. Đặt lớp sáng dưới icon, giữ nguyên artwork. Cập nhật hover khi đang giữ hộp chi tiết; thêm khoảng đệm rời chuột/Escape.
- Thực chạy macOS: 16 presentation tests + regression CSV exit 0; Node syntax và git diff --check exit 0. Browser click hai spine, chọn node bằng bàn phím và Escape đạt; console không thấy lỗi JS. Source artwork/API/controller/CSV khớp HEAD.
- Đã kiểm tra kết nối backend thật sau tải lại; một lần kết nối bị gián đoạn, health có token trả 200 ready, kết nối lại browser đạt. Không điều khiển mạng, không tạo measurements. Token tạm 0600 đã xóa.
- Chưa xác minh: Windows, review độc lập TV4. Không thay checklist/gate. Bàn giao TV2/TV4 trên nhánh hiện tại; không merge main.


## 03/12/2026 — UI-PUBLISH: push giao diện và dọn nhánh

- Prompt TV1: “đẩy toàn bộ phần giao diện mới và hiệu ứng highlight vừa sửa lên repo … xoá hết các branch không còn tác dụng”.
- Xuất bản nhánh `codex/tv2-enterprise-ui`, chứa `e924d42` và `5de61ca`; không merge main, không tạo PR triển khai mới. [Biên bản](ui-publication-2026-12-03.md).
- Trước thao tác: fetch/prune, đọc branch/PR/worktree; chạy lại 16 presentation tests + CSV regression exit 0; diff --check exit 0. UI và UI-1 chỉ thêm cùng file Studio cũ và có cây file giống nhau.
- Thực hiện: push nhánh mới exit 0; push annotated tags archive/UI-2026-12-03 và archive/UI-1-2026-12-03 exit 0; đóng PR #12 đã bị thay thế, giữ mô tả và thêm nơi phục hồi; xóa atomic ba remote refs UI/UI-1/claude-week1 với SHA lease exit 0; xóa local week1 bằng git branch -d exit 0.
- Verification GitHub: nhánh mới đúng SHA, còn tám nhánh; ba nhánh đã chọn không còn; tags phục hồi đúng commit; PR #12 closed/unmerged. Giữ các PR #13–#18 và worktree đang dùng, không xóa code chưa tích hợp.
- Môi trường macOS/Git/GitHub; không thao tác VM. Bàn giao TV2/TV4/TV1; không đổi task/gate hay tự nghiệm thu.


## 03/12/2026 — MERGE-20261203: review, hợp nhất main và dọn nhánh

- TV1 yêu cầu trực tiếp review các nhánh, merge bản đầy đủ mới nhất vào main, giữ backend/giao diện, xóa nhánh đã thay thế; không đăng comment GitHub. Quyền merge/cleanup trong phiên này đến từ yêu cầu trực tiếp, không phải AI tự chốt nghiệm thu.
- Review source 3fac2c8 và các bản #13–#18; #13 adapter được giữ và tăng kiểm tra, #14 runner được thay bản có framing/barrier/cancel/ownership, #17 có blob được import nguyên trước khi nối API/đổi UI. #15/#16/#18 là ancestor của bản đầy đủ. [Báo cáo](review-main-integration-2026-12-03.md).
- Chạy thực tế: macOS 83 Python + 5 concurrency test exit 0; Ubuntu 24.04 ARM64/Python 3.12.3 83 Python + 5 concurrency test exit 0 trong bản sao /tmp riêng; Node client/CSV/presentation 18 entries exit 0. [Log](../evidence/merge/2026-12-03/README.md).
- VM chỉ đọc: API ready 200, services active, Profile B/active_commands=0, 29 run; release vẫn 429abff. Bản source mới có fix CORS được unit test trên cả hai OS; không restart/deploy/Apply hoặc chạy benchmark. Không nhận kết quả unit là measurement.
- Giữ checksum 41 file runtime; commit chuẩn bị tích hợp chỉ thêm docs/evidence. Backup bundle, patch/log đang sửa và checksum 117 file chưa commit ở .local/main-merge-backup-* trước khi cập nhật checkout.
- Kết luận APPROVE cho hợp nhất source trong phạm vi đã review; không thay TV4/Windows/TV3/full integration QA. Không đổi task/gate hoặc đăng comment/review comment trên GitHub.


## Bổ sung ngày 22/11/2026 — BC-TD2-20261122: biên tập câu chữ báo cáo tiến độ lần 2

### Yêu cầu và phạm vi

- Người dùng yêu cầu sửa trực tiếp các nhận xét về câu từ: giảm cách nói nội bộ, phân biệt phần đã làm và dự kiến, thay ghi chú `[CẦN BỔ SUNG]`/`[CẦN XÁC NHẬN]` bằng câu hoàn chỉnh, rút gọn phần lặp về giới hạn hệ thống.
- Codex thực hiện vai trò biên tập báo cáo theo yêu cầu trực tiếp này; không triển khai module mạng, không thay đổi trạng thái task/nghiệm thu và không thực hiện review độc lập thay TV4.
- File nội dung đã sửa trong thư mục báo cáo: `chuong1.tex`, `chuong2.tex`, `loimodau.tex`, `README_COMPILE.md`; biên dịch cập nhật `main.pdf` và các tệp phụ trợ LaTeX.
- Giữ nguyên bố cục hai chương, năm mục chính mỗi chương, công thức, số liệu trong các bảng, thông tin thành viên và giảng viên. Bổ sung cách diễn đạt chính xác về thao tác dừng tải của operator, bước kiểm tra đầu vào và phạm vi ghi nhật ký của `networkctl`; không sửa mã triển khai.

### Lệnh đã thực sự chạy và kết quả

Môi trường biên tập: macOS, TeX Live 2026/MacTeX (`/Library/TeX/texbin/latexmk`, pdfLaTeX); Python và Poppler của runtime Codex.

- `python3 .../latex/0.2.10/scripts/compile_latex.py <thư-mục-báo-cáo>/main.tex --compiler texlive --engine pdflatex --json`: exit `1` do wrapper giải mã stdout của TeX bằng UTF-8 gặp byte không hợp lệ (`UnicodeDecodeError`). Không sửa wrapper; chuyển sang lệnh build được hướng dẫn trong dự án.
- Trong thư mục báo cáo, `/Library/TeX/texbin/latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex`: exit `0` ở bản cuối. PDF 57 trang; không có `Overfull` hoặc tham chiếu chưa xác định. Một số cảnh báo font/Underfull từ mẫu cũ vẫn còn.
- Kiểm tra tĩnh bằng Python: exit `0`, 18/18 điều kiện đạt, gồm giữ nguyên nhãn/công thức/số liệu bảng; mỗi chương năm mục chính; không còn các ghi chú biên tập trong nội dung TeX; làm rõ kế hoạch lặp thực nghiệm; đối chiếu SHA-256 xác nhận 544 tệp mã triển khai, test và evidence lịch sử không đổi.
- `pdftoppm -r 80 -png <thư-mục-báo-cáo>/main.pdf /private/tmp/nhom18-prose-final-render/page`: exit `0`; đã xem ảnh tổng quan toàn bộ 57 trang và ảnh riêng các trang bảng/module, Apply, kết quả. Sau khi chỉnh ngắt dòng nhãn trong sơ đồ Apply, dựng lại PDF (exit `0`) và render lại trang 47 ở 110 dpi (exit `0`); không thấy chồng chữ hoặc tràn khung ở phần sửa.

### Minh chứng và giới hạn bàn giao

- PDF bàn giao: `main.pdf` trong thư mục báo cáo; SHA-256: `e765cea33614a8c55c19cc79b6a973d8ffc0379d5ff93cc1269ec7aa35d3c21e`.
- Log build cục bộ: `/private/tmp/nhom18-prose-build-final.log`. Phiếu kiểm tra tĩnh: `/private/tmp/nhom18-prose-before-vouajohm/final-verification.json`. Đây là kết quả kiểm tra tài liệu, không phải raw measurement mạng.
- Không chạy lại benchmark hoặc kiểm thử Ubuntu VM trong lần biên tập này; các số liệu vẫn là kết quả thực nghiệm lịch sử đã có trong repository.
- Người nhận: TV1 và TV4 để rà soát bản báo cáo trước khi nộp tiến độ lần 2. Chưa commit/push hoặc thay đổi trạng thái nghiệm thu.


## Bổ sung ngày 25/11/2026 — TV2-R2-PLAN: kế hoạch hoàn thiện TV2 lần 2

- Yêu cầu: “viết cho tôi 1 bản kế hoạch hoàn thiện thứ 2 để tôi gửi cho người 2”. Codex soạn tài liệu bàn giao theo yêu cầu, không triển khai module hoặc nghiệm thu thay thành viên.
- Nguồn: kế hoạch TV2 đã trao đổi; review ngày 25/11 đối với main `2d8e1a8`, hai nhánh UI/UI-1 và PR #12 head `ff8dfe2`. Hai nhánh thêm cùng một HTML, chưa có runner/backend hoặc minh chứng VM TV2 mới.
- Tài liệu nêu lại lỗi đã kiểm chứng ngoại tuyến trong lượt review trước: parseCsv đọc sai schema khiến app response/goodput thành 0 trên CSV thật, P95 của bộ kiểm thử 1..10 trả 9 thay vì 10. Đây không phải kết quả benchmark mới.
- File tạo: `output/documents/Nhom18_Ke_hoach_hoan_thien_TV2_lan_2.docx` và `output/pdf/Nhom18_Ke_hoach_hoan_thien_TV2_lan_2.pdf`. Có sáu gói việc, mốc 26/11–17/12, trách nhiệm TV1/TV2/TV3/TV4, yêu cầu minh chứng và điều kiện nghiệm thu.
- Môi trường: macOS; Python, python-docx, LibreOffice headless và Poppler từ runtime Codex 26.1123.11515. Đã chạy builder tài liệu và `render_docx.py <docx> --output_dir /private/tmp/nhom18-tv2-plan-r2-final --emit_pdf`, đều exit 0.
- Validation: XML trong DOCX đọc hợp lệ, đủ các nội dung chính, tám hyperlink, PDF sáu trang. Đã xem PNG cả sáu trang; sửa đường kẻ kế thừa của Title và tách các link nguồn, dựng lại và kiểm tra bản cuối.
- Không chạy Ubuntu VM hoặc benchmark trong tác vụ soạn kế hoạch. Không sửa mã triển khai, raw evidence hay trạng thái tracker; chưa commit/push. Người nhận tài liệu là TV2; TV3 review kỹ thuật, TV4 kiểm thử và TV1 duyệt theo quy trình repo.


## 26/11/2026 — Báo cáo lỗi tích hợp TV2

- Yêu cầu người dùng: “đóng gói những cái mà ngừoi 2 cần sửa lại thành 1 bản report để tôi gửi họ (chi tiết)”.
- Đối chiếu lại GitHub: main `e55d0f3`; PR #13 head `5166fa5`, đang mở. Báo cáo gửi TV2 tổng hợp ba blocker đã tái hiện, hai nhóm kiểm tra từ đọc mã và điều kiện bàn giao liên quan issue #9. Các kết quả 3/3 test runner, 2/14 test tuần 1 thất bại và 7/7 test CSV là kết quả từ lượt review trước trên macOS. Tác vụ soạn báo cáo không chạy lại Ubuntu VM.
- Tạo `output/documents/Nhom18_Bao_cao_cac_loi_TV2_can_sua_26-11-2026.docx` và `output/pdf/Nhom18_Bao_cao_cac_loi_TV2_can_sua_26-11-2026.pdf`. Builder Python và `render_docx.py ... --emit_pdf` thoát mã 0 trên macOS với runtime Codex. Kiểm tra nội dung, liên kết, bản PDF năm trang và ảnh render từng trang.
- Người nhận là TV2 để sửa runner, tương thích CLI và CSV. TV3 kiểm tra schema, TV4 kiểm chứng, TV1 duyệt merge. Báo cáo lưu cục bộ, chưa gửi hoặc đăng GitHub.

## 03/12/2026 — TV3-REVIEW-REPORT: review và kế hoạch tích hợp TV3

- Yêu cầu: soạn report chi tiết gửi TV3/Claude, nêu phần đã làm, lỗi cần sửa, kế hoạch hoàn thiện và kết nối backend/dashboard. Codex chỉ review và soạn tài liệu; không sửa mã triển khai, tạo PR, merge hoặc thay trạng thái nghiệm thu.
- Nguồn đã đối chiếu: fork HoanghAohaN53/Nhom18_HTMMT nhánh tv3/n18-007-baseline tại `ea5d194`; main repo nhóm tại `e55d0f3`; backend PR #16 tại `322fda5`; dashboard tích hợp PR #18 tại `e8d2647`; Issue #10, metrics/workload/network specs và tests liên quan. Nhánh TV3 còn đúng SHA khi bắt đầu soạn report, chưa có PR về repo nhóm.
- File tạo: [TV3 report và kế hoạch tích hợp](reviews/TV3_REPORT_VA_KE_HOACH_TICH_HOP_2026-12-03.md). Nội dung gồm trạng thái 12 task TV3, R1/R2 với dòng code/tái hiện/cách sửa, năm gói công việc, schema provider v1, phân công TV2/TV3, kế hoạch PR, test/tiêu chí nghiệm thu và prompt Claude cùng probe tổng hợp.
- Kiểm thử review trên macOS ARM64/Python 3.13.5: baseline 10 test đạt; dry-run 8 bước exit 0; toàn suite TV3 38 đạt/2 loopback skip, exit 0. Source snapshot dùng base `e55d0f3` và bốn file từ `ea5d194` đã đối chiếu Git blob SHA. Hai probe tổng hợp xác nhận R1 ghi nhãn A cho chuỗi A/B/B/B vẫn trả 0, và R2 client timeout không gọi finish server/không lưu raw server. Các kết quả này không phải measurement VM.
- Khi soạn report, đã chạy `.venv/bin/python -m unittest tests.test_web_backend.ProviderContractTests -v` trên checkout backend `322fda5`: 4 test đạt, exit 0. Đã trích nguyên probe từ phụ lục report và chạy lại: exit 0, tái hiện đúng hai phát hiện; kiểm tra JSON minh họa/fence và đủ task IDs bằng Python, exit 0.
- Chưa chạy baseline mới/collector hoặc E2E Ubuntu VM trong tác vụ này. Kết luận baseline: REQUEST CHANGES, cần VM verification sau sửa. Người nhận: TV3/Claude triển khai; TV2 nối lifecycle/API/UI; TV4 kiểm chứng, TV1 duyệt. Tài liệu lưu cục bộ, chưa commit/push hoặc gửi ra ngoài.


## 03/12/2026 — UI-DESIGN-REFERENCES: mẫu frontend giữ template hiện tại

- Yêu cầu: gửi các mẫu frontend dễ nhìn, ít chữ hơn, giữ template của project đã nối backend. Phạm vi chỉ tham khảo thiết kế, không triển khai hoặc thay đổi API/UI đang chạy.
- Đối chiếu PR #18 tại `e8d2647`; tải nguyên bản `he_thong/index.html`, `ui/api-client.js`, `ui/csv-preview.js` vào thư mục tạm, kiểm tra Git blob SHA rồi mở bằng in-app browser. Ảnh Excel mở nhầm ban đầu đã được loại khỏi nguồn thiết kế; grounding sử dụng screenshot frontend Spine–Leaf thực tế.
- Công cụ: Product Design ideate và built-in Image Gen. Ba ảnh hiển thị lần lượt: sơ đồ trung tâm, thao tác thí nghiệm gọn, so sánh A/B trực quan. Giữ nền kem, viền đen, màu pastel, năm mục điều hướng; thu gọn metadata/debug. Các số liệu/trạng thái trong ảnh có nhãn minh họa, không phải raw measurement hoặc evidence nghiệm thu.
- Tham khảo nguồn chính thức: https://blog.ui.com/article/introducing-unifi-network-11 ; https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/node-graph/ ; https://preview.tabler.io/ . Chỉ tham khảo tổ chức thông tin, không thay template bằng sản phẩm khác.
- Ba PNG preview tại thư mục generated_images của phiên này: `exec-156528d2-8b40-4cda-814c-c2590ecf7978.png`, `exec-f7faa65e-529c-4a38-a68d-5b13b798f7a4.png`, `exec-c8dfa50e-5e7e-4933-8b3b-e73a71a5ee93.png`. Đã xem cả ba ảnh inline và kiểm tra header PNG: mỗi ảnh 1487×1058; exit 0. Source capture là bản sao tạm chưa nhập token, không kiểm thử kết nối backend trong tác vụ này.
- Không sửa mã triển khai, chạy benchmark, tạo PR hoặc commit/push. Server localhost chỉ phục vụ capture bản sao đã dừng; các ảnh là preview để người dùng tham khảo trước khi quyết định giao việc TV2.


## 03/12/2026 — UI-TOPOLOGY-FOCUS: tinh gọn Tổng quan và rà chữ trên năm trang

- Yêu cầu: Tổng quan chỉ giữ một sơ đồ, metric trên link hoặc tooltip khi hover/highlight; bỏ note dài và đánh giá mức dư chữ ở các trang còn lại. Codex review thiết kế và tạo mockup, không sửa module frontend/backend.
- Source đối chiếu: PR #18 còn tại e8d2647. Rà năm trang qua in-app browser ở desktop 1440×1024, lưu screenshot nguyên bản vào output/design/2026-12-03-topology-focus/; khôi phục viewport. Bản sao không nhập token, không kiểm thử kết nối backend hoặc hành động network.
- Kết quả: một mockup Image Gen chỉnh từ mẫu Tổng quan trước, giữ template kem/pastel/isometric; bỏ KPI/sidebar/banner/notes, giữ 10 node/10 link và minh họa highlight/tooltip. Số liệu chỉ minh họa thiết kế, không phải raw đo; ảnh chưa có hover tương tác thật. Ảnh: output/design/2026-12-03-topology-focus/concept-topology-hover.png.
- Review nội dung và đặc tả tương tác: output/design/2026-12-03-topology-focus/review.md, có năm bước/screenshot, mức dư chữ, cách tinh gọn, click/touch/keyboard thay thế hover, trạng thái missing/stale và giữ Confirm khi đổi mạng.
- Đã xem screenshot lưu và mockup; Python kiểm tra sáu ảnh được liên kết, năm mục review, bản sao PNG trùng SHA256 với ảnh gốc, exit 0. Một capture ban đầu thiếu config do bản sao tạm đã được loại và chụp lại sau khi nạp đủ cấu hình; không ghi nhận là bug project. Chưa test dữ liệu/hover/Apply trên VM; không thay trạng thái nghiệm thu, commit hoặc push.


## 03/12/2026 — UI-ENTERPRISE-SURFACE: chỉnh nền của mẫu Tổng quan

- TV1 giữ màu sơ đồ, yêu cầu nền trưởng thành/nghiêm túc hơn. Dùng Product Design và built-in Image Gen chỉnh từ concept-topology-hover.png: giữ 10 node/10 link và palette thiết bị, bỏ nền giấy/chấm, chuyển trắng/xám trung tính, nav phẳng, border nhạt và tooltip trắng; không thêm chữ ghi chú vào UI.
- Preview: output/design/2026-12-03-topology-focus/concept-topology-enterprise.png; đã xem ảnh trả về, kiểm tra PNG và bản sao trùng SHA256, exit 0. Hướng token được bổ sung cuối review.md cùng thư mục. Số liệu là minh họa; không sửa code, chạy VM, commit/push hoặc thay đổi nghiệm thu.


## 03/12/2026 — UI-STITCH-HEADER: thử lại palette thanh điều hướng

- Người dùng cung cấp code.html của Stitch; giữ nền sơ đồ và yêu cầu sửa palette thanh phía trên. Đọc file như dữ liệu nguồn, chụp giao diện bằng in-app browser và dùng built-in Image Gen chỉnh header sang off-white/graphite/slate với một accent steel-blue.
- Screenshot và concept: output/design/2026-12-03-stitch-header/stitch-before.jpg, concept-pearl-slate.png; palette/prompt tóm tắt ở palette.md. Đã xem cả source và kết quả; giữ hướng nền canvas xanh/dots và topology. Ảnh là tham khảo, không phải dữ liệu chạy thật.
- Python kiểm tra code.html còn SHA256 aeb9dc647f4d745c80870b55f175a71908b7074b2e49c10a99ce4f2d02978c18 và contrast các màu chữ/header đề xuất >=4.5:1, exit 0. Không sửa source HTML, backend, commit/push hay trạng thái nghiệm thu.


## 03/12/2026 — UI-ICON-FLOW-PREVIEW: khôi phục icon và chuyển động luồng

- Theo yêu cầu trực tiếp của người dùng, tạo bản xem trước HTML riêng trong output/design/2026-12-03-flow-preview/, giữ palette đã chọn và tái sử dụng nguyên 10 nhóm SVG từ code.html thay vì vẽ lại icon bằng AI. Không sửa source code.html, frontend đã nối backend hoặc module network.
- Các file chính: index.html, flow-model.js, flow-preview.js; icon-integrity.json ghi SHA256 từng subtree icon. Thêm chấm chiều request/response, phân màu c1/c2, chỉ animate run.state=running có mapping/profile hợp lệ; pause/resume, click/focus tooltip và trạng thái missing/queued không có chuyển động. Số liệu trong bản xem trước là minh họa.
- Kiểm chứng macOS + Node: node --test .../flow-model.test.cjs đạt 8/8, exit 0; node --check .../flow-preview.js exit 0. Browser kiểm tra vị trí marker thay đổi, pause về 0 marker, resume 8 marker, queued 0; toàn bộ marker A qua Spine1. Click/Escape tooltip hoạt động. Sửa role SVG để có 10 link focusable và vị trí tooltip tránh node; final browser có overlappingNodes=[], không document overflow và không console error/warning.
- Preview: http://127.0.0.1:18720/ (localhost, không công bố ra ngoài). Ảnh desktop/mobile, comparison-full.png, comparison-icons.png, browser-checks.json, motion-observation.json và design-qa.md trong thư mục preview; design QA passed cho phạm vi prototype, không thay TV4 nghiệm thu.
- Còn lại: TV2 nối snapshot run/session/profile và telemetry thật; TV4 kiểm thử lại trên dashboard gắn Ubuntu VM. Không nhận chuyển động là packet capture hay benchmark; không tạo/sửa raw measurement. Chưa commit/push hoặc thay đổi trạng thái task.


## 03/12/2026 — UI-PAGES-SYNC: đồng bộ các trang theo Tổng quan

- Yêu cầu TV1: “ok rồi đấy, giờ hãy đồng bộ các trang sau đi rồi gửi tôi xem”. Tiếp tục prototype đã chọn; không sửa production network/backend hoặc tự nghiệm thu.
- Thực hiện: bốn trang Thực nghiệm/Giám sát/So sánh/Lịch sử chung header, font, bảng màu và controls; hash navigation; form/dialog/filter/chart/replay; giữ canonical SVG 10/10 trùng code.html. Files: output/design/2026-12-03-flow-preview/{index.html,pages.css,pages.js,app-model.js,app-model.test.cjs,flow-preview.js,README.md,design-qa.md} và ảnh/check JSON trong cùng thư mục.
- Đã chạy macOS ARM64: node --test flow-model.test.cjs app-model.test.cjs trong thư mục prototype: 14/14 đạt, exit 0. node --check pages.js và flow-preview.js: exit 0. Python canonical SVG/source SHA + evidence integrity: exit 0.
- Browser thực: nav/Back/Forward; tạo cấu hình; chạy/dừng; lượt thử 10 giây hoàn tất; form lock; explicit confirmation/busy guard; log; history filter/no-results; missing metric; metric/range/recommendation; replay B qua hai spine. Console cuối không error/warning. Đây là thao tác và số mô phỏng giao diện, không phải bằng chứng Mininet/workload.
- QA: P2 mobile card width, stale chart accessibility label, nav slot, text color đã sửa/capture lại. Desktop CSS 1440×1024; mobile 390×844. Provider ảnh mobile bị crop/scale, DOM nav/panel nằm trong client width. Nút tải cấu hình có UI feedback, tệp lưu máy chưa xác minh do download-event tool timeout. Không ghi nhận export artifact end-to-end pass.
- Evidence: design-qa.md (passed trong phạm vi prototype desktop), desktop-pages-checks.json, mobile-pages-final-checks.json, mobile-bounds-final.json, empty-check-final.json, pages-console-final.json, icon-regression-check.json, final-*.png/comparison-*. Không sửa raw evidence lịch sử.
- Bàn giao: TV1 duyệt tại http://127.0.0.1:18720/#experiment; TV2 áp dụng token/layout vào frontend thật, thay fixture bằng API/projection/counter thật và giữ guard backend; TV4 xác minh end-to-end trong Ubuntu VM. Chưa commit/push/publish, chưa đánh dấu nghiệm thu hoặc task nhóm khác hoàn thành.


## 03/12/2026 — UI-LINK-TOOLTIP: nét nối và tooltip rõ hơn

- TV1 cung cấp hai ảnh graph/tooltip, yêu cầu đường nối dày hơn và tooltip nổi bật; sau vòng đầu yêu cầu “dày hơn nữa đi”. Thực hiện trong prototype đã chọn, không sửa production network/backend.
- Files: output/design/2026-12-03-flow-preview/{index.html,pages.css,flow-preview.js,flow-model.js,flow-model.test.cjs,README.md,design-qa.md}; evidence mới dưới refinements/link-tooltip/. QA năm trang trước giữ ở design-qa-pages.md.
- Bản cuối: nét thường/dự phòng/active/hover 5,2/4,4/7,2/8,4; tăng particle; tooltip tách TX/RX, số lớn và utilization bar. Giữ icon canonical 10/10. Missing không biến thành zero; utilization dùng hướng lớn hơn, không cộng TX+RX.
- Thực chạy macOS ARM64: node --test flow-model.test.cjs app-model.test.cjs: 17/17, exit 0; node --check flow-preview.js: exit 0. Python kiểm tra SVG gốc, stroke, replay và evidence: exit 0. Không chạy Ubuntu/Mininet/backend.
- Browser: 10 tooltip không đè node/tràn desktop; pause/resume 0/8 marker; replay B giữ nét mới; missing TX/RX/utilization là “—”, bar ẩn; console [] trước vòng tăng stroke, không phát sinh lỗi được quan sát sau reload/replay. Script click Playwright đường ngang gặp zero-height SVG geometry, kiểm tra tiếp qua click vùng hiển thị và AX.
- Evidence: refinements/link-tooltip/{comparison-graph.png,comparison-tooltip.png,link-tooltip-checks.json,bold-links-check.json,bold-replay-check.json,missing-metrics-check.json,icon-check.json}. Data là fixture của prototype, không phải raw measurement hay nghiệm thu TV4.
- Bàn giao: TV1 duyệt tại http://127.0.0.1:18720/#overview; TV2 áp dụng UI sau khi chốt, TV4 kiểm tra thực tế lúc tích hợp. Chưa commit/push, không thay task của TV2–TV4 hoặc gate.


## 04/12/2026 — RUNTIME-CHECK: kết nối VM/API và xác minh thực tế

- Yêu cầu TV1: “kết nối, sau đó xác minh tại runtime đi”. Vai trò Codex review/validation; không sửa code, deploy, merge hoặc tự nghiệm thu gate.
- Kết nối đúng VM UUID 1CFA9BEF-06E9-4F91-9F73-44635A8097B9; frontend main cb23056 tại localhost:8080, tunnel API localhost:18080. Backend VM vẫn release 429abff; API/worker active, ready 200. Khởi động lại timesyncd sửa lệch giờ guest khoảng 12 giờ 35 phút sau resume.
- Verify operation 6bd0d1d7d8254934a7d04c369694051d thực tế FAILED: inventory đủ 10 node nhưng 4 switch không có flow; cả 8 chiều ping 100% loss; hai uplink leaf1-eth2/eth3 chỉ có noqueue, không có HTB class. API status vẫn available/profile B, không tương đương dataplane healthy. Không Apply/stop/recreate session để tránh vượt explicit operator confirmation.
- Node 22 dùng chính ui/api-client.js gọi HTTP/SSE thật: exit 0; đọc 29 lượt lịch sử, metrics ready của run cũ, nhận event của Verify mới; tải requests.csv 51.764 byte, SHA256 khớp manifest/header. Static HTML/JS HTTP 200 khớp checkout. Telemetry/alerts/recommendations dependency_unavailable; Compare 503 do TV3 provider chưa cấu hình.
- Client polling Verify lần đầu exit 1 khi operation còn preparing sau 24 giây; lấy lại kết quả cuối xác nhận failed. Chẩn đoán SSH đầu exit 127 do guest thiếu rg, chạy lại bằng grep exit 0; OVS/tc/journal/UTC diagnostics exit 0. Không chạy smoke mới khi network đã fail, không dùng dữ liệu lịch sử làm measurement mới.
- CUA báo local browser unavailable: chưa kiểm chứng màn hình/click trình duyệt trong lượt này. Token tạm xóa sau test; server/tunnel giữ chạy. Không push trong yêu cầu này.
- Evidence cục bộ: .local/runtime-checks/20261204T024323Z/README.md và JSON/log/CSV nguyên gốc kèm theo; .local đã gitignore. Bàn giao TV1 khôi phục network+shaping, TV2 deploy main/CORS, TV3 tích hợp provider; TV4 kiểm thử chéo. Kết luận REQUEST CHANGES cho runtime, không đổi task/gate.

## 09/12/2026 — TV4 tiếp nhận báo cáo chính

- Yêu cầu của TV1 là đưa bản báo cáo chính lên `main` để TV4 viết tiếp, đồng bộ tài liệu còn thiếu và dọn bản nháp. Bản nguồn LaTeX gồm hai chương, giữ nguyên nội dung và PDF đã biên tập ngày 22/11.
- Trong bản sao sạch trên macOS với TeX Live 2026, wrapper LaTeX trả mã 1 do không giải mã được stdout. Chạy lại bằng `latexmk -g -pdf -interaction=nonstopmode -halt-on-error main.tex` trả mã 0. Poppler đối chiếu văn bản và ảnh render của cả 57 trang, khớp hoàn toàn với bản PDF bàn giao.
- Bổ sung chỉ dẫn cho TV4, bản tóm tắt kiểm tra runtime 04/12 và ghi chú tình trạng mới vào review TV3. Dữ liệu cục bộ của VM được giữ cùng log gốc. Các đường dẫn bản mẫu và tài liệu nháp cục bộ trong các mục lịch sử ở trên có thể nằm trong bản lưu dọn repo.
- Đối chiếu GitHub và `git ls-remote --heads origin` cho thấy repo chỉ có `main`. Hai checkout review cũ đều có commit đã nằm trong lịch sử `main`. Baseline ngoài repo nhóm vẫn chờ TV3 sửa và kiểm chứng. TV4 tiếp tục báo cáo theo [hướng dẫn biên dịch](../B%C3%A1o_c%C3%A1o_HTMMT_nh%C3%B3m_18/README_COMPILE.md).

### N18-007 (TV3, tuần 2) — kịch bản baseline ping/iperf3 (02/12/2026)

- Công cụ: Claude Code (phiên cloud, không có Mininet/Ubuntu VM). Yêu cầu của người dùng: thực hiện W2 của TV3, “Viết script đo ping/iperf3 và lưu kết quả” (`baseline.py`, log).
- Đã làm: thêm `measurement/baseline.py` (dựa trên `week1_probe.py` và `to_csv.py`, theo protocol metrics-spec §7), `tests/test_baseline.py`, metrics-spec §8.1.
- Đã kiểm chứng: `python3 -m unittest tests.test_baseline -v` cho kết quả 10/10 OK (runner giả, dữ liệu tổng hợp); `python3 measurement/baseline.py --dry-run` exit 0. Khi chạy cả suite `python3 -m unittest discover -s tests` có 2 lỗi `test_workload.LoopbackRunTests`. Hai lỗi này đã có trước thay đổi, thuộc phần TV2 và chưa điều tra.
- **Chưa kiểm chứng:** chưa chạy trên Ubuntu VM và chưa có raw đo thật trong `results/raw/`. TV3 cần tự chạy trên VM để có minh chứng N18-007; task chưa được đánh dấu hoàn thành.

### N18-007 — sửa R1/R2 theo report review TV3 ngày 03/12/2026 (09/12/2026)

- Công cụ: Claude Code (phiên cloud, Linux container, Python 3.13, chạy bằng root, không có Mininet/Ubuntu VM). Yêu cầu: sửa theo `TV3_REPORT_VA_KE_HOACH_TICH_HOP_2026-12-03.md`, gói TV3-A.
- Nhánh `tv3/n18-007-baseline` được rebase lên main `3b53a5c`. Xung đột duy nhất là ở file log này, do cả hai bên cùng thêm nội dung cuối file; đã giữ cả hai.
- R1: chốt và kiểm lại `session_id/profile/config_hash` cùng số Apply trong audit trước/sau mỗi bước và trước summary; khi trạng thái đổi thì dừng, ghi `invalid`/`INVALID.json` và trả exit 1. R2: dùng try/finally cho bước iperf3, runner trả dict lỗi thay vì ném exception, có kiểm tra `cleanup_verified`.
- Đã chạy:
  - `python3 -m unittest tests.test_baseline -v`: 21/21 OK. Gồm 11 test mới: đổi profile/session/hash, status lỗi, A→B→A qua audit, client timeout, CLI JSON lỗi, server không listen, server thoát sớm, finish timeout. Tất cả dùng runner giả và dữ liệu tổng hợp.
  - `python3 measurement/baseline.py --dry-run`: exit 0.
  - Hai probe ở Phụ lục B của report: R1 trả rc=1 (trước đây rc=0); R2 có `server_finish_called=true`, log có pha iperf3, có raw server.
  - `python3 -m unittest discover -s tests`: 93 test, 8 skip, 1 lỗi `test_web_backend.BoundaryTests.test_user_writable_release_refused`. Lỗi này do môi trường: container chạy root và checkout thuộc root nên `assert_release` không báo lỗi như test chờ. Cùng test này đạt khi checkout main nằm dưới `/tmp` (thư mục cho mọi người ghi).
- **CHƯA XÁC MINH VM:** chưa chạy baseline A/B trên Ubuntu VM, chưa có raw thật trong `results/raw/`. Chưa tái hiện R1/R2 trên Mininet. Task chưa được đánh dấu hoàn thành.


## 09/12/2026 — P0-04: khôi phục và kiểm tra testbed trước pilot A/B

- Yêu cầu TV1 là kết nối VM, khôi phục OpenFlow và HTB nếu cần, chạy Verify với đủ tám hướng ping để bàn giao pilot. VM Ubuntu 24.04 ARM64 kernel `6.8.0-151-generic`, backend `429abff`. Năm file điều khiển/topology có cùng SHA-256 với checkout `3b53a5c`.
- UTM khởi động đúng VM, SSH retry đạt sau khi guest boot. Kiểm tra API và journal không có job hoạt động. `networkctl status` trả 1 ở lần đầu vì không còn socket. Đối chiếu OVS phát hiện bốn bridge tồn dư có DPID/cổng đúng mô hình, bảng rule trống và đã mất veth. Xóa đúng bốn bridge bằng một giao dịch OVSDB, exit 0, rồi khởi tạo profile A bằng network worker.
- Hai operation Start và Verify kết thúc `succeeded`. Verify `f2c8efc066ab41bf9ad5d7ccfa6eb52c` xác nhận 10 node/10 link, rule OpenFlow khớp ở bốn switch, đủ 8 hướng ping, mỗi hướng 3/3, 0% loss. `tc` đọc đúng namespace cho 20 đầu interface, đủ 8 đầu 25 Mbit/s và 12 đầu 100 Mbit/s, đúng delay/hàng đợi. Trình kiểm tra log gốc exit 0 sau khi xử lý output text của `tc class show`. Session profile A `f7b67584e9274618` được giữ lại, xác nhận worker sở hữu và 0 active command/job tại kiểm tra cuối.
- Minh chứng cục bộ trong `.local/runtime-checks/20261209T124230Z-tv1-pilot-nm3kcjp6`. Bàn giao TV2/TV3 bắt đầu pilot tại A, TV4 kiểm chứng. Chưa chạy lượt tải A/B hoặc thay trạng thái nghiệm thu E01/E02.

## 09/12/2026 — P0-04: đối chiếu kết quả pilot A/B do TV1 chạy

- Yêu cầu TV1 là kiểm tra log hai lượt đã chạy để bàn giao TV3/TV4. Đọc log từ VM qua SSH, không phát sinh lượt A/B mới. `pilot-A-125314` và `pilot-B-125636` cùng workload hash, 680/680 request OK mỗi lượt, 600 request trong cửa sổ 15 giây, cả bốn flow duy trì gần 10 request/s. Đối chiếu toàn bộ ID và kích thước request/response trong CSV với log hai server.
- `ovs-ofctl dump-ports` và delta counter rule Leaf 1 trong log thật xác nhận A đi qua Spine 1, B chia tĩnh theo nguồn c1/c2 qua hai spine. Audit Apply có xác nhận TV1 và Verify 8/8 ping. Kiểm tra lại `tc` sau B, 20 đầu interface khớp snapshot trước A. Script kiểm tra Python và đối chiếu bản ZIP theo SHA-256 trả mã 0.
- Gói bàn giao cục bộ `.local/runtime-checks/20261209T125314Z-pilot-review-AVkiOH/Nhom18-pilot-AB-2026-12-09-TV3-TV4.zip` gồm raw, audit, đối chiếu và checksum. Phạm vi là một cặp pilot trên VM TV1. Chưa chốt E08 hoặc nghiệm thu TV4, chưa có telemetry theo cửa sổ, PCAP hoặc ma trận đủ 24 lượt.

## 09/12/2026 — NetLab TV2 và baseline N18-007 TV3

- Yêu cầu TV1 là dùng NetLab làm giao diện chính, tích hợp các thay đổi đã bàn giao của TV2 và TV3, sửa các lỗi đã tìm thấy rồi cập nhật `main`. Nhập NetLab `79378a7` và baseline v2 `7619487`, giữ lịch sử commit. Sửa điều kiện hiển thị tải theo session/profile/hash và xác minh cổng iperf3 trả lỗi đúng nếu phép kiểm tra thất bại.
- Kiểm thử phần mã ở `3afdf0e`. Trên macOS, bộ Python 107 test, runner 5 test và Node 19 test đều đạt, mã thoát 0. Trên Ubuntu 24.04 ARM64, `python -m unittest discover -s tests` chạy 107 test đạt, mã thoát 0.
- Mở NetLab trên Chrome qua frontend cổng 8080, SSH tunnel cổng 18080 và backend VM đang chạy bản `429abff`. Kiểm tra được năm trang, sơ đồ profile B và thông báo khi lượt đã lưu thuộc phiên mạng khác. Mô phỏng cho c2 chọn Spine 1 ở A và Spine 2 ở B.
- Chạy `measurement/baseline.py --label tv3-netlab-v2` trong VM trên profile B. Lượt `20261209T132920262252Z-tv3-netlab-v2` trả mã 0. Bốn cặp đều ping 20/20 và iperf3 chạy xong, xác minh đã dọn cổng. Profile, session và hash giữ nguyên trong khi chạy. Đối chiếu SHA-256 của script trong log với bản đã kiểm thử.
- Ảnh và dữ liệu gốc giữ cục bộ ở `.local/runtime-checks/2026-12-09-netlab-integration`. Phạm vi xác minh gồm giao diện với API đang chạy và baseline chẩn đoán B. TV3 tiếp tục collector và phân tích A/B. TV4 nghiệm thu theo rubric với dữ liệu đo thực tế.

## 09/12/2026 — NetLab: rê chuột trên liên kết và trạng thái dữ liệu

- TV1 yêu cầu giữ bố cục NetLab, làm đường nối nổi rõ khi rê chuột và rút gọn ô Dữ liệu liên kết. Đường đang xem dày lên và giữ màu theo lớp hiển thị. Các đường khác mờ đi. Trạng thái “Lượt đo không khớp” giữ lý do đầy đủ trong tooltip và lớp tải liên kết.
- Trên macOS, `node --test tests/test_ui*.js` chạy 19 test đạt, mã thoát 0. Kiểm tra Chrome ở 1560 × 945 với API của Ubuntu VM profile B, mã thoát 0. Xác minh rê vào và ra khỏi liên kết, Tab và Escape, màu của lớp tải, trạng thái một dòng và hộp chi tiết nằm dưới hàng thẻ chỉ số. Ảnh trước và trong lúc rê chuột lưu cục bộ tại `.local/runtime-checks/2026-12-09-netlab-hover`.

## 10/12/2026 — TV3: collector, cảnh báo, khuyến nghị và Compare với NetLab

- TV1 yêu cầu nối số đo thật từng liên kết vào NetLab và chạy pilot A/B trước bộ 24 lượt. Runner thu counter đúng namespace, xác minh HTB hai đầu và OpenFlow. Provider xuất dữ liệu có nguồn và checksum. Luật pilot dùng 80% trong ba cửa sổ liên tiếp. Apply được xác nhận qua API.
- Lượt đầu đã thu 140 cửa sổ thật. Provider báo lỗi vì file summary ở thư mục chính không có khóa `evidence_dir`. Giữ raw lượt lỗi. Sửa cách tìm thư mục của runner và kiểm tra lại trên raw cũ. Đồng hồ guest lệch khoảng 9 giờ 26 phút sau khi mở VM, đã đối chiếu và chỉnh theo máy chủ lúc không có job trước khi chạy lại. Δt vẫn dùng monotonic.
- `sudo /usr/bin/python3 /opt/nhom18/current/scripts/verify-tv3-pilot.py --out <thư-mục-mới> --confirm-apply` trên Ubuntu 24.04 ARM64 trả mã 0. Mỗi profile 680/680 request OK và 140 cửa sổ của 10 link. A cảnh báo hai link của Spine 1 và gợi ý thử B. B dùng cả hai spine và không phát cảnh báo tại cùng tải. Compare HTTP 200. Release VM có SHA-256 của gói mã nguồn trong `.local/runtime-checks/2026-12-10-tv3-pilot/release.sha256`.
- `python -m unittest discover -s tests` chạy 114 test đạt trên macOS và Ubuntu. `node --test tests/test_ui*.js` chạy 19 test đạt trên macOS. Chrome dùng API thật và xác minh sơ đồ/cửa sổ chi tiết, cảnh báo và khuyến nghị A, trạng thái B, cùng Compare. Đã đối chiếu checksum raw trong gói bằng chứng. VM giữ profile B. Xem [kết quả pilot và lệnh tái lập](tv3-pilot.md). Phạm vi là một cặp, chờ TV4 nghiệm thu và bộ 24 lượt.

## 10/12/2026 — Sửa lỗi quá tải, khởi động lại testbed và bảo mật cục bộ

- TV1 yêu cầu kiểm tra hệ thống khi tải nặng, gặp lỗi, bị gián đoạn và bị tấn công, rồi sửa các lỗi tìm thấy. Công cụ là Claude Code, nhánh `claude/fix-overload-restart-security` từ `caea7af`. Chờ Codex review; TV3 xem lại phần khuyến nghị, TV2 xem lại runner.
- **Quá tải.** Client có yêu cầu hết hạn thoát mã 1, runner xem như tiến trình sập nên không gộp `requests.csv` và TV3 không xuất cảnh báo. Runner nay nhận kết quả của client nếu có `WORKER_RESULT_JSON` và luồng lỗi. Lượt vẫn là `FAILED`. Worker xuất số đo TV3 cho lượt `failed` đã đo hết cửa sổ. Compare vẫn chỉ nhận lượt thành công. Giao diện ghi rõ số liệu chỉ tính trên yêu cầu thành công, và thay "Đang chờ dữ liệu" bằng lý do.
- **Khởi động lại.** `networkctl start` tự xóa bốn bridge còn sót sau khi VM tắt đột ngột, chỉ khi DPID, fail_mode và cổng đúng mô hình và mọi interface đã mất. Sai một điều kiện thì không xóa gì. Điều kiện được đối chiếu với bản ghi bridge tồn dư ngày 09/12.
- **Bảo mật.** `python3 -m http.server` ở gốc repo trả HTTP 200 cho khóa SSH trong `.local/`. Thêm `scripts/serve-ui.py` chỉ phục vụ file giao diện và từ chối Host lạ; cập nhật bốn tài liệu. Năm kiểu dữ liệu sai từng gây HTTP 500 nay trả 401, 403 hoặc 422.
- Đã chạy trên macOS, mã thoát 0: `python -m unittest discover -s tests` 130 test, `workload/test_concurrency.py` 5 test, `node --test tests/test_ui*.js` 20 test.
- Mô phỏng 8 luồng × 10 yêu cầu/s qua proxy 25 Mbit/s với runner, client và server thật, phần `networkctl exec` được thay bằng lệnh chạy tại chỗ. Trước khi sửa: không có `requests.csv`, không có số liệu. Sau khi sửa: 514/1360 yêu cầu thành công, có `requests.csv` và đủ cửa sổ đo. Đây là mô phỏng, không dùng làm số liệu báo cáo.

### Thử trên Ubuntu VM và chuẩn bị đo chính thức

TV1 yêu cầu thử trên VM, sửa lỗi còn lại và xem hạ tầng đã sẵn sàng đo chưa. Claude Code cài bản chưa commit lên VM, có sao lưu dữ liệu cũ. Log và dữ liệu nằm ở `.local/runtime-checks/2026-12-10-vm-fix/`, không đưa lên Git. Mọi số dưới đây là **số thử**, không dùng làm số liệu báo cáo.

- **Mạng báo chạy nhưng đã mất luật.** Ubuntu tự cập nhật đã khởi động lại Open vSwitch, xóa luật và giới hạn băng thông. `status` nay trả `datapath_ok`; chạy tải và Apply bị từ chối khi mạng hỏng. Cấu hình needrestart ngăn cập nhật khởi động lại Open vSwitch, cập nhật bảo mật vẫn bật.
- **Gói rơi bị báo là 0.** Một lượt quá tải có 459 gói rơi ở hàng đợi nhưng số đo ghi 0. Collector nay đọc cả hàng đợi. Cảnh báo kèm tín hiệu hỗ trợ.
- **Quá tải 8 luồng × 10 yêu cầu/s:** lượt `failed`, 512/1360 yêu cầu thành công, vẫn có đủ số đo, cảnh báo và khuyến nghị. Lượt thường ngay sau đó đạt 680/680.
- **Tắt VM đột ngột giữa lượt:** sau khi bật lại, lượt chuyển `recovery_required`, xác nhận xong thì khởi động mạng thành công và tự dọn bốn bridge cũ.
- **Công cụ đo:** `scripts/run-matrix.py` và `analysis/summarize_matrix.py`. Đã chạy thử 1/2/4/8 luồng × A/B (8/8 đạt) và 8 luồng × A/B × 3 lần hai đợt. Đã thử ngắt giữa chừng rồi chạy tiếp.
- **Nhiễu khi đo:** hai đợt thử cho thấy VM thỉnh thoảng bị khựng, làm P95 của A lên 395 ms so với mức thường 185–219 ms. Thời gian khởi động tăng từ 5 lên 10 giây và lượt có yêu cầu gửi trễ quá 100 ms bị loại.
- **Sai sót của AI đã sửa:** một lần báo VM "đang chạy 6 lượt" trong khi công cụ đã dừng vì API chưa khởi động xong; kiểm tra log mới phát hiện. Bản công cụ đầu nhận cả lượt bị VM khựng là hợp lệ.
- **Chưa làm tại thời điểm đó:** 24 lượt chính thức; chạy trên máy của thành viên khác; Codex review.

## 10/12/2026 — Sửa theo review của Codex và đo chính thức

- Codex review PR #21 tại `d90dded` và nêu hai BLOCKER, hai MAJOR trong [tài liệu bàn giao](claude-final-technical-handoff.md). TV1 yêu cầu Claude Code sửa. Cả bốn lỗi đều đúng.

| Lỗi | Cách sửa | Commit |
|---|---|---|
| BLOCKER: bridge rỗng của lab khác trùng tên và DPID vẫn bị xóa | Ghi dấu sở hữu khi tạo bridge, thiếu dấu thì không xóa | `aeb22f8` |
| BLOCKER: Compare từ chối cặp nhưng công cụ vẫn báo thành công | Ghi từng cặp vào manifest, kiểm tra lại khi tổng hợp, không xuất bảng khi chưa đạt | `0d2990a` |
| MAJOR: quy lượt gửi trễ cho VM khi chưa có căn cứ | Chỉ ghi điều quan sát được, thêm đồng hồ độc lập | `0d2990a` |
| MAJOR: luật một tín hiệu, cộng gói rơi ngoài cửa sổ cảnh báo | Luật v2: xác nhận bằng phản hồi hoặc goodput trong đúng cửa sổ, liên kết và chiều | `48fed06` |

- Phát hiện thêm khi chạy: thông báo từ chối khởi động không nêu lý do (`43d78dc`); tiến trình mạng từ chối kết nối khi dồn dập, làm một lượt mất số đo (`41f9919`).
- **Đã xác minh VM:** cài từ clone sạch, 173 test, verify-network, edge, rollback, tắt VM đột ngột và vòng vận hành. Đo 24/24 lượt, 12/12 cặp. Chi tiết và commit của từng phép thử: [qa-handoff.md](qa-handoff.md).
- **Sai sót của AI đã sửa:** bản đầu của đoạn lấy lý do lỗi dùng sai định dạng log nên không hiện gì, chỉ lộ ra khi chạy thật trên VM.
- **Chưa làm:** Codex re-review, TV4 nghiệm thu, chạy trên máy thành viên khác, thao tác NetLab với VM thật.

## 10/12/2026 — Kiểm chứng lại trước khi giao sáu mục QA

- Yêu cầu của TV1 là giao Claude Code các mục 7, 13, 20, 23, 24 và 25, kèm xác nhận phần kỹ thuật đã có minh chứng.
- Codex đối chiếu PR #21 tại `81eac4f`. Trên macOS, chạy 173 bài Python, 5 bài concurrency và 20 bài frontend, exit 0. Kiểm tra checksum của 916 tệp raw, tái tạo tám tệp bảng/tóm tắt khớp bản đã công bố và xác nhận 24 lượt hợp lệ, 12 cặp Compare đạt.
- Đọc VM qua SSH và đối chiếu manifest với gói GitHub. SHA-256 trùng khớp. Bản đo chính thức là `43d78dc`. VM đang cài `41f9919`, API ready HTTP 200.
- Phạm vi chạy thử, tiêu chí nhận minh chứng và run ID chính thức cho demo được ghi ở [bản giao sáu mục](claude-qa-closeout.md), commit `a484b54`. Claude còn thực hiện sáu mục đã giao. TV4 kiểm chứng độc lập trước khi TV1 duyệt merge.

## 10/12/2026 — Sửa theo lần review thứ hai và làm sáu mục QA

- TV1 yêu cầu Claude Code đọc kết quả Codex review lại bản `81eac4f` và làm tiếp. Claude Code gọi Codex CLI trên một bản clone riêng; Codex kết luận **REQUEST CHANGES** với hai BLOCKER, bốn MAJOR, một MINOR ([toàn văn](../evidence/qa/2026-12-10/codex-re-review-81eac4f.md)). Cả bảy đều đúng.

| Phát hiện | Cách sửa | Commit |
|---|---|---|
| BLOCKER: kiểm tra bridge rồi xóa theo tên, có kẽ hở | Xóa theo UUID trong một giao dịch OVSDB, bị từ chối nếu bản ghi đã đổi | `e48cda7` |
| BLOCKER: bảng kết quả tự ghép cặp lại theo nhãn | Đối chiếu nhãn với kế hoạch, bảng chỉ dùng cặp đã kiểm tra | `acdaaa4` |
| MAJOR: `--resume` mất khóa và mất cặp đã đạt | Giữ khóa khi chưa rõ kết quả, kiểm tra phiên trước khi ghi | `acdaaa4` |
| MAJOR: HTTP 503 làm đo lại lượt tốt | Chỉ đo lại khi Compare xác nhận cặp không tương thích | `acdaaa4` |
| MAJOR: tín hiệu nghẽn sai chiều, sai cửa sổ | Luật v3: mỗi chiều dùng mốc gửi và nhận của chính nó | `caa86a6` |
| MAJOR: gói rơi ở đầu bên kia không kiểm tra thời gian | Đối chiếu đồng hồ và `ifindex`, không rõ thì để trống | `caa86a6` |
| MINOR: tài liệu QA kết luận quá dữ liệu | Sửa phần giới hạn | commit tài liệu này |

- Sáu mục QA trong [claude-qa-closeout.md](claude-qa-closeout.md) đã làm trên VM; kết quả ở [qa-handoff.md](qa-handoff.md).
- **Đã xác minh:** tái hiện hai kịch bản ghép sai của Codex trên dữ liệu thật: mã cũ exit 0, mã mới exit 2. Cố ý làm hỏng chín chỗ trong mã mới, test bắt được tám; chỗ còn lại là một điều kiện thừa. Trên VM: 185 test, tranh chấp bridge trên Open vSwitch thật, tắt đột ngột, ngắt và tiếp tục.
- **Sai sót của AI đã sửa:** kịch bản demo ghi sai vị trí nút Bỏ qua và Apply, chỉ lộ ra khi chạy trên giao diện thật. Một lần gom minh chứng báo 5 test lỗi do gọi `sudo` lồng nhau; chạy lại bằng tài khoản thường thì đạt.
- **Demo NetLab do Claude Code thao tác** theo yêu cầu của TV1, bằng một token thử tạo riêng rồi hủy. Đây không thay cho phần TV4 tự kiểm tra.
- **Chưa làm:** Codex review bản sửa lần hai, TV4 nghiệm thu, chạy trên máy thành viên khác.

## 11/12/2026 — Sửa hai điểm ở lần review thứ ba

- Codex kiểm tra `b2bc368`, xác nhận lại số liệu (916 tệp, 24 lượt, 12 cặp) và nêu hai điểm P2. TV1 yêu cầu Claude Code kiểm tra và sửa. Cả hai đều đúng.

| Điểm | Cách sửa |
|---|---|
| `--resume` báo hoàn tất khi tệp Compare đã mất hoặc sai checksum | Trước khi giữ cặp `ready`, kiểm tra checksum và luật ghép cặp như bước tổng hợp. Không đạt thì hỏi lại Compare; chưa hỏi được thì exit 1 |
| Script QA cần `vmapi` nằm ngoài repo | Đưa helper và bốn script QA vào `scripts/qa` |

- **Đã xác minh trên macOS:** tái hiện cả hai ca trước khi sửa (exit 0 dù tệp hỏng), sau khi sửa tệp được khôi phục đúng. 190 test Python, 5 bài concurrency, 20 bài frontend đạt. Bảng số liệu dựng lại không đổi.
- **Đã xác minh trên Ubuntu VM**, bản `e80c6fa`: 190 test, bốn script QA và ca xóa, sửa tệp Compare rồi `--resume` đều đạt. Minh chứng: [2026-12-11](../evidence/qa/2026-12-11/). Trong mục 7, hai lượt bị loại vì gửi trễ quá 100 ms rồi được đo lại; lúc đó Mac đang cài Windows trong một máy ảo khác.
- **Can thiệp trên máy:** VM không khởi động được vì thư mục dự án đã bị dời và UTM mất quyền đọc `seed.iso`. Theo yêu cầu của TV1, Claude Code chọn lại tệp đó trong UTM, không đổi quyền riêng tư của macOS.
- **Chưa làm:** Codex review lại, TV4 nghiệm thu, chạy trên máy thành viên khác.

### Tự kiểm tra lại hai sửa đổi trên

- TV1 yêu cầu Claude Code xem lại hai chỗ vừa sửa. Claude làm hỏng bản sao dữ liệu chính thức theo nhiều cách và thấy sửa lần đầu **chưa đủ**: khi mất hoặc sửa `requests.csv`, bộ đếm hay `metrics.json`, `--resume` vẫn báo hoàn tất dù bước tổng hợp từ chối. Không có số liệu nào sai.
- **Cách sửa (`85480c2`):** `run-matrix.py` gọi chính bộ kiểm tra của `summarize_matrix.py` trước khi báo hoàn tất. `--resume` bị ngắt giữa chừng không còn giữ `complete=true` cũ.
- **Đã xác minh:** 192 test trên macOS và Ubuntu VM; bảy cách phá mã đều bị test bắt; [bảy ca trên Ubuntu VM](../evidence/qa/2026-12-11/resume-85480c2/damaged-files.log) đều đúng; bảng số liệu dựng lại không đổi.
- **Lần chạy không dùng được:** lần thử đầu trên VM có một ô bị loại cả ba lần vì Mac quá tải, nên kết quả bị bỏ và chạy lại sau khi ma trận đủ ô.
- **Chưa làm:** Codex review lại.


## 12/12/2026 — Chốt QA và bàn giao kỹ thuật

- TV1 yêu cầu Codex hoàn tất các mục còn lại, gồm kiểm thử tích hợp, tái lập trên máy độc lập và gói trình bày. Phần biên soạn báo cáo thuộc nhóm.
- Codex chạy lại resume `9ef444e` sau khi khởi động lại Ubuntu. Kết quả 7/7, 4 ô, 2 cặp, exit 0. Kiểm tra hash của dữ liệu chính thức và tái tạo tám tệp bảng. [Chỉ mục QA](qa-handoff.md)
- Codex chạy NetLab bằng Chrome/Playwright và đối chiếu bằng hai run ID cùng bản ghi cấu hình. Verify đạt 8/8. [Minh chứng](../evidence/qa/2026-12-12/netlab/)
- Trên Ubuntu do GitHub cấp, cài sạch phát hiện worker từ chối release khi thư mục cha có quyền ghi nhóm/khác hoặc cache Python không đạt kiểm tra quyền. Sửa tại `a3c01eb`. Cài lại trên Ubuntu VM của nhóm, thử edge-case và rollback, chạy 195 bài Python và 5 bài concurrency. [Kết quả Ubuntu](../evidence/qa/2026-12-12/ubuntu-checks.json)
- Lượt đầu trên macOS bị sandbox chặn mở cổng loopback. Sau khi cấp quyền loopback, 5 bài concurrency và 20 bài frontend đều đạt. Bộ 195 bài Python chạy với 9 bài bỏ qua theo điều kiện môi trường.

- Tái lập `a3c01eb` trên Ubuntu x86_64 được GitHub cấp. Setup, Verify, smoke, probe, operator, PCAP và resume đều thành công. Log xác thực ghi tác nhân là GitHub Actions do Codex khởi chạy. [Minh chứng](../evidence/qa/2026-12-12/hosted-ubuntu/)

- Codex bắt tám PCAP TCP/8000 tại hai client và hai spine trên bản `a3c01eb`, đối chiếu SHA-256, Ethernet/IPv4/TCP và hai run ID, rồi dọn đúng phiên QA. [Đối chiếu giao thức](../qa/protocol-capture.md)

### Dọn nhánh sau khi gộp QA

- TV1 yêu cầu gộp toàn bộ các nhánh vào `main` rồi dọn các nhánh đã gộp. Codex giữ lịch sử của nhánh QA, chuyển workflow tái lập Ubuntu sang chạy thủ công và giữ nguyên bản phát hành dùng để tái lập (`a3c01eb`).
- Kiểm tra cấu hình YAML, cú pháp Bash của từng bước và `git diff --cached --check` trên macOS. [Lượt tái lập Ubuntu trước khi đổi cách kích hoạt](https://github.com/Linhlss/Nhom18_HTMMT/actions/runs/48933504204)

### Cập nhật README chính

- TV1 yêu cầu cập nhật README sau khi gộp các nhánh vào `main`. Codex đối chiếu hướng dẫn cài VM, kết nối NetLab, ma trận A/B, workflow tái lập Ubuntu và các issue đang mở trên GitHub.
- Xác minh 34 liên kết nội bộ, kiểm tra cú pháp các đoạn Bash và chạy thử máy chủ giao diện trên localhost. Trang NetLab trả HTTP 200 và có hộp kết nối backend.


## 15/12/2026 — Chỉnh báo cáo theo góp ý giảng viên

- TV1 yêu cầu hai agent làm việc độc lập. Agent soạn sửa hai chương theo góp ý của giảng viên, chuẩn hóa thuật ngữ, rút nội dung lặp và thêm Kết luận riêng. Các bảng số liệu và nhận định định lượng vẫn chờ TV2 và TV3 bàn giao.
- Agent rà soát đọc toàn bài và yêu cầu sửa những chỗ mô tả quá mức về phát hiện nghẽn, Apply và khôi phục, trình bày các ca kiểm thử và bố cục nhóm hình. Agent này kiểm tra lại và duyệt bản đã sửa.
- Kiểm tra bản phát hành báo cáo trên macOS bằng pdfLaTeX và XeLaTeX. Hai bản dựng đều có 61 trang, mỗi chương có năm mục, Kết luận đứng trước Tài liệu tham khảo. Không có tham chiếu thiếu hoặc hộp vượt lề. Ba ảnh trong báo cáo khớp SHA-256 với ảnh gốc. [Minh chứng NetLab](../evidence/qa/2026-12-12/netlab/)

## 16/12/2026 — Minh họa và biên dịch báo cáo

- TV1 duyệt hai bản minh họa và yêu cầu đưa vào LaTeX, đồng bộ hình còn lại, giữ TikZ ở các sơ đồ kỹ thuật cần nhãn chính xác.
- Codex chèn năm hình PDF vector kèm nguồn SVG, phóng to năm sơ đồ TikZ và giữ bốn ảnh kiểm thử NetLab. Đối chiếu các bảng, ảnh minh chứng, trang bìa và Kết luận với bản đang sửa trên máy.
- Biên dịch bằng pdfLaTeX và XeLaTeX trên macOS. Cả hai tạo PDF A4 63 trang với 14 mục trong Danh sách hình, không có tham chiếu chưa xác định hoặc hộp tràn lề.

- TV1 yêu cầu mở rộng Hình 4. Codex bổ sung máy gửi, các gói trong bộ đệm, cổng ra, máy nhận và nhánh hủy gói. Hình rộng 16,7 cm trong LaTeX. Bản pdfLaTeX A4 có 64 trang, Hình 4 ở trang 17.
- TV1 yêu cầu tăng màu Hình 4. Codex phân biệt ba luồng bằng xanh lam, xanh ngọc và tím, dùng vàng cho liên kết dung lượng C và cam đỏ cho nhánh hủy gói. Bản pdfLaTeX vẫn có 64 trang, Hình 4 ở trang 17.
- TV1 chọn phương án 2 cho Hình 4 sau khi xem ba bản thử trong LaTeX. Codex thay nguồn SVG và PDF vector bằng bản switch có ô phóng đại cổng ra. Bản pdfLaTeX có 64 trang, Hình 4 ở trang 17.

## 20/12/2026 — N18-SLIDE-P1, phần mở đầu báo cáo HUST

- Yêu cầu của TV1 là kể lại Phần 1 từ một vấn đề vận hành cụ thể, sau đó mới giới thiệu giải pháp, câu hỏi nghiên cứu và phạm vi.
- Codex biên tập Phần 1 trong bản trình chiếu HUST và soạn lời trình bày. Đối chiếu tình huống giả định với báo cáo mục 2.1, ba câu hỏi với ma trận chính và số đo về tải lệch tại Google với [Qureshi và cộng sự, SIGCOMM 2022, mục 2.1, Hình 1](https://doi.org/10.1145/3544216.3544226). Dùng lại hai hình của nhóm trong thư mục assets của slide.
- Trên macOS, compile_latex.py với TeX Live và pdfLaTeX trả mã 0. PDF có 27 trang. Kiểm tra bằng pdftoppm, pypdf và Pillow trả mã 0. Đã đọc lại trang 2–10, kiểm tra mục lục, liên kết nguồn và so sánh ảnh với bản cũ. Từ Phần 2 đến hết, chỉ vùng số trang thay đổi. Không chạy thử nghiệm mạng mới. Bàn giao TV1 trình bày và TV4 đối chiếu.

## 20/12/2026 — N18-SLIDE-P2, thiết kế thực nghiệm trong bản trình chiếu HUST

- Yêu cầu của TV1 là tiếp nối câu chuyện ở Phần 1 và giải thích lý do chọn cách sinh tải, đo và đối chiếu A/B.
- Codex biên tập Phần 2 của bản LaTeX và PDF, kèm lời trình bày cho TV2. Mốc 250 ms là ví dụ minh họa. Đối chiếu phương pháp với Chương 2 của báo cáo, lịch gửi trong workload/client.py, cách phân luồng trong workload/runner.py và quy tắc trong scripts/run-matrix.py.
- Trên macOS, Python kiểm tra số mẫu, tải phản hồi dự kiến và số lượt từ results/matrix-final/{attempts,summary,pairs}.csv, mã 0. Có 26 lượt chạy, 24 lượt hợp lệ và 12 cặp A/B. Không chạy lại thí nghiệm mạng hoặc thay đổi dữ liệu gốc.
- compile_latex.py với TeX Live và pdfLaTeX, pdftoppm, kiểm tra pypdf/Pillow và cmp đều trả mã 0. PDF 28 trang. Đã xem các trang nội dung 11–15. So sánh ảnh cho thấy trang 1–10 giữ nguyên và từ Phần 3 chỉ thay đổi số trang. Bàn giao TV2 trình bày, TV1 và TV4 đối chiếu.

## 20/12/2026 — N18-SLIDE-P3/P4, giám sát, phân tích và kiểm chứng

- TV1 yêu cầu tiếp nối Phần 2, giải thích lý do chọn các tiêu chí nghi nghẽn, phân tích kết quả theo từng câu hỏi nghiên cứu và trình bày lại Phần 3–4. Codex cập nhật bản LaTeX, PDF và lời trình bày riêng cho TV3, TV4 trong thư mục HUST_FRC.
- Trên macOS, python3 analysis/summarize_matrix.py với thư mục raw của nhom18-matrix-final và đầu ra tạm riêng trả mã 0. cmp xác nhận 7 CSV và report.md khớp với kết quả đã lưu. python3 -B -m unittest discover -s tests -p test_detect.py -q chạy 16 kiểm thử, mã 0. Đọc lại các lượt hợp lệ để kiểm tra thời gian tại máy chủ, phần dư, số gói rơi và số cửa sổ. Đối chiếu luật với docs/thresholds.md, measurement/detect.py, các ca biên, PCAP và ảnh NetLab ngày 12/12. Phép thử tải bổ sung lấy từ Chương 2 của báo cáo.
- compile_latex.py với TeX Live và pdfLaTeX, pdftoppm, kiểm tra Python với pypdf và Pillow, cmp đều trả mã 0. PDF có 30 trang. Ảnh trang 1–16 khớp bản trước ở chiều rộng 900 px. Đã xem các trang thay đổi và kiểm tra liên kết trong hai tệp lời trình bày.
- Không chạy mới trên VM hay thay đổi dữ liệu gốc. Luật v3 phân tích lại dữ liệu đã đo với v2, chưa có đánh giá độc lập trên tập mới. Bàn giao TV3/TV4 trình bày và TV1 đối chiếu.

## 20/12/2026 — N18-SLIDE-SHORT, rút gọn bài trình bày HUST

- TV1 yêu cầu rút bớt slide và chốt bằng kết luận, hạn chế và hướng phát triển ngay trước tài liệu tham khảo.
- Codex rút bản LaTeX và PDF từ 30 xuống 26 trang. Gộp phần chọn cặp đo, kết quả RQ3 và kiểm chứng khuyến nghị. Chuyển phép thử tải bổ sung vào phần phản biện. Đồng bộ lời trình bày Phần 2–4. Trang 24 chốt kết quả, giới hạn và hướng kiểm chứng dựa trên Chương 2 của báo cáo. Trang 25 là tài liệu tham khảo.
- Trên macOS, compile_latex.py với TeX Live và pdfLaTeX, pdftoppm, kiểm tra Python với pypdf và Pillow, cmp và pdfinfo trả mã 0 sau khi phân biệt liên kết DOI với đường dẫn nội bộ. Kiểm tra trang gộp, thứ tự các phần, liên kết trong lời nói và so sánh ảnh các trang giữ nguyên. Không thay đổi phép đo hoặc chạy lại VM. Bàn giao TV1–TV4.

## 20/12/2026 — N18-SLIDE-24, bản trình chiếu và kịch bản chung

- TV1 yêu cầu thực hiện các đề xuất sau rà soát, rút từ 26 xuống 24 trang và viết lời trình bày đầy đủ cho bốn thành viên trong một tệp.
- Codex biên tập nội dung trong thư mục HUST_FRC. [Bản LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex) và [PDF 24 trang](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) vào thẳng tình huống ngân hàng sau mục lục. [Sơ đồ kiến trúc](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Du_phong/Kien_truc_NetLab.pdf) được xuất riêng từ cùng nguồn với cờ SoDoNetLab. [Kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md) thay bốn tệp Loi_trinh_bay_Phan_1.md đến Loi_trinh_bay_Phan_4.md, có câu chuyển và phần phản biện.
- Trên macOS, chạy compile_latex.py với TeX Live và pdfLaTeX cho bản chính, mã 0. Ở lần xuất riêng đầu tiên, trình biên dịch tự chọn tệp chính nên pdfinfo tìm tệp dự phòng trả mã 1. Chạy pdflatex trực tiếp hai lần cho sơ đồ, mã 0. pdfinfo, pdftoppm và cmp trả mã 0. Đã xem ảnh các trang, đối chiếu mục lục, trang kết luận 22, tài liệu tham khảo 23 và cảm ơn 24. Không thấy lỗi tràn khung trong nhật ký biên dịch.
- Kiểm tra Python với pypdf, CSV và JSON. Lần kiểm tra dữ liệu gốc theo tên ô chọn nhầm lượt lỗi r3-A-f8, mã 1. Chuyển sang đối chiếu run_id của từng lượt hợp lệ, bao gồm lượt chạy lại. Kiểm tra cuối trả mã 0 cho các tệp đã bàn giao, 24 mục lời nói, 19 liên kết cục bộ, 12 cặp, chênh lệch P95, thời gian máy chủ, phần dư, gói rơi và số đo demo riêng. Dữ liệu đối chiếu nằm trong results/matrix-final, results/raw/nhom18-matrix-final và evidence/qa/2026-12-12.
- Không thay đổi mã nguồn hệ thống, dữ liệu gốc hay chạy lại mạng trên VM. Chưa đo thời lượng nói thực tế của nhóm. Bàn giao Linh trang 1–7, Hải 8–12, Duy 13–18 và Hiếu 19–24.

## 20/12/2026 — N18-SLIDE-NETLAB, ảnh thực nghiệm trong bài trình chiếu

- TV1 yêu cầu đưa ảnh chụp NetLab vào đúng bước nghiên cứu, giữ 24 trang và cập nhật kịch bản chung cho bốn thành viên.
- Trong HUST_FRC, Codex cập nhật [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [bản trình chiếu](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Thư mục assets nhận thêm 02-luot-A.jpg, 10-tu-choi-cap-khac-cau-hinh.jpg, 12-so-sanh-cap-chinh-thuc.jpg và 07-verify-b.png. Dùng lại 03-recommendation-a.png và 09-compare.png. Tất cả ảnh giữ nguyên, LaTeX giới hạn vùng hiển thị để người nghe đọc được chi tiết.
- Trang 5, 8, 12 dùng [ảnh ngày 10/12](../evidence/qa/2026-12-10/closeout/netlab/). Phân biệt thời lượng minh họa 15 giây với 30 giây đo chính thức và ca kiểm tra ghép sai với hai lượt phải chạy lại. Trang 13, 19, 21 dùng [ảnh ngày 12/12](../evidence/qa/2026-12-12/netlab/). Cặp kiểm chứng riêng có P95 giảm 47,4%. Kết luận của ba cặp 8 luồng trong ma trận chính vẫn là 51,75%.
- Trên macOS, compile_latex.py với TeX Live và pdfLaTeX, pdfinfo, pdftoppm và cmp trả mã 0. Bản dựng đầu tràn nội dung trang 5, đã điều chỉnh và kiểm tra lại bản cuối, không còn cảnh báo tràn khung. Lần đối chiếu đầu với ảnh JPEG do pypdf xuất lại trả mã 1 do thư viện mã hóa lại ảnh. Kiểm tra bằng python3 trên luồng JPEG gốc và dữ liệu RGB của PNG trong PDF trả mã 0. Kiểm tra 24 trang, 25 liên kết nội bộ, lời thoại của bốn người, số liệu và ảnh trình chiếu trước/sau. Chỉ trang 5, 8, 12, 13, 19, 20, 21 và 23 thay đổi. Không sửa dữ liệu gốc, không chạy lại VM. Bàn giao TV1–TV4, chưa kiểm tra trên máy chiếu tại lớp.

## 20/12/2026 — N18-SLIDE-DIVIDERS, khôi phục trang ngăn cách

- TV1 yêu cầu giữ trang ngăn cách và loại chúng khỏi bộ đếm. Codex cập nhật Nhom18_Slide_Bao_Cao_HUST.tex, PDF tương ứng và Kich_ban_trinh_bay_Nhom18.md trong HUST_FRC. Trước mỗi phần có một trang HUST ẩn số, mang nhãn PDF riêng. Tổng cộng 24 slide chính, 28 trang vật lý. Các liên kết của bốn thành viên mở trang PDF 1, 10, 16 và 23.
- Trên macOS, compile_latex.py với TeX Live và pdfLaTeX, pdftoppm, pdfinfo, cmp và python3 với pypdf và Pillow đều trả mã 0. Đối chiếu nhãn PDF, số Beamer, liên kết, 6 ảnh NetLab và ảnh kết xuất của 24 slide so với bản trước. Chỉ tiêu đề 8, 13, 19 bỏ tiền tố số phần đã có trên trang ngăn cách. Bàn giao TV1–TV4. Một số trình đọc PDF có thể hiển thị tổng số trang vật lý là 28. Chưa thử trên máy chiếu.

## 22/12/2026 — N18-SLIDE-PROTOTYPE, trình bày quy trình vận hành NetLab

- TV1 yêu cầu biên tập toàn bộ bài trình chiếu và kịch bản chung của bốn người theo câu chuyện sản phẩm, mô tả rõ chức năng, đầu vào và đầu ra ở trang 5. Giữ 24 slide chính cùng bốn trang ngăn phần không đánh số.
- Codex cập nhật [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [bản PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Bổ sung bản sao nguyên gốc của [ảnh chặn Apply khi đang có tải](../evidence/qa/2026-12-12/netlab/08-apply-during-run.png) vào assets. Trang 5 và 20 cùng dùng ca ngày 12/12. Trang 17 giải thích khi nào khuyến nghị xuất hiện từ riêng lượt A. Trang 18 nêu giới hạn đổi cấu hình. Trang 21 và 22 dùng ba cặp 8 luồng trong thí nghiệm chính ngày 10/12.
- Đối chiếu đề cương, docs/thresholds.md, measurement/detect.py, measurement/tv3_provider.py và topology/runtime.py. Kiểm tra quan sát về tải lệch trong [PLB, mục 2.1 và Hình 1](https://doi.org/10.1145/3544216.3544226). Dùng dữ liệu gốc trong results/raw/nhom18-matrix-final, results/matrix-final và evidence/qa/2026-12-12. Không sửa mã hệ thống, dữ liệu gốc hay chạy lại VM.
- Trên macOS, hai lần biên dịch tạm trả mã 1 do lệnh xuống dòng và khoảng trắng trong lệnh định dạng. Sau khi sửa, python3 scripts/compile_latex.py với TeX Live và pdfLaTeX trả mã 0, không có cảnh báo tràn khung. pdfinfo, pdftoppm, cmp và các lệnh kiểm tra python3 cuối trả mã 0. Đã xem đủ 28 trang kết xuất, đối chiếu bộ đếm 24 slide, 4 nhãn ngăn phần, 4 liên kết mục lục, 7 ảnh gốc, 24 mục lời nói, 23 câu phản biện và 29 liên kết nội bộ trong kịch bản. Kiểm tra dữ liệu 26 lượt, 12 cặp hợp lệ, thời gian theo yêu cầu, gói rơi, luật v2/v3, PCAP và ca giao diện riêng.
- Bàn giao Linh 1–7, Hải 8–12, Duy 13–18, Hiếu 19–24. Thời gian dự kiến 19 phút 45 giây theo 210 tiếng/phút, chưa bấm giờ thực tế hay thử trên máy chiếu tại lớp.

## 22/12/2026 — N18-SLIDE-RQ, câu hỏi nghiên cứu và quy mô thử nghiệm NetLab

- TV1 yêu cầu làm rõ trọng tâm của ba câu hỏi, lý do xây dựng nguyên mẫu, phạm vi, đầu vào, đầu ra và quy mô dữ liệu. Hai trang cần rà soát ban đầu là 6 và 7.
- Codex đã biên tập [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [bản PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Trang 5 nối từng câu hỏi với chức năng cần xây dựng. Trang 6 dùng ảnh Giám sát ngày 12/12 để trình bày đầu vào, xử lý, đầu ra và quyền xác nhận của kỹ sư. Trang 7 mô tả dữ liệu thí nghiệm chính ngày 10/12. Trang 10 ghép sơ đồ đường đi với bảng phân bố luồng để giải thích đối chứng một luồng. Trang 9 và 20 đổi lời dẫn, tham chiếu.
- Kiểm tra bằng python3 với CSV và JSON trên macOS, mã 0. Dùng run_id của [24 lượt hợp lệ](../results/matrix-final/summary.csv) để đọc requests.csv, workload-config.json và telemetry.json trong thư mục `nhom18-matrix-final/runs/` của [gói nhật ký gốc](../results/raw/nhom18-matrix-final.tgz). Ghi nhận 13.500 mã yêu cầu riêng biệt nhận đủ phản hồi, mỗi cấu hình 6.750, loại 4.500 yêu cầu khởi động. Mỗi lượt có 29 khoảng đo trên 10 liên kết, tổng 6.960 mẫu đo cả hai chiều. Kiểm tra [26 lượt đã chạy](../results/matrix-final/attempts.csv), [12 cặp A/B](../results/matrix-final/pairs.csv), chỉ số RQ1–RQ3, cảnh báo, điều kiện đề xuất và ví dụ giao diện riêng ngày 12/12. Không sửa mã hệ thống hay dữ liệu gốc. Không chạy lại mạng trên VM.
- Trên macOS, python3 scripts/compile_latex.py với TeX Live và pdfLaTeX, pdfinfo, pdftoppm và cmp đều trả mã 0. Lần kiểm tra liên kết bằng python3 đầu tiên trả mã 1 vì kịch bản liên kết tới một thư mục. Đã thay bằng tệp yêu cầu và số đo liên kết của một lượt cụ thể. Kiểm tra cuối bằng python3 với pypdf và Pillow trả mã 0 cho 24 slide, 4 trang ngăn phần không đánh số, 4 liên kết mục lục, 7 ảnh NetLab gốc, 24 mục lời nói, 26 câu dự phòng và 32 liên kết nội bộ. So sánh ảnh kết xuất trước và sau cho cả 28 trang, chỉ các slide 5, 6, 7, 9, 10 và 20 thay đổi. Đã xem lại các trang thay đổi. Không có cảnh báo tràn khung ở bản cuối.
- Bàn giao Linh 1–7, Hải 8–12, Duy 13–18 và Hiếu 19–24. Ước tính lần lượt 5 phút 15 giây, 4 phút 45 giây, 5 phút 15 giây và 4 phút 45 giây, tổng 20 phút. Chưa bấm giờ thuyết trình thực tế hoặc kiểm tra trên máy chiếu.

## 22/12/2026 — N18-SLIDE-SCOPE-IO, phạm vi mô phỏng trước phần giới thiệu sản phẩm

- TV1 yêu cầu đảo trang 6 và 7, gộp đầu vào và đầu ra với phạm vi, giải thích nguồn dữ liệu, nội dung mô phỏng và số máy tương ứng. Codex đã cập nhật [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Trang 6 giải thích lưu lượng tra cứu trợ lý AI do NetLab tự sinh cho ngân hàng giả định. Trang 7 dùng màn hình Giám sát, còn trang 20 đối chiếu đúng lượt ở trang 7.
- Đối chiếu đề cương, Chương 2, [đặc tả tải](workload-spec.md), [kế hoạch đo](experiment-plan.md), topology/model.py, workload/client.py và workload/runner.py. Trên macOS, python3 verify_traffic.py và python3 facts.py trong thư mục tạm trả mã 0. Kiểm tra theo run_id, cặp máy, cổng TCP, số luồng, số bản tin trong [24 lượt hợp lệ](../results/matrix-final/summary.csv), ví dụ lượt A tám luồng trong [gói dữ liệu gốc](../results/raw/nhom18-matrix-final.tgz) (`nhom18-matrix-final/runs/r1-A-f8/raw/requests.csv`), và [ca giao diện riêng ngày 12/12](../evidence/qa/2026-12-12/netlab/browser-result.json). Hai máy khách ảo mở bốn kết nối mỗi máy ở tám luồng, mỗi máy gửi 600 yêu cầu trong 30 giây đo. Tổng số yêu cầu bằng trường hợp giả định 1.200 máy trạm gửi đúng một lần trong 30 giây. Phép quy đổi chỉ minh họa số yêu cầu. Nhóm chưa đo với 1.200 thiết bị cùng kết nối.
- python3 scripts/compile_latex.py với TeX Live và pdfLaTeX, pdfinfo, pdftoppm, cmp, python3 timing.py và python3 check.py đều trả mã 0. Đã chỉnh lại khoảng cách sau khi thấy chữ sát chân trang trên bản nháp. Kiểm tra bản cuối không có cảnh báo tràn khung. So sánh ảnh cả 28 trang, chỉ các slide 6, 7 và 20 thay đổi. Đã xem lại ba trang này và kiểm tra 24 số slide, 4 trang ngăn phần, liên kết mục lục, 7 ảnh gốc, 24 mục lời nói, 28 câu phản biện và 34 liên kết cục bộ.
- Bàn giao TV1 Linh 1–7, TV2 Hải 8–12, TV3 Duy 13–18, TV4 Hiếu 19–24. Tổng ước tính 20 phút theo 210 tiếng/phút, chưa bấm giờ thực tế. Không sửa mã hệ thống, không thay dữ liệu gốc hay chạy lại mạng trên VM.

## 22/12/2026 — N18-SLIDE-LOAD-25, căn cứ chọn bốn mức tải

- TV1 yêu cầu bỏ phép quy đổi tải thành số máy trạm và giải thích lựa chọn 1, 2, 4, 8 luồng theo dung lượng 25 Mbit/s. Mục này thay thế cách giải thích quy mô của N18-SLIDE-SCOPE-IO. Codex cập nhật [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [bản PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Lời trình bày trang 6, 10, 13 và các câu phản biện phân biệt tải phản hồi dự kiến với mức sử dụng cổng đo được. Con số 1.200 trong kịch bản chỉ còn dùng để đếm yêu cầu trong 30 giây đo ở tám luồng.
- Đối chiếu [kế hoạch đo](experiment-plan.md), topology/model.py, [bảng 24 lượt](../results/matrix-final/summary.csv), [số liệu tổng hợp](../results/matrix-final/aggregate.csv) và các tệp workload-config.json, requests.csv, telemetry.json theo run_id. Tỷ lệ dự kiến tại trang 6 tính bằng số luồng nhân 5 phản hồi/giây nhân 65.536 byte nhân 8 bit/byte rồi chia cho 25.000.000 bit/s. Kết quả là 10,5%, 21,0%, 41,9% và 83,9%. Cột Spine 1 trang 13 giữ số đo cổng trên A lần lượt là 10,53%, 21,17%, 42,90% và 85,89%.
- Trên macOS, python3 verify_levels.py, python3 timing.py và python3 check.py trong thư mục tạm, python3 scripts/compile_latex.py với TeX Live và pdfLaTeX, pdfinfo, pdftoppm và cmp đều trả mã 0. Chỉnh khoảng cách chân trang sau khi xem bản nháp. So sánh ảnh 28 trang trước và sau bằng Python, chỉ slide 6 thay đổi. Đã kiểm tra bản cuối, 24 số slide, 4 trang ngăn phần không đánh số, 7 ảnh NetLab, 24 mục lời nói, 29 câu phản biện và 35 liên kết cục bộ. Không sửa mã hệ thống hoặc dữ liệu thực nghiệm. Không chạy lại VM.
- Bàn giao Linh trang 1–7, Hải 8–12, Duy 13–18, Hiếu 19–24. Dự kiến tổng thời gian 20 phút, chưa bấm giờ thực tế. Bốn mức tải cho phép quan sát xu hướng, chưa xác định ngưỡng nghẽn chính xác hoặc số người dùng có thể phục vụ.

## 22/12/2026 — N18-QA-LOAD-PARAMS, cơ sở chọn thông số và giới hạn đại diện

- TV1 hỏi căn cứ chọn 5 yêu cầu/giây mỗi luồng, 1 KiB, 64 KiB và 5 ms để trả lời phản biện. Codex đối chiếu [kế hoạch đo](experiment-plan.md), [đặc tả bản tin](workload-spec.md), [cấu hình](../workload/configs/matrix-base.json), workload/framing.py và workload/server.py. Kế hoạch giải thích nhịp gửi dựa trên tải nhánh 25 Mbit/s và lần chạy thử quá tải. Hai kích thước cùng thời gian chờ được giữ từ lần thử. Chưa có số liệu xác nhận tính đại diện cho một ngân hàng thực.
- Trên macOS, rg, sed và python3 đọc CSV, JSON cùng tệp nén cục bộ, mã 0. Đối chiếu run_id của 24 lượt hợp lệ, 13.500 phản hồi đủ kích thước. Tải tám luồng ở nhịp 5 là 0,32768 Mbit/s chiều yêu cầu và 20,97152 Mbit/s chiều phản hồi. Thời gian trung bình tại máy chủ ở A tám luồng là 5,503 ms. Tại lần thử riêng 10 yêu cầu/giây/luồng trong .local/runtime-checks/2026-12-10-vm-fix/overload.tgz, 512/1.360 yêu cầu thành công tính cả khởi động. Đối chiếu [Splitwise, mục III.A](https://www.microsoft.com/en-us/research/uploads/prodnew/2023/12/Splitwise_ISCA24.pdf#page=3) để phân biệt độ dài theo token với số byte bản tin tự sinh. Tài liệu này được tra khi giải đáp, không phải nguồn lựa chọn thông số của nhóm.
- Bàn giao giải thích cho TV1 và TV2. Không thay đổi slide, kịch bản, mã hệ thống hoặc dữ liệu gốc. Không chạy lại VM.

## 22/12/2026 — N18-SLIDE-PARAMS, phân biệt giả định và kết quả chạy thử

- TV1 yêu cầu sửa trang 6 và kịch bản chung, giải thích cơ sở chọn từng thông số và bổ sung lời đáp khi phản biện. Codex cập nhật [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [bản PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Tách giả định về kích thước và thời gian chờ khỏi kết quả chạy thử, phép tính tải và số đo chính. Bổ sung lời đáp về tính đại diện, cách kiểm chứng với dữ liệu thực và sự khác nhau giữa hai phép thử quá tải.
- Đối chiếu [kế hoạch đo](experiment-plan.md), [đặc tả bản tin](workload-spec.md), workload/server.py, .local/runtime-checks/2026-12-10-vm-fix/overload.tgz và dữ liệu theo run_id của [24 lượt đo chính](../results/matrix-final/summary.csv). Nhóm giữ 1 KiB, 64 KiB và 5 ms từ lần thử, chưa có số liệu ngân hàng để xác nhận tính đại diện. Ở A tám luồng với 10 yêu cầu/giây mỗi luồng, tải dự kiến 41,94 Mbit/s. Có 160 yêu cầu thành công khi khởi động và 352 thành công trong 15 giây đo, tổng cộng 512/1.360. Nhịp 5 cho tải dự kiến 20,97 Mbit/s ở tám luồng. Tổng 13.500 yêu cầu hoàn tất trong các lượt đo chính đã loại khởi động.
- Trên macOS, python3 verify_levels.py, python3 timing.py, python3 scripts/compile_latex.py với TeX Live và pdfLaTeX, pdfinfo, pdftoppm và cmp trả mã 0. Lần đầu python3 check.py trả mã 1 do đếm cả liên kết PDF ngoài vào điều hướng nội bộ. Sau khi giới hạn kiểm tra trong thư mục tạm ở liên kết tương ứng, mã 0. So sánh ảnh 28 trang trước và sau, chỉ slide 6 thay đổi. Còn đủ 24 slide đánh số, 4 trang ngăn phần, 7 ảnh thực nghiệm và 4 liên kết mục lục. Đã rà 34 câu phản biện và 37 liên kết cục bộ trong kịch bản.
- Bàn giao cho Linh trang 1–7, Hải 8–12, Duy 13–18 và Hiếu 19–24. Thời lượng dự kiến 20 phút, chưa bấm giờ diễn tập. Không sửa mã hệ thống hay dữ liệu gốc, không chạy lại VM.

## 22/12/2026 — N18-SLIDE-BRANCH-25, cơ sở chọn dung lượng và bố cục trang 6

- TV1 hỏi căn cứ đặt 25 Mbit/s mỗi nhánh trong ví dụ ngân hàng 3.000 nhân viên và yêu cầu đưa đầu ra ngang với đầu vào. Codex sửa trang 6 trong [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), xuất [bản PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf), đồng bộ trang 6, 10, 22 và thêm ba câu phản biện trong [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md).
- [Thiết kế mạng](../topology/model.py#L28), [hợp đồng mạng](network-interface-contract.md), [tc ngày 16/11](../evidence/network/20261116T132840630580Z-after-reboot/tc.json), [tc ngày 10/12](../evidence/qa/2026-12-10/verify-network/tc.json) và dữ liệu theo run_id của [24 lượt đo](../results/matrix-final/summary.csv) khớp nhau. Bốn liên kết Leaf–Spine có giới hạn 25 Mbit/s mỗi chiều, sáu liên kết biên có 100 Mbit/s mỗi chiều. Tại Leaf 2, hai đường từ máy chủ có tổng dung lượng gấp bốn lần tổng dung lượng hai nhánh đi tiếp. [Kế hoạch đo](experiment-plan.md) ghi cách chọn nhịp gửi sau khi cấu hình mạng. Hồ sơ chưa chứng minh 25 Mbit/s là tối ưu hoặc đại diện cho ngân hàng. Với tải ứng dụng 20,97152 Mbit/s, phép tính trên một nhánh 25, 50, 100 hoặc 1.000 Mbit/s cho 83,9%, 41,9%, 21,0% hoặc 2,1%. Ba trường hợp sau chỉ để minh họa.
- Trên macOS, các lệnh python3 verify_levels.py, python3 checkcap.py, python3 timing.py, python3 scripts/compile_latex.py với TeX Live và pdfLaTeX, pdfinfo, pdftoppm và cmp trả mã 0. Một lần dò môi trường thiếu fitz, dùng pypdf sẵn có để kiểm tra bố cục. Rút gọn dòng tiêu đề phụ sau khi thấy dòng cuối chạm logo trong bản nháp. Lần đầu python3 check.py báo mã 1 vì thiếu lưu ý về mô hình AI thật trong lời nói. Đã khôi phục câu này và kiểm tra lại cả bản tạm lẫn bản bàn giao, mã 0. Hai tiêu đề đầu vào và đầu ra cùng tọa độ dọc 171,633 pt, cùng cỡ chữ. So sánh ảnh 28 trang chỉ thấy thay đổi ở trang vật lý 7, tức slide 6. Giữ đủ 24 slide đánh số, 4 trang ngăn phần, 4 liên kết mục lục, 7 ảnh thực nghiệm. Kịch bản có 24 phần lời nói, 37 câu hỏi dự phòng và 41 liên kết cục bộ hợp lệ.
- Bàn giao Linh trình bày phạm vi và phản biện, Hải giải thích sơ đồ, Hiếu nhắc giới hạn khi kết luận. Thời lượng cả bốn thành viên ước tính khoảng 20 phút, chưa bấm giờ diễn tập. Không sửa mã hệ thống hoặc dữ liệu gốc, không chạy lại VM.

## 22/12/2026 — N18-QA-BRANCH-VALIDITY, ý nghĩa của phép thử giới hạn băng thông

- TV1 hỏi cách bảo vệ giá trị thực tế của thử nghiệm giới hạn mỗi nhánh 25 Mbit/s khi ngân hàng có thể dùng đường 1 Gbit/s. Codex đối chiếu [24 lượt](../results/matrix-final/summary.csv), [12 cặp A/B](../results/matrix-final/pairs.csv), [bảng so sánh](../results/matrix-final/comparison.csv) và [bảng tổng hợp](../results/matrix-final/aggregate.csv). Trên macOS, python3 và rg trả mã 0. Ở một luồng P95 thay đổi không nhất quán. Cả chín cặp ở 2, 4 và 8 luồng có P95 thấp hơn trên B với cùng tải đưa vào và cùng goodput. A chỉ phát cảnh báo ở ba lượt tám luồng.
- Đối chiếu [PLB của Google, SIGCOMM 2022](https://research.google/pubs/plb-congestion-signals-are-simple-and-effective-for-network-load-balancing/) về hiện tượng lệch tải trong vận hành thực tế. Chưa có dữ liệu vận hành ngân hàng. Với 1 Gbit/s, 20,97 Mbit/s chiếm khoảng 2,1%. Muốn có tỷ lệ dự kiến 83,9% thì riêng phép tính dung lượng cho khoảng 839 Mbit/s. Không suy ra độ trễ hoặc hiệu quả của cấu hình B từ hai tỷ lệ này.
- Bàn giao lời đáp cho Linh và Hiếu. Chỉ cập nhật nhật ký, giữ nguyên slide, kịch bản, mã nguồn và dữ liệu. Không chạy lại VM hoặc thử ở 1 Gbit/s.

## 22/12/2026 — N18-REVIEW-SLIDES-08-24, rà soát phần trình bày của TV2–TV4

- TV1 đề nghị xem xét tính rõ ràng, mạch kể và các điểm cần chỉnh từ Hải đến hết bài. Codex đọc [PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf), [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md), kiểm tra ảnh kết xuất và trả bản nhận xét riêng Ra-soat-NetLab-slide-08-24.md. Không thay đổi tài liệu thuyết trình, mã nguồn hoặc dữ liệu gốc.
- Trên macOS, cmp, python3 check.py, rg, sed và python3 đối chiếu CSV, JSON, JSONL và nhãn PDF trả mã 0. Kiểm tra 17 trang đánh số từ 8 đến 24, ba trang ngăn phần liên quan, đối chiếu 33 liên kết trong bản nhận xét. [24 lượt chính](../results/matrix-final/summary.csv) có 150 mốc gửi trong 30 giây mỗi lượt, các luồng chung lịch cách 200 ms. Kiểm tra lại P95 từ 13.500 phản hồi, thời gian tại máy chủ, phần dư và P50 chiều về. [12 đoạn cảnh báo](../results/matrix-final/alerts.csv) ghi 430 gói rơi, ba lượt A tám luồng ghi 446 gói rơi. Đối chiếu [luật v3](thresholds.md), [kiểm tra cặp](../measurement/tv3_provider.py), [bộ lọc thí nghiệm chính](../scripts/run-matrix.py), [kết quả giao diện](../evidence/qa/2026-12-12/netlab/browser-result.json), [bắt gói](../evidence/qa/2026-12-12/pcap/report.json) và [so sánh theo mức tải](../results/matrix-final/comparison.csv).
- Đề nghị Hải làm rõ tải theo đợt và điều kiện nhận lượt, Duy phân biệt P95 với P50 và giải thích ngưỡng bằng ví dụ, Hiếu phân biệt kết quả một cặp minh họa với ba cặp chính ở tám luồng và chốt giới hạn suy rộng. TV1 xem xét trước khi chỉnh sửa. Không chạy lại VM, chưa diễn tập hoặc thử máy chiếu thực tế.

## 22/12/2026 — N18-SLIDES-UPDATE-234, chỉnh phần 2–4 và đồng bộ lời trình bày, phản biện

- TV1 yêu cầu thực hiện các đề xuất sau rà soát, giữ 24 slide đánh số và các trang ngăn phần. Codex cập nhật [bản LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), [PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) và [kịch bản chung](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Trang 8–12 nêu lịch gửi theo đợt, tải từng nhánh, đồng hồ chung, điều kiện ghép cặp và tiêu chí loại lượt. Trang 13–18 phân biệt P95 và P50, dùng ví dụ bốn luồng giải thích ngưỡng, nêu phạm vi gói rơi và điều kiện đề xuất, hiển thị rõ hai ca kiểm tra Apply. Trang 19–22 phân biệt kiểm tra đường đi, cặp giao diện và 12 cặp chính, nêu kết quả ở tải thấp, giới hạn và hướng kiểm chứng khi trở lại ví dụ ngân hàng.
- Đối chiếu [24 lượt](../results/matrix-final/summary.csv), [từng cặp](../results/matrix-final/pairs.csv), [các cảnh báo](../results/matrix-final/alerts.csv), [lượt bị loại](../results/matrix-final/attempts.csv), [luật v3](thresholds.md), [kiểm tra PCAP](../evidence/qa/2026-12-12/pcap/report.json), [giao diện](../evidence/qa/2026-12-12/netlab/browser-result.json). Nhật ký 13.500 phản hồi sau khởi động xác nhận 150 mốc hẹn gửi mỗi lượt, cách 200 ms. Với A bốn luồng, P50 chiều về trung bình 84,73 ms và đỉnh tải trung bình 43,11%. Ba lượt A tám luồng có tổng 446 gói rơi, 430 gói trong các đoạn cảnh báo. Giao diện giảm 47,4% ở một cặp riêng và P95 trung bình giảm 51,75% ở ba cặp chính tám luồng. Các ước lượng thời gian truyền cả đợt, tải ở 1 Gbit/s và ví dụ về tổng tải sau khi chuyển đều ghi rõ là phép tính minh họa.
- Trên macOS, python3 scripts/compile_latex.py dùng TeX Live và pdfLaTeX, pdfinfo, pdftoppm, cmp và các lệnh python3 timing.py, verify_levels.py, checkcap.py, check234.py, check_renders.py và validate_results_234.py trong thư mục tạm trả mã 0. Tệp kiểm tra tạm numbers.py lần đầu trùng tên mô-đun chuẩn nên trả mã 1. Đã đổi tên và chạy lại thành công. Chỉnh khoảng cách chân trang 10 sau bản nháp. Bản bàn giao khớp bản đã kiểm tra. Ảnh 28 trang chỉ thay đổi ở slide 8–22, giữ trang 1–7, 23–24, 4 trang ngăn không đánh số, 4 liên kết mục lục và 7 ảnh NetLab gốc. Tiêu đề 24 đoạn lời nói khớp PDF, có 51 câu dự phòng và 49 liên kết cục bộ hợp lệ.
- Bàn giao Linh 1–7 và Duy 13–18 khoảng 5 phút 15 giây mỗi người, Hải 8–12 và Hiếu 19–24 khoảng 4 phút 45 giây mỗi người. Tổng dự kiến 20 phút chưa tính phản biện, chưa bấm giờ diễn tập hoặc thử máy chiếu. Không chạy lại VM và không sửa mã hệ thống hoặc dữ liệu gốc.

## 22/12/2026 — N18-REPO-PUBLISH, đưa tài liệu thuyết trình lên GitHub

- TV1 yêu cầu cập nhật toàn bộ dự án lên repo. Nhánh `codex/nhom18-netlab-slides` xuất phát từ `78301a0` trên `main`. Bổ sung 23 tệp trong thư mục trình chiếu, liên kết bản HUST và kịch bản trong [README](../README.md), giữ bộ demo 8 slide. Các liên kết đến tệp chỉ có sau giải nén nay trỏ tới [gói dữ liệu gốc](../results/raw/nhom18-matrix-final.tgz) kèm đường dẫn bên trong.
- Trên macOS, `git status`, `git diff --check`, `cmp`, `python3 check234.py` trong thư mục tạm, `tar -tzf`, `shasum -a 256 -c` và kiểm tra bằng Python trả mã 0. Bản HUST có 24 slide và 4 trang ngăn phần, kịch bản có 4 người và 51 câu phản biện. Hai tệp của lượt r1-A-f8 khớp bản trong gói và mã SHA-256. Lần đầu `git ls-remote` trả mã 128 do lỗi phân giải tên miền trong môi trường giới hạn. Lần chạy có quyền mạng trả mã 0, xác nhận đầu nhánh main.
- Sau khi sửa đường dẫn, phép so từng byte của `check234.py` với kịch bản cũ trả mã 1. Kiểm tra độc lập bằng Python trả mã 0, xác nhận PDF giữ nguyên, lời nói và phần phản biện khớp bản đã kiểm tra, chỉ đổi định dạng xuống dòng tiêu đề và đoạn chỉ dẫn tra dữ liệu. Cả 49 liên kết cục bộ của kịch bản đều có đích trong Git. Lần đầu `git add` bị chặn ghi chỉ mục, chạy lại với quyền ghi trả mã 0. Lần đầu `git diff --cached --check` trả mã 2 do CRLF và khoảng trắng cuối dòng, đã chuẩn hóa xuống dòng các tệp trình chiếu.
- Bàn giao TV1 và TV4 duyệt tài liệu trước khi nhập vào main. Giữ nguyên mã hệ thống và số liệu, chỉ đưa các tệp theo quy tắc Git của dự án lên repo. Không chạy lại VM.

## 23/12/2026 — N18-SLIDES-SPINE-LEAF, thêm hai trang giải thích Spine–Leaf

- Thành viên nhóm nhận thấy slide chưa giải thích Spine–Leaf, yêu cầu thêm trang và làm rõ chức năng trong tình huống ngân hàng. Claude Code thêm trang 4 và trang 5 trong [nguồn LaTeX](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex), dựng lại [PDF](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf), bổ sung lời nói, năm câu phản biện, thời lượng và liên kết trang trong [kịch bản](../Slide%20Báo%20cáo%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md). Nội dung dựa trên RFC 7938 và Chương 1 của báo cáo.
- Trên Ubuntu 24.04 VM (TeX Live từ APT), pdflatex chạy ba lần trả mã 0, không có hộp tràn lề hoặc tham chiếu thiếu. PDF có 30 trang gồm 26 slide và 4 trang ngăn phần. Đã xem ảnh hai trang mới, trang 2, 6 và 8. Trang ngân hàng ghi rõ sơ đồ là giả định và NetLab chưa thử mở rộng, dự phòng.
- Thành viên nhóm chốt lĩnh vực ngân hàng. Trang ngân hàng nêu phạm vi là công việc của kỹ sư mạng khi trợ lý AI nội bộ trả lời chậm. Trang 8 (trước là trang 6) nêu vai trò của máy khách, máy chủ và giải thích luồng là kết nối TCP. Ngân hàng vẫn là tình huống giả định, nhóm chưa có dữ liệu thật.
- Thành viên nhóm yêu cầu sửa mạch dẫn và đánh số mọi trang nội dung. Đặt phần Spine–Leaf trước trang “Một nhánh có thể nghẽn khi nhánh kia còn rảnh”. Trang 4–24 cũ thành trang 6–26, đã dời các tham chiếu trong slide và kịch bản, sửa số slide trong [README](../README.md). Đối chiếu bằng Python, 26 tiêu đề trong kịch bản đúng thứ tự, các tiêu đề từ trang 2 khớp với PDF và liên kết của bốn phần mở đúng trang.
- Thành viên nhóm yêu cầu bám bài toán ngân hàng ở các trang 2, 7, 9, 12, 15 và 19–23, giữ nguyên tên đề tài. Đổi máy khách c1, c2 thành chi nhánh 1, 2 và nối kết quả trang 15 với câu hỏi ở trang 3.
- Trước khi đưa kết quả quá tải lên trang 23, không tìm thấy dữ liệu gốc của số 0/2.400 trong báo cáo. Claude Code chạy lại 3 lần mỗi cấu hình trên VM Hyper-V, mã 0. A đạt 570/7.200, B đạt 7.200/7.200. Thành viên nhóm chốt slide chỉ dùng số liệu có trong báo cáo, nên trang 23 giữ 0/2.400 và 2.400/2.400. Kết quả chạy lại chỉ nằm ở ghi chú và phần phản biện. [Dữ liệu và cách chạy](../evidence/qa/2026-12-23/overload-10rps/README.md)
- Thành viên nhóm yêu cầu bổ sung giao thức theo tiêu chí môn học trong đề cương. Thêm trang 13 đối chiếu TCP/IP với OSI, RTT khi rảnh và độ trễ truyền, lấy số liệu từ báo cáo. Trang 13–26 trước đó thành trang 14–27, đã dời tham chiếu và thêm bốn câu phản biện. PDF cuối có 31 trang gồm 27 slide và 4 trang ngăn phần. Chưa tìm thấy bản thông báo gốc của môn học để đối chiếu.
- Thành viên nhóm yêu cầu trang kết luận trả lời thẳng RQ1–RQ3 và trang 6 nêu tính thời sự. Trang 25 ghi mức đạt từng câu hỏi (RQ2 đạt một phần) và bảng khi nào nên đổi đường, trang 26 tách riêng hạn chế và hướng phát triển. Số 60% và 33% ở trang 6 đối chiếu với tóm tắt nghiên cứu PLB trên trang Google Research. Bản cuối có 32 trang gồm 28 slide và 4 trang ngăn phần.
- Thành viên nhóm yêu cầu trang 8 giải thích lý do chọn đầu vào và ý nghĩa đầu ra, chưa đưa số liệu, và bỏ ngày tháng khỏi slide. Trang 8 thành hai bảng lý do và câu hỏi kỹ sư trả lời được, căn cứ chọn 5 yêu cầu/giây chuyển sang trang 10, kết quả chạy thử chỉ còn ở ghi chú và phản biện. Slide và lời nói phân biệt bằng tên thí nghiệm chính và cặp minh họa.
- Thành viên nhóm hỏi nguồn gốc 1 KiB, 64 KiB, 5 ms, 25 và 100 Mbit/s. Kế hoạch đo chỉ ghi các kích thước và 5 ms giữ như lần thử, không có dữ liệu ngân hàng. Trang 8 và lời nói nêu rõ đây là số do nhóm chọn để tạo điều kiện nghẽn, thêm một câu phản biện. Lời nói thêm phép quy đổi 1 KiB khoảng 8 câu, 64 KiB khoảng 500 câu, tính 130 byte mỗi câu, chỉ để hình dung. Bỏ trang Giám sát, giữ ảnh làm dự phòng. PDF còn 31 trang gồm 27 slide và 4 trang ngăn phần.
- Thành viên nhóm yêu cầu bỏ các dòng chú thích nhỏ trên slide. Giữ nguồn PLB và định nghĩa P95, goodput. Bảng đầu vào vẫn ghi nhóm giả định, trang 23 ghi một lượt, trang 25 giữ phần hạn chế.
- Bỏ mã RQ khỏi tiêu đề, rút gọn trang 14, ghi rõ A chung đường và B chia đường, dùng một kiểu trang cho cả bốn phần. Lý do hai lượt bị loại chuyển sang phần phản biện.
- Viết lại trang 13 và 15–19 theo yêu cầu nêu ý nghĩa trước con số. Giữ nguyên số đo và điều kiện luật. Căn cứ chọn ngưỡng, luật phiên bản 2 và 3, số mẫu tối thiểu chỉ còn ở ghi chú và phản biện.
- Soát cuối 27 trang, đối chiếu P95, goodput và mức sử dụng với aggregate.csv và comparison.csv, kiểm tra liên kết trong kịch bản. Đổi từ nhánh thành đường trên slide và lời nói để không lẫn với chi nhánh.
- Thời lượng tăng khoảng 1 phút 55 giây là ước tính, chưa bấm giờ. Đã đẩy lên nhánh `codex/nhom18-netlab-slides`, chờ TV1 duyệt vào main. Không sửa mã hệ thống hoặc số liệu.
- Thành viên nhóm yêu cầu xóa hai bộ slide cũ để tránh tải nhầm, gồm bản gốc trước bản HUST (PDF và LaTeX) và bản 8 slide PowerPoint. Liên kết trong README và slides/README.md trỏ về bản HUST. Các bản cũ còn trong lịch sử Git.
- Thành viên nhóm yêu cầu bộ câu hỏi bảo vệ. Claude Code soạn 48 câu kèm đáp án ngắn trong Bo_cau_hoi_bao_ve_Nhom18.md, gồm 29 câu dự đoán của giảng viên và 19 câu của nhóm khác, trong đó có 5 câu dài. Đối chiếu P95 từng cặp với pairs.csv, P99 với aggregate.csv, luật ARP với topology/model.py, phần mạng ba tầng và phân công với báo cáo. Đây là câu dự đoán, chưa có thành viên duyệt.
