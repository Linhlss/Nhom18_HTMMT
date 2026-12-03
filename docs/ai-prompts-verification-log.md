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
