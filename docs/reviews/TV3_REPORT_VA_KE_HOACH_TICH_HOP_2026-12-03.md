# Report review và kế hoạch hoàn thiện phần TV3

**Nhóm 18 — Hệ thống và Mạng máy tính**  
**Ngày chốt thông tin:** 03/12/2026, giờ Việt Nam.  
**Người nhận:** TV3 Nguyễn Văn Duy và Claude Code hỗ trợ triển khai.  
**Người giao việc:** TV1. **Vai trò của Codex:** reviewer độc lập.  
**Kết luận hiện tại:** **REQUEST CHANGES** đối với bản baseline; cần kiểm chứng Ubuntu VM sau khi sửa. Đây là report và kế hoạch bàn giao, không phải biên bản nghiệm thu.

TV3 đã bổ sung script baseline ping/iperf3 cho nhiều cặp client–server và unit test. Bản này có giá trị để chuẩn hóa phép đo chẩn đoán, nhưng chưa chứng minh chạy thật trên VM và chưa cung cấp collector, Detect, Recommend hay Compare cho hệ thống tích hợp. Backend đã có điểm nhận dữ liệu TV3; để dashboard hoạt động đầy đủ, TV3 cần tạo đúng dữ liệu, TV2 cần nối vòng đời collector và phần hiển thị. Không thể chỉ thêm file baseline rồi coi toàn bộ phần TV3 đã hoàn thành.

> Đối chiếu ngày 09/12/2026. Backend và dashboard đã vào `main` qua PR #19. Nhánh baseline trong fork TV3 vẫn ở commit `ea5d194` tại thời điểm kiểm tra. Các trạng thái PR trong bảng dưới đây mô tả thời điểm review 03/12. Xem [kết quả kiểm tra runtime 04/12](runtime-review-2026-12-04.md) để biết trạng thái provider đã quan sát trên VM.

> Cập nhật bàn giao NetLab: baseline v2 và phần sửa kiểm tra cleanup đã được tích hợp. Theo dõi [hướng dẫn hiện tại](../netlab-handoff.md) và [lệnh đo baseline](../metrics-spec.md#81-kịch-bản-baseline-tuần-2--measurementbaselinepy-n18-007). Các nhận xét khác dưới đây ghi phạm vi collector, Detect, Recommend và Compare còn cần triển khai.

## 1. Phiên bản và phạm vi đã kiểm tra

| Thành phần | Phiên bản được đối chiếu | Tình trạng khi kiểm tra |
|---|---|---|
| Repo nhóm | Linhlss/Nhom18_HTMMT, main tại e55d0f35b72a77d1a7994a382eacfc5ab62cd954 | Main chưa chứa bản baseline mới của TV3 |
| Bản TV3 | Fork HoanghAohaN53/Nhom18_HTMMT, nhánh tv3/n18-007-baseline, commit ea5d194d7fc20011295316948be725000e3543a5 | Hơn main 1 commit; chưa có PR về repo nhóm |
| Thời gian commit TV3 | 02/12/2026 22:15:31, giờ Việt Nam | Đây là thời gian commit, không phải bằng chứng chính xác thời điểm push |
| Backend web | PR #16, nhánh codex/tv2-web-backend tại 322fda5d804e3e3cdd609a2304530b1e9419ba6d | PR đang mở dạng draft; chưa merge main |
| Dashboard tích hợp | PR #18, nhánh claude/tv2-dashboard-integration tại e8d264774db8ee54a30f4ee9ed2e6f444f596ed0 | PR đang mở; có review REQUEST CHANGES trước đó, chưa được coi là đã nghiệm thu |
| Nhiệm vụ TV3 | Issue #10 và checklist N18-003…N18-047 | Là căn cứ phạm vi; checkbox chưa được tự chuyển thành hoàn thành |

Nguồn để mở trực tiếp:

- [Commit TV3 và bốn file thay đổi](https://github.com/HoanghAohaN53/Nhom18_HTMMT/commit/ea5d194d7fc20011295316948be725000e3543a5).
- [Issue #10 giao toàn bộ phạm vi TV3](https://github.com/Linhlss/Nhom18_HTMMT/issues/10).
- [PR #16 backend web](https://github.com/Linhlss/Nhom18_HTMMT/pull/16) và [PR #18 dashboard tích hợp](https://github.com/Linhlss/Nhom18_HTMMT/pull/18).
- [Hợp đồng provider trong backend](https://github.com/Linhlss/Nhom18_HTMMT/blob/322fda5d804e3e3cdd609a2304530b1e9419ba6d/backend/web/results.py#L62-L134), [hướng dẫn backend](https://github.com/Linhlss/Nhom18_HTMMT/blob/322fda5d804e3e3cdd609a2304530b1e9419ba6d/docs/web-backend-guide.md).

Trước khi bắt đầu mỗi PR, Claude phải kiểm tra lại SHA hiện tại. Nếu một lỗi đã được sửa hoặc một module đã được người khác triển khai sau ngày chốt trên, review và dùng lại phần đó; không ghi đè hay làm lại theo ảnh chụp trạng thái cũ.

## 2. TV3 đã làm được gì

### 2.1. Phần đã có từ tuần 1

- N18-003: đặc tả metrics, baseline và protocol đo đã được nhóm ghi nhận hoàn thành sau review TV1 ngày 18/11. Không mở lại task tuần 1 chỉ vì task tuần 2 chưa xong.
- measurement/week1_probe.py: bài thử c1→a1 trên profile A.
- measurement/to_csv.py và tools/stats.py: chuyển raw ping/iperf3 sang CSV, nearest-rank percentile và xử lý interval iperf3 sau omit.
- Evidence tuần 1 đã có trên VM TV1: ping, iperf3 và checker đối chiếu raw/CSV. Đây không phải bằng chứng TV3 đã chạy lại trên máy của TV3 và không thay thế collector workload.

### 2.2. Phần mới trong commit ea5d194

| File | Nội dung đã bổ sung | Giới hạn hiện tại |
|---|---|---|
| measurement/baseline.py, 336 dòng | Mặc định bốn cặp c1→a1, c1→a2, c2→a1, c2→a2; hỗ trợ A/B, chọn cặp và ping-only | Chưa có raw đo thật từ script này |
| measurement/baseline.py | Tất cả ping chạy trước; iperf3 chạy sau, tuần tự; không trộn baseline idle với capacity diagnostic | Chưa phải benchmark AI-inference-like |
| measurement/baseline.py | Kiểm tra profile A/B, active_commands; chuẩn bị raw, CSV, summary, timestamp, source manifest, checksum và exit code | Kiểm tra trạng thái mới chỉ thực hiện lúc bắt đầu; có lỗi R1 dưới đây |
| tests/test_baseline.py, 152 dòng | 10 test về tham số, thứ tự lệnh, thành công/lỗi, mất gói, testbed bận/tắt | Dùng FakeRunner và số liệu tổng hợp |
| docs/metrics-spec.md | Bổ sung hướng dẫn chạy baseline tuần 2 tại mục 8.1 | Hướng dẫn không thay bằng chứng chạy VM |
| docs/ai-prompts-verification-log.md | Ghi rõ công cụ AI, test đã chạy và chưa chạy VM | Đã phân biệt đúng unit test với số đo thật |

### 2.3. Trạng thái từng nhiệm vụ TV3

| Task | Nội dung | Đánh giá theo bản đã kiểm tra |
|---|---|---|
| N18-003 | Đặc tả metrics | Đã có và đã được nhóm ghi nhận hoàn thành tuần 1 |
| N18-007 | Baseline ping/iperf3 | Có script mới; cần sửa R1/R2, chạy VM và review trước khi nghiệm thu |
| N18-011 | Counter từng link và time window | Chưa có collector mới trong nhánh này |
| N18-015 | Metrics từ workload | Chưa có module TV3 ghép request log với link/window |
| N18-019 | Utilization sampler | Chưa có |
| N18-023 | Detect bottleneck bằng nhiều metric | Chưa có |
| N18-027 | Alert và hiệu chỉnh threshold | Chưa có |
| N18-031 | Recommend theo rule | Chưa có |
| N18-035 | Compare A/B cùng offered load | Chưa có |
| N18-039 | Thống kê qua nhiều lần lặp | Chưa có |
| N18-043 | Biểu đồ và trả lời RQ1–RQ3 | Chưa có kết quả mới |
| N18-047 | Audit số liệu, giới hạn, kết luận | Chưa thực hiện cho bộ kết quả cuối |

“Chưa có” trong bảng là tình trạng của nhánh được review, không phải kết luận về file chưa gửi hoặc công việc nằm ở máy cá nhân.

## 3. Review các lỗi cần sửa

Không xác định BLOCKER mới bằng các test đã chạy trong phạm vi script baseline. Điều này không chứng nhận hệ thống tích hợp đã đủ chức năng. Hai phát hiện bên dưới được tái hiện bằng runner giả; chưa tái hiện trên Mininet thật.

### MAJOR — R1: Script có thể ghi toàn bộ số đo sai profile

**Vị trí:** measurement/baseline.py dòng 210–232; vòng lặp 227–272. [Mở vùng code](https://github.com/HoanghAohaN53/Nhom18_HTMMT/blob/ea5d194d7fc20011295316948be725000e3543a5/measurement/baseline.py#L210-L272).

**Mong đợi:** mỗi lượt baseline thuộc một network session, profile và network config hash xác định. Nếu thay đổi trạng thái giữa các phép đo, lượt phải bị từ chối hoặc đánh dấu không hợp lệ; không được xuất summary thành công với nhãn cũ.

**Thực tế:** script chỉ lấy status một lần, gán profile vào biến và dùng lại cho tất cả cặp. Các bước exec là các lệnh riêng; giữa chúng có khoảng trống mà operator có thể đổi profile khi không có command active. Script không xác minh lại session/hash/profile trước hoặc sau các bước và trước khi kết luận thành công.

**Tái hiện bằng probe tổng hợp:** bắt đầu ở A; runner chuyển sang B trước phép ping thứ hai. Các profile thực thi trong probe là A/B/B/B, nhưng baseline-summary.csv ghi A/A/A/A và main trả 0. Đây là kiểm thử logic gán nhãn, không phải kết quả đo mạng.

**Tác động:** baseline A và B có thể bị gắn nhãn sai, ảnh hưởng calibration, Compare và phần kết luận của báo cáo.

**Yêu cầu sửa:**

1. Chốt tuple session_id/profile/config_hash ở đầu lượt; lưu vào metadata.
2. Kiểm tra lại tuple trước và sau từng phép đo, và trước khi xuất summary thành công. Khi cần kiểm tra trạng thái trong thời gian iperf3 server đang chạy, chỉ xác minh tuple; không áp điều kiện active_commands=0 lên chính server của lượt đo.
3. Nếu tuple đổi, dừng các bước tiếp theo, giữ raw partial, ghi lý do network_changed và trả nonzero. CSV/manifest phải chỉ rõ phần nào không còn hợp lệ.
4. Nếu cần loại cả khả năng A→B→A giữa hai lần đọc, phối hợp TV1/TV2 để có cơ chế giữ phiên đo hoặc đối chiếu audit thay đổi trong khoảng đo. Các lần đọc status đơn lẻ không bảo đảm khóa nguyên tử cả lượt.
5. Thêm test đổi profile, đổi session, đổi config hash và status lỗi giữa lượt; không chỉ test profile sai ngay từ đầu.

**Điều kiện đóng R1:** các ca trên không còn trả success; nhãn trong raw/CSV thống nhất với trạng thái đã kiểm chứng; TV4 chạy ít nhất một ca thay đổi giữa các bước trên VM rảnh theo kịch bản có kiểm soát.

### MINOR — R2: Nhánh exception bỏ qua thu kết quả và dọn iperf3 server

**Vị trí:** measurement/baseline.py dòng 247–264 và except/finally 273–278. [Mở vùng code](https://github.com/HoanghAohaN53/Nhom18_HTMMT/blob/ea5d194d7fc20011295316948be725000e3543a5/measurement/baseline.py#L247-L278).

**Mong đợi:** sau khi server được khởi động, dù client timeout, stdout JSON lỗi hay bước đọc thất bại, script vẫn thu/dọn tiến trình thuộc lượt và lưu log của bước lỗi.

**Thực tế:** nếu runner.run của client ném exception, chương trình nhảy ra except ngoài; runner.finish(server) không được gọi. Result/exit-code vẫn ghi lỗi, nhưng không có raw server và baseline-log thiếu bước iperf3 lỗi. Networkctl có timeout riêng nên phát hiện này không khẳng định server tồn tại vô hạn.

**Tái hiện bằng probe tổng hợp:** server_started=true, client ném TimeoutExpired; main trả 1; server_finish_called=false; baseline-log chỉ có pha ping; không có server raw.

**Yêu cầu sửa:**

1. Dùng try/finally cho từng bước sau khi tạo server; ghi trạng thái tiến trình trước khi có thể phát sinh exception.
2. Thu stdout/stderr partial khi có; log luôn có phase, host, argv, UTC đầu/cuối, timeout/error, kết quả cleanup.
3. Chỉ tác động tiến trình có ownership khớp lượt hiện tại; không pkill toàn cục, không mn -c, không stop testbed của người khác.
4. Không để lỗi cleanup che mất lỗi gốc; nếu cleanup chưa xác minh được thì báo rõ, không kết luận testbed rảnh.
5. Thêm test timeout client, lỗi parse JSON từ CLI, server không listen, server exit sớm và finish timeout. Kiểm tra log/raw partial cùng với exit code.

**Điều kiện đóng R2:** server luôn được thu/dọn hoặc báo trạng thái chưa dọn xác minh; bước lỗi xuất hiện trong log; TV4 đối chiếu tiến trình/port trên VM.

### Khoảng trống nghiệm thu cần xử lý riêng với lỗi code

- **V1 — Chưa có raw baseline mới trên Ubuntu VM.** Chạy lại A và B, lưu SHA nguồn, môi trường, command/exit code, raw/CSV/checksum. Không dùng dữ liệu trong test làm evidence.
- **V2 — Chưa bàn giao về repo nhóm.** Mở PR từ fork, đính kèm kết quả và hạn chế. Push vào fork không đồng nghĩa đã nằm trên main của nhóm.
- **V3 — Chưa tích hợp TV3 với backend/UI.** Đây là các nhiệm vụ tiếp theo, không phải lỗi mà script baseline phải tự giải quyết toàn bộ.

## 4. Kiến trúc tích hợp cần đạt và phần hiện đã có

Luồng dữ liệu mục tiêu:

~~~text
TV2 runner trên Ubuntu VM
  ├─ workload-config, run_id, summary, requests.csv, cửa sổ đo
  └─ phối hợp vòng đời collector TV3
         ↓
TV3 collector → raw counter + tc + namespace inventory
         ↓
TV3 metrics → Detect → Alert/Recommend → Compare A/B
         ↓
Provider do TV3/operator ghi, API chỉ đọc
         ↓
Backend /telemetry /alerts /recommendations /compare
         ↓
Dashboard TV2: bảng/link/chart/cảnh báo/khuyến nghị/Compare
         ↓
Operator Confirm hoặc Ignore → backend/TV1 Apply → verify → đo lại
~~~

### 4.1. Backend đã có sẵn

| Endpoint | Đầu vào/nguồn hiện tại | TV3 cần cung cấp |
|---|---|---|
| GET /api/v1/runs/{run_id}/metrics | Backend tự thống kê requests.csv và summary của runner | Dùng làm đối chiếu app metrics; không thay bằng ping/iperf3 |
| GET /api/v1/runs/{run_id}/telemetry | Đọc file provider tên metrics.json | Counter/link/window/utilization và provenance đúng |
| GET /api/v1/runs/{run_id}/alerts | Đọc alerts.json | Kết quả Detect, trạng thái đủ dữ liệu, rule/evidence |
| GET /api/v1/runs/{run_id}/recommendations | Đọc recommendations.json | Đề xuất có giải thích và điều kiện, không tự Apply |
| POST /api/v1/compare | Đọc compare.json của cặp được chọn | So sánh có xác minh cùng tải và điều kiện mạng |

Chú ý tên dễ nhầm: **metrics.json của TV3 được trả qua /telemetry**; endpoint **/metrics** hiện là metrics ứng dụng do backend tính.

Provider là cơ chế file ngoài Git. Backend chưa tự chạy collector, chưa sinh các file này và chưa triển khai thuật toán TV3. Không tạo một web server khác chỉ để trả JSON giả cho dashboard, cũng không đưa root socket thành HTTP.

### 4.2. Dashboard đang làm được và đang thiếu

Trong PR #18, dashboard đã gọi ba endpoint TV3 và đọc data_status. Khi ready, telemetry/alert/recommendation được trình bày dạng JSON. Inspector vẫn ghi “chờ telemetry TV3”, chưa có bảng số đo thật cho từng link. [Nguồn UI](https://github.com/Linhlss/Nhom18_HTMMT/blob/e8d264774db8ee54a30f4ee9ed2e6f444f596ed0/he_thong/index.html#L1020-L1045).

Do đó, xuất provider hợp lệ chỉ hoàn thành bước truyền dữ liệu. TV2 còn phải map link ID, render số đo theo cửa sổ, biểu đồ và xử lý cập nhật. Việc này thuộc TV2; TV3 bàn giao schema, test fixture có nhãn và raw thật để cùng kiểm thử.

### 4.3. Giới hạn realtime cần chốt trước khi viết

Backend hiện kiểm tra provider với job.result, trong đó có windows chính xác của runner summary. Summary thường chỉ có sau khi runner kết thúc; SSE hiện truyền trạng thái job, không tự phát counter TV3. Vì vậy không được gọi việc đọc file kết quả sau lượt là “giám sát realtime”.

Thực hiện hai mốc rõ ràng:

1. **Mốc tích hợp sau lượt:** collector đo trong lúc workload chạy; sau khi có summary thì chốt cửa sổ, xuất provider và hiển thị kết quả. Đây là bước đầu phải đạt sớm.
2. **Mốc giám sát trong lượt:** TV2 và TV3 bổ sung hợp đồng live riêng, có run/session/hash, cửa sổ provisional và độ mới; chốt lại sau summary. Không làm lỏng xác minh provenance của provider kết quả cuối chỉ để UI xuất hiện số. Muốn nghiệm thu monitoring trong lúc workload chạy thì mốc này phải có test E2E và bằng chứng riêng.

## 5. Gói công việc A — Sửa baseline và lấy bằng chứng VM

**DRI:** TV3. **Reviewer:** Codex/TV1; TV4 kiểm chứng VM. **Task:** N18-007, hỗ trợ E09.

### Các bước

1. Đọc AGENTS.md, CLAUDE.md, metrics-spec, network-handoff và code HEAD; giữ lại converter và evidence tuần 1.
2. Sửa R1/R2 bằng thay đổi nhỏ và test hồi quy. Không rewrite topology, OpenFlow, firewall hay Apply.
3. Chạy unit test; lưu command, exit code, SHA và môi trường. Nếu một test bị skip, ghi rõ; không gộp thành tất cả đã chạy đạt.
4. Trên Ubuntu 24.04 VM rảnh, kiểm tra status và session trước. Không tự dừng testbed đang dùng để có chỗ chạy.
5. Chạy baseline A cho bốn cặp; đối chiếu raw/CSV, mất gói, thời lượng iperf3 và checksum.
6. Sau khi các lệnh của lượt đã kết thúc, operator xác nhận chuyển B; chạy cùng tham số/cặp. Ghi đường đi thực bằng counter/flow/PCAP phù hợp, không coi path_note là bằng chứng.
7. Gửi PR cùng evidence được phép chia sẻ. Task chỉ chuyển Chờ kiểm tra; TV4/TV1 mới chốt nghiệm thu.

### Lệnh hiện có, cần chạy trên VM theo trạng thái thực tế

~~~bash
python3 -m unittest tests.test_baseline -v
python3 -m unittest discover -s tests -v
python3 measurement/baseline.py --dry-run
sudo /usr/bin/python3 control/networkctl.py status
# Chỉ start khi đã xác định chưa có testbed của người khác:
sudo /usr/bin/python3 control/networkctl.py start --profile A
sudo /usr/bin/python3 measurement/baseline.py --label tv3-baseline-a
# Khi mọi workload/exec đã dừng và operator xác nhận:
sudo /usr/bin/python3 control/networkctl.py apply --profile B --decision apply --confirm --actor TV3
sudo /usr/bin/python3 measurement/baseline.py --label tv3-baseline-b
~~~

Đây là hướng dẫn thực thi tiếp theo, không phải danh sách lệnh reviewer đã chạy trên VM. Không thêm stop cuối script nếu phiên mạng không thuộc mình. Đầu ra mặc định của script là `results/raw/<UTC>-<label>/`; phải kiểm tra gitignore và chính sách chia sẻ trước khi đưa raw vào PR công khai.

**Đầu ra bàn giao:** PR baseline; log unit/VM; raw và CSV A/B; source SHA/environment; manifest/checksum; giải thích các lượt lỗi và giới hạn. Một script dry-run thành công không đủ đóng N18-007.

TV3 dùng Windows Intel/AMD thì dựng Ubuntu guest AMD64; image ARM64 của máy Mac TV1 không thay thế guest AMD64. Mininet/OVS và các phép đo chạy trong Ubuntu, dùng Python hệ thống /usr/bin/python3 để thấy gói APT. Venv backend chỉ phục vụ API/test theo hướng dẫn backend; không lấy unit test macOS làm bằng chứng Mininet trên Windows. Không cần GPU, mô hình LLM hoặc API trả phí.

## 6. Gói công việc B — Collector từng link và utilization

**DRI:** TV3. **Phối hợp:** TV1 về inventory/namespace, TV2 về runner lifecycle. **Task:** N18-011/N18-019, E04.

### 6.1. Inventory phải khớp model

Lấy inventory từ topology/model.py và status; bảng dưới là đối chiếu tại SHA đã review, không phải nguồn hard-code thứ hai. Tên rút gọn ở UI phải được map tường minh sang tên canonical của model.

| Link canonical | Interface đầu A | Interface đầu B | Capacity cấu hình mỗi chiều | Alias UI hiện tại |
|---|---|---|---|---|
| c1–gw | c1-eth0 | gw-eth0 | 100 Mbps | c1-gw |
| c2–gw | c2-eth0 | gw-eth1 | 100 Mbps | c2-gw |
| gw–fw | gw-eth2 | fw-eth0 | 100 Mbps | gw-fw |
| fw–leaf1 | fw-eth1 | leaf1-eth1 | 100 Mbps | fw-l1 |
| leaf1–spine1 | leaf1-eth2 | spine1-eth1 | 25 Mbps | l1-s1 |
| leaf1–spine2 | leaf1-eth3 | spine2-eth1 | 25 Mbps | l1-s2 |
| spine1–leaf2 | spine1-eth2 | leaf2-eth1 | 25 Mbps | s1-l2 |
| spine2–leaf2 | spine2-eth2 | leaf2-eth2 | 25 Mbps | s2-l2 |
| leaf2–a1 | leaf2-eth3 | a1-eth0 | 100 Mbps | l2-a1 |
| leaf2–a2 | leaf2-eth4 | a2-eth0 | 100 Mbps | l2-a2 |

OVS switch interfaces ở root network namespace; interface của c1/c2/gw/fw/a1/a2 nằm trong namespace host. Cùng chuỗi tên interface không đủ chứng minh đang đọc đúng namespace. Phải lưu namespace identity, ifindex và network session.

### 6.2. Thiết kế module và cách lấy mẫu

Các tên file sau là **đề xuất triển khai**, chưa có trong nhánh được review: measurement/collector.py, measurement/link_metrics.py, measurement/app_metrics.py, docs/tv3-integration-contract.md, tests/test_collector.py và tests/test_link_metrics.py. Có thể chọn tên khác nếu chức năng và interface tương đương.

1. Tách reader đọc counter thật khỏi pure function tính delta; unit test không cần root/Mininet.
2. Đọc byte, packet, drop/error counter bằng ip -s -j link hoặc sysfs trong đúng namespace. OVS port counter có thể dùng đối chiếu; không dùng speed 10000 của veth làm capacity.
3. Lấy capacity bằng tc/HTB và lưu raw tc. Với RX ở một endpoint, capacity hướng nhận phải đối chiếu egress phía peer; ghi rõ điểm đo và hướng. Khi không xác minh được tc, đánh dấu capacity chưa xác minh thay vì ghi “đã đo”.
4. Sampling danh định 1 giây; mỗi mẫu ghi UTC, monotonic_ns, boot ID, interface, ifindex, namespace identity, session/profile/hash và raw counter. Ghi thời gian đọc thực tế; không giả định mọi interface được đọc đồng thời.
5. Tính mỗi delta với hai mẫu cùng identity và delta_t thực. Không cộng traffic của hai đầu cùng link thành một lưu lượng vì sẽ đếm trùng. Chọn endpoint chuẩn cho metric từng link, giữ peer counter để kiểm chứng.
6. Giữ raw cả warmup; chỉ dùng cửa sổ nằm trọn trong measurement interval cho thống kê chính. Với cửa sổ cắt qua ranh giới warmup/end, bỏ hoặc ghi riêng; không tự nội suy byte chính xác nếu không có phép đo hỗ trợ.
7. Collector lỗi phải lưu partial và báo thiếu coverage. Mất reader/counter không được tự biến thành 0 Mbps hay 0% utilization.

### 6.3. Công thức và trạng thái bắt buộc

~~~text
dt_s = (mono_ns_end - mono_ns_start) / 1e9
tx_mbps = (tx_bytes_end - tx_bytes_start) * 8 / dt_s / 1e6
rx_mbps = (rx_bytes_end - rx_bytes_start) * 8 / dt_s / 1e6
tx_util_pct = 100 * tx_mbps / capacity_tx_mbps
rx_util_pct = 100 * rx_mbps / capacity_rx_mbps
utilization_pct = max(tx_util_pct, rx_util_pct)
~~~

- dt≤0, capacity≤0, counter âm/reset, ifindex/namespace/session đổi: giá trị invalid hoặc counter_reset, giữ nguyên raw và lý do. Theo metrics-spec hiện tại, không nối counter qua reset và không tự giả định wrap-around.
- Mẫu đầu chỉ lập baseline counter, chưa đủ tính throughput.
- Giá trị thiếu dùng null trong JSON, ô trống trong CSV; kèm value_status và reason.
- Không ép utilization vượt 100% về 100 để làm đẹp. Giữ raw, đánh giá độ dài cửa sổ/burst/shaping và ghi cảnh báo chất lượng khi cần.
- Không gọi tx_dropped/rx_dropped là tỷ lệ loss đầu cuối; ICMP loss và TCP retransmit là đại lượng riêng.

Để đáp ứng phần giải thích độ trễ truyền trong E04, xuất riêng d_trans_ms lý thuyết: với L byte và R Mbps, d_trans_ms = L × 8 / (R × 10^6) × 1000. Ghi L là frame ứng dụng hay gồm header nào và R lấy ở link nào. Đây là phép tính lý thuyết cho lượng dữ liệu qua một link, không phải RTT đo được và không thay app_response_ms/residual estimate.

**Schema dòng đo đề xuất:** run_id, config_id, workload_config_hash, hash_schema_version, network_session_id, network_config_hash, profile, boot_id, link_name, interface, peer_interface, namespace_id, ifindex, measurement_point, tx_direction, rx_direction, window_start/end_utc, window_start/end_mono_ns, window_s, capacity_tx/rx_mbps, delta bytes/packets/drops/errors, tx/rx_mbps, tx/rx_util_pct, utilization_pct, value_status, reason, raw_reference. Chốt schema bằng fixture có nhãn với TV2 trước khi viết renderer.

### 6.4. Tránh collector làm runner bị báo bận

Runner hiện từ chối bắt đầu khi networkctl status có active_commands. Vì vậy **không chạy một collector sống lâu bằng networkctl exec rồi mới Start workload**. Các lệnh đọc host counter ngắn cũng có thể đụng race admission nếu bắt đầu không đúng thời điểm.

TV2/TV3 cần chốt hook sau kiểm tra admission của runner, trước barrier phát tải: collector xác nhận ready và có mẫu nền; sau đó mới release client. Nếu dùng exec để đọc host namespace, command phải ngắn, argv cố định và có timeout; test đồng thời với runner. Nếu dùng namespace reader khác, TV1 xác minh cách tìm identity; không suy đoán PID từ chuỗi tên process hoặc giữ PID qua reboot. Không để API chạy root để giải quyết việc này.

**Điều kiện bàn giao:** trên VM, A và B có đủ inventory 10 link, hai chiều có nguồn đọc rõ; các cửa sổ hợp lệ đối chiếu được raw/tc; counter reset/missing được phát hiện; c1/c2 đi đúng spine theo B. Không yêu cầu traffic ở link không được workload dùng phải lớn hơn 0.

## 7. Gói công việc C — Ghép workload, cửa sổ và provider backend

**DRI:** TV3 cho metrics/exporter; TV2 cho runner/API/deploy hook. **Task:** N18-015 và tích hợp E04.

### 7.1. Dùng đúng định danh và nguồn ứng dụng

- Web run_id là job_id do backend cấp, hiện là 32 ký tự hex. Baseline dùng tên timestamp riêng; không thay baseline ID vào URL của một web run khác.
- config_id là tên logic workload; config_record_id là version bất biến trong backend; profile A/B là cấu hình mạng. Không dùng lẫn ba khái niệm này.
- workload_config_hash và hash_schema_version lấy từ config/runner summary; không tự hash lại bằng thuật toán khác. Schema 2 không bao gồm profile, nên cùng workload A/B có thể cùng hash. network_config_hash của A và B thường khác nhau vì luật forwarding khác; không yêu cầu chúng bằng nhau.
- network_session_id, profile, network_config_hash và windows phải gắn với đúng lượt. Monotonic chỉ so trực tiếp giữa dữ liệu trong cùng guest/boot; UTC dùng truy vết, không thay monotonic tính khoảng đo.
- requests.csv chứa app_response_ms, server_proc_ms, server_service_ms, network_residual_est_ms, residual_valid, send_mono_ns, recv_mono_ns, req_bytes_sent, resp_bytes_received, status, is_warmup và định danh. Đọc schema thực tế từ code, không căn theo phần mô tả cũ còn ghi “9 cột”.
- Loại warmup và request không hợp lệ đúng quy tắc parser. Residual âm phải giữ raw nhưng loại khỏi thống kê residual; không ép thành 0. ICMP RTT, app response và residual estimate phải có nhãn riêng.
- Goodput dùng tổng byte hợp lệ chia đúng measurement window, tách c2s/s2c; không chia cho khoảng giữa request đầu/cuối để thổi tăng kết quả.

### 7.2. File và đường dẫn provider hiện có

~~~text
/var/lib/nhom18-tv3/                       # ví dụ NHOM18_TV3_PROVIDER
  <web_run_id>/
    metrics.json                         # trả qua /telemetry
    alerts.json
    recommendations.json
    raw/counters.jsonl
    raw/tc.json
    raw/source-summary.json
    raw/requests.csv                      # nếu sao chép được phép để đối chiếu
  <run_a_id>--<run_b_id>/
    compare.json
    raw/validation.json
~~~

Đây là cấu trúc đích đề xuất trong phạm vi provider root, không phải các file đã tồn tại trên VM. Raw reference được tính tương đối từ **provider root**, không phải từ thư mục chứa metrics.json. Đường dẫn tuyệt đối, ../ và symlink ra ngoài bị backend từ chối. Nếu raw nguồn nằm trong vùng worker root-only, TV2/operator cung cấp bản sao được phép hoặc cơ chế đọc cố định; không đổi quyền toàn bộ raw/worker journal để API ghi tùy ý.

### 7.3. Envelope mà backend đang kiểm tra

Ví dụ sau chỉ minh họa schema; các placeholder và số mẫu minh họa không phải số đo, không được dùng để nghiệm thu:

~~~json
{
  "schema_version": 1,
  "run_id": "<job_id thực>",
  "data_source": "real",
  "workload_config_hash": "<hash từ runner summary>",
  "profile": "A",
  "network_session_id": "<session của lượt>",
  "windows": {"<sao chép toàn bộ object windows từ summary>": "<không tự dựng lại>"},
  "units": {"throughput": "Mbps", "utilization": "percent", "latency": "ms"},
  "sample_count": 1,
  "validity": {"measurement_window_complete": true, "coverage_ok": true},
  "raw_source": [{"relative_path": "<run_id>/raw/counters.jsonl", "sha256": "<SHA256 file thật>"}],
  "data": {"contract_version": 1, "series": [], "summary": {}}
}
~~~

Yêu cầu hiện hành từ backend/web/results.py:

1. schema_version phải là integer 1; data_source phải là real cho kết quả nghiệm thu. Không đổi nhãn local_loopback/synthetic thành real để qua kiểm tra.
2. run_id, workload_config_hash, profile, network_session_id và **toàn bộ windows** phải bằng dữ liệu runner của job được yêu cầu. Cùng độ dài cửa sổ nhưng khác metadata vẫn không khớp.
3. sample_count phải là integer >0, không dùng boolean. TV3 phải định nghĩa rõ đó là số mẫu/cửa sổ đã đánh giá; số alert không phải sample_count.
4. units phải là object không rỗng; validity phải là object; data không null. alerts.json và recommendations.json phải có data là array.
5. raw_source là list không rỗng; mỗi phần tử hiện chỉ gồm relative_path và sha256. File phải tồn tại trong provider root và khớp SHA256. Không thêm metadata vào phần tử raw_source làm sai validator; đặt metadata ở field khác.
6. Backend thêm data_status=ready và provider_sha256 khi đọc hợp lệ. TV3 không tự khai ready để bỏ qua kiểm tra.
7. Phần data chi tiết chưa được backend khóa bằng schema chuyên ngành. contract_version/series/summary ở ví dụ là **đề xuất cần TV2/TV3 thống nhất**, không phải field renderer hiện đã hỗ trợ.

### 7.4. Trạng thái dữ liệu và xuất file an toàn

| Trạng thái API hiện tại | Ý nghĩa | UI cần hiển thị |
|---|---|---|
| dependency_unavailable | Chưa cấu hình provider hoặc root không có | Chưa có nguồn TV3 |
| pending | Provider root có nhưng chưa có file cho lượt | Đang chờ kết quả TV3 |
| invalid | Envelope/provenance/checksum sai | Dữ liệu không hợp lệ, hiện reason |
| ready | Envelope/source hợp lệ | Render dữ liệu cùng validity; ready không tự chứng minh thuật toán đúng |

GET TV3 thường trả HTTP 200 ngay cả pending/invalid; phải đọc data_status. Compare thiếu provider/file trả 503, invalid provider có thể trả 409. Không biến 200 thành kết luận có metric.

Chỉ xuất data=[] cho alert/recommendation khi đã đánh giá trên mẫu thật đủ điều kiện và không có mục nào. Nếu coverage thiếu, ghi assessment_state=insufficient_data, validity và lý do trong hợp đồng được chốt; UI không được ghi “không nghẽn”. Với không có mẫu thật nào, không chế sample_count=1 để qua validator; giữ pending/diagnostic và phối hợp TV2 bổ sung trạng thái thiếu dữ liệu nếu cần.

Raw đã dùng làm nguồn phải bất biến. Exporter ghi file tạm, flush/fsync và atomic rename; JSON nghiêm ngặt, không NaN/Infinity. Kết quả cuối không bị sửa ngầm; nếu cần tính lại bằng rule version khác, lưu phiên bản/phân tích mới và chốt cách chọn với TV2. Các file live phải tách khỏi raw/kết quả cuối, có sequence và trạng thái provisional riêng.

### 7.5. Tích hợp lifecycle là đầu việc chung bắt buộc

Hiện backend/web/worker.py execute_run chỉ khởi chạy runner, chưa khởi chạy collector. TV2 cần một PR nhỏ để nối API của collector TV3:

1. Sau admission hợp lệ, cấp context cố định: job_id, config snapshot/hash, network session/hash/profile, nơi ghi raw được bảo vệ và identity ownership.
2. Khởi chạy collector bằng argv đóng/allowlist từ release bảo vệ; không nhận shell hoặc đường dẫn executable từ browser. Collector ready trước khi release workload; nếu không ready thì báo lỗi/thiếu monitoring rõ ràng theo chế độ chạy đã chốt.
3. Collector chạy cùng lượt, có heartbeat/health; cancel/failure/reboot không để lại tiến trình ngoài ownership.
4. Sau workload, thu mẫu cuối và stop/await collector; giữ partial khi lỗi. Exporter dùng summary/windows thật, kiểm tra coverage rồi xuất provider.
5. API đọc được provider bằng quyền tối thiểu; xác minh NHOM18_TV3_PROVIDER thực sự có trong môi trường service và restart API có kiểm soát khi thay config. Không chỉ export biến ở terminal rồi cho rằng systemd đã nhận.
6. Worker/run state và provider state được trình bày riêng. Workload succeeded nhưng collector thiếu không được quảng cáo là monitoring đã đạt.

**Điều kiện bàn giao:** một web run thật có telemetry ready đúng job; thay một raw byte bị invalid; sai run/session/windows bị từ chối; collector failure/cancel có partial và không làm hỏng testbed. Test thêm đường provider/root thiếu, quyền đọc thiếu và exporter đang ghi file để bảo đảm không đọc nửa JSON.

## 8. Gói công việc D — Detect, Alert và Recommend

**DRI:** TV3. **Task:** N18-023/N18-027/N18-031, E05/E06.

### 8.1. Detect dựa trên bằng chứng

Đề xuất monitoring/detect.py và monitoring/alerts.py; dùng pure function nhận metric đã chuẩn hóa để test. Kết luận phải có link + direction + time window, không chỉ một chữ “nghẽn”.

Luật cần kết hợp: utilization cao trong các cửa sổ liên tiếp, goodput/throughput có dấu hiệu plateau trong pilot có offered-load thay đổi phù hợp, và app response/residual tăng so với baseline cùng loại mẫu. Không suy ra plateau từ một điểm hoặc chỉ vì throughput bằng nhau trong vài giây ở tải cố định. Nếu chỉ đủ bằng chứng utilization cao, gọi “high utilization/suspected bottleneck” với mức chắc chắn tương ứng; không tự nâng thành bottleneck đã xác nhận.

docs/thresholds.md phải ghi threshold, số cửa sổ liên tiếp, baseline_run_id, mẫu n, cách lấy ngưỡng từ pilot, giới hạn và rule_version/hash. Khóa ngưỡng trước phép đo chính; nếu đổi thì tạo version mới và phân tích lại có nguồn. Các ngưỡng minh họa chưa hiệu chỉnh không được trình bày như ngưỡng thực nghiệm đã chốt.

Alert đề xuất có alert_id, run_id, rule_id/version, severity, assessment_state, link_name, interface/direction, window_start/end, observed values + units, thresholds, explanation và evidence references. Fixture và schema phải được TV2 review trước khi render.

### 8.2. Recommend chỉ đề xuất hành động

Đề xuất monitoring/recommend.py. Một khuyến nghị thử B cần đồng thời: run profile A hợp lệ, tải/flow mapping có khả năng dùng cả c1/c2, bằng chứng Spine1 tải cao, Spine2 còn headroom đã đo cùng điều kiện và dữ liệu đủ tin cậy.

Nếu một flow chỉ từ c1 hoặc mọi flow đều từ c1, profile B vẫn đi Spine1; không hứa tăng băng thông. Khi cả hai đường bão hòa, thiếu coverage, sai mapping, profile/hash unknown hay dữ liệu quá cũ: từ chối đề xuất chuyển B và giải thích. Profile B không phải ECMP và không tự cân bằng tùy tải.

Recommendation đề xuất có recommendation_id, source_alert_ids, run_id, rule_version, current_profile, suggested_profile, rationale, measured preconditions, expected_effect dưới dạng giả thuyết, confidence, expires_at/staleness, operator_confirmation_required=true. TTL cụ thể phải được chốt theo pilot; chưa có TTL hiện hành được backend đảm bảo.

TV3 không gọi Apply tự động. Khi operator xem đề xuất từ lượt cũ, TV2/worker phải xác minh lại current session/hash và testbed idle trước thao tác. Confirm/Ignore/Apply/rollback vẫn thuộc interface đã có; sau Apply phải verify rồi đo lại cùng workload mới đánh giá cải thiện.

### 8.3. Bộ test phải có

| Nhóm | Ca cần kiểm tra |
|---|---|
| Dương tính | Nghẽn có kiểm soát ở link/hướng biết trước; alert chỉ đúng link/window và truy raw |
| Âm tính | Tải thấp, service delay server tăng nhưng link không bão hòa, một spike ngắn |
| Thiếu dữ liệu | Counter reset, mất mẫu, tc thiếu, window không trùng, sample_count không đủ |
| Chọn đường | A, B, một nguồn c1, cả c1/c2, endpoint order/subset khác |
| Recommend | Spine1 bận/Spine2 còn chỗ; cả hai bận; dữ liệu cũ; profile B sẵn; run khác session |
| An toàn | Tạo alert/recommend không làm thay đổi flow table; Apply chỉ sau operator và khi idle |

**Điều kiện bàn giao:** alert/recommendation JSON qua backend đúng envelope; TV4 xác minh ca dương và âm trên VM; raw chứng minh lý do. Unit test có input tổng hợp chỉ chứng minh logic rule, không chứng minh hệ thống chẩn đoán đúng ngoài VM.

## 9. Gói công việc E — Compare A/B, thống kê và phần viết kết quả

**DRI:** TV3; TV2 chạy workload/runner, TV1 kiểm chứng đường, TV4 QA. **Task:** N18-035/N18-039/N18-043/N18-047, E08.

### 9.1. Kiểm tra cặp trước khi tính delta

Backend hiện yêu cầu hai run khác nhau, succeeded, thứ tự A rồi B, cùng workload_config_hash, cùng hash_schema_version được hỗ trợ, data_source=real, load_sustained=true và measurement_window_complete=true. TV3 bổ sung kiểm chứng raw, actual offered load từng flow, endpoint order/subset, kích thước/rate/service-delay, warmup/duration, môi trường/boot phù hợp, tc/queue/delay và đường đi.

Cùng config_id chưa đủ; tên logical có thể giữ nguyên dù nội dung đổi. Cùng workload hash cũng chưa tự chứng minh actual load hoặc điều kiện mạng tương đương. Hai session có thể khác nhau nhưng phải có bằng chứng điều kiện tương đương; hai network_config_hash A/B không bắt buộc giống nhau. Không so monotonic của hai boot khác nhau như chung một trục thời gian.

Chỉ khi kiểm chứng thật mới gán validity.network_condition_equivalent=true. Không ghi true để vượt validator. Cặp không hợp lệ phải giữ validation report và lý do; không xuất số “cải thiện” vào dataset chính. TV2/TV3 cần chốt cách API/UI hiển thị not_comparable: hiện provider v1 chỉ nhận kết quả Compare có network_condition_equivalent=true, chưa có response chuyên biệt cho mọi lý do TV3 từ chối cặp. Nếu cần mở rộng, làm PR hợp đồng nhỏ và giữ tương thích; tuyệt đối không giả ready.

### 9.2. Contract Compare hiện có

POST /api/v1/compare dùng body:

~~~json
{"run_a_id": "<job_id của A>", "run_b_id": "<job_id của B>"}
~~~

Provider đặt tại `<A_id>--<B_id>/compare.json`, có schema_version=1, data_source=real, input_provenance, validity, raw_source và data. input_provenance phải ánh xạ **đúng hai ID** tới workload_config_hash, network_config_hash, network_session_id, profile, windows lấy nguyên từ từng summary. File nguồn trong raw_source nằm trong provider root và khớp SHA256.

Phần data đề xuất gồm pair_validity/reasons, từng metric A/B + đơn vị/n, delta_absolute=B−A, delta_percent=100×(B−A)/A khi A≠0, favorable_direction và diễn giải. Với latency, delta âm có thể là tốt hơn; với goodput, delta dương có thể là tốt hơn. Nếu A=0/missing hoặc không đủ n thì delta phần trăm null kèm lý do, không Infinity và không chia cho epsilon để làm đẹp.

### 9.3. Ma trận và thống kê

- Tối thiểu A/B × 1/2/4/8 flows × 3 lần hợp lệ = **24 lượt hợp lệ**. Giữ cả các lượt lỗi/không hợp lệ ngoài tập tổng hợp, có lý do loại. Không coi matrix smoke ngắn của backend là kết quả chính thức.
- Chạy cả c1/c2 cho các mức ≥2 flow theo mapping đã chốt; một flow c1 không chứng minh dùng hai spine.
- Ghi offered load, config/seed, version code/rule, environment, raw checksum, thời gian và thứ tự chạy; cân nhắc luân phiên thứ tự A/B để kiểm soát trôi theo thời gian.
- Percentile dùng nearest-rank, ghi loại mẫu và n. Không gọi percentile trên trung bình từng run là P95 request. Tập rỗng→null. Không diễn giải P99 mạnh với n nhỏ.
- Qua các lần lặp: mean, sample standard deviation, min/max và số lần hợp lệ; phân biệt thống kê giữa-run với phân bố request trong-run. Với n<2, sample std không xác định.
- Tổng hợp utilization theo thời gian phải nêu cách lấy max/mean và trọng số dt; không cộng phần trăm hai chiều full-duplex rồi gọi mức sử dụng link.
- RQ1: tải và hiệu năng; RQ2: đúng bottleneck/link/hướng; RQ3: A/B cùng tải. Nêu cả trường hợp B không tốt hơn và nhiễu từ server processing/VM scheduling.

**Đầu ra:** analysis/compare.py hoặc tương đương; tests/test_compare.py; validation reports; results/summary.csv; results/figures; report/results.md; manifest liên kết từng ô bảng với run/raw/config; phần viết TV3 1.3, 1.4, 2.4 metrics, 2.5 cho TV4 biên tập theo đề cương hiện hành.

## 10. Phân công phần nối backend và dashboard

| Việc | TV3 | TV2 | TV1/TV4 |
|---|---|---|---|
| Collector, công thức, metric, Detect/Recommend/Compare | Triển khai, test, cung cấp raw | Cung cấp workload/context | TV1 review phương pháp; TV4 kiểm chứng |
| Schema data chi tiết và fixture | Soạn, version hóa, giải thích units/validity | Review khả năng render, ký chốt contract | TV1 chốt nếu có xung đột |
| Hook launch/ready/stop collector, cancel/recovery | Cung cấp API/CLI cố định, ownership và lỗi | Nối runner/worker, test hồi quy | TV1 hỗ trợ namespace nếu cần; TV4 test lỗi |
| Provider export | Ghi đúng envelope, atomic và checksum | Deploy env/quyền; API validate | TV4 kiểm tra tamper/missing/stale |
| Realtime | Cung cấp snapshot/sequence/provisional/coverage | Hợp đồng live, API transport/poll/SSE và renderer | TV4 kiểm tra freshness và reconnect |
| Bảng link, inspector, chart | Định nghĩa metric/link alias, cung cấp dataset | Triển khai UI, trạng thái thiếu dữ liệu | TV4 đối chiếu UI với raw/API |
| Alert/recommendation trên UI | Nội dung rule/explanation/evidence | Render card và chọn recommendation | TV1 kiểm tra an toàn Apply |
| Confirm/Ignore/Apply/Verify | Đề xuất, không điều khiển mạng tự động | Dùng API operator và guard hiện có | TV1 sở hữu network; TV4 kiểm thử |
| Compare và ma trận | Thuật toán/validation/thống kê | Chạy cùng config, UI chọn cặp và hiển thị | TV1/TV4 nghiệm thu |

### Checklist cụ thể TV2 cần nhận từ TV3

1. File contract có version, ví dụ fixture ghi rõ synthetic và một bộ output thật khi đã có.
2. Tên field/đơn vị; canonical link IDs và alias UI; cách phân chiều và giá trị null/invalid.
3. Cách khởi chạy collector, tín hiệu ready, nơi ghi context/raw, cách stop/cancel, exit code và trạng thái partial.
4. Một web run thật để GET telemetry/alerts/recommendations; một cặp A/B thật để POST Compare; SHA nguồn/raw manifest.
5. Giải thích data_status/validity/assessment_state, thời điểm file xuất hiện và cách nhận biết stale.

### Checklist cụ thể TV2 cần hoàn thiện khi nhận

1. Cấu hình provider trong service; hiển thị rõ backend/worker status và trạng thái nguồn TV3.
2. Bảng 10 link có direction/window/capacity/throughput/utilization/drop/validity; inspector đọc link được chọn, không lấy metric cả run thay số đo link.
3. Chart time series từ counter thật, loại warmup/invalid; phân biệt kết quả cuối với live/provisional và hiển thị timestamp/freshness.
4. Refresh khi provider được tạo sau terminal event. Việc chỉ load lúc mở trang hoặc run vừa kết thúc có thể bỏ lỡ exporter chạy chậm; thêm poll có giới hạn hoặc sự kiện provider riêng, dừng khi logout/run đổi. Không coi SSE job tự mang telemetry.
5. Alert/recommendation có lý do/raw reference; thiếu data không hiển thị “không nghẽn”; recommendation không tự chuyển thành Apply.
6. Compare phân biệt số app metric từ /metrics với kết luận chính thức từ TV3; cặp bị từ chối không có nhãn cải thiện hay delta “đã kiểm chứng”.
7. Giữ các sửa lỗi UI đã được Codex yêu cầu trong review PR #18 thành PR/commit TV2 riêng; TV3 không sửa nhầm phần transport/idempotency/recovery của dashboard.

## 11. Thứ tự PR và lịch thực hiện đề xuất

Không dồn tất cả vào một commit lớn và không chờ xong dashboard mới viết collector. Thời lượng dưới đây là ước lượng công việc, cần điều chỉnh theo khả năng VM/nhân lực; deadline chính thức của môn phải được TV1 xác nhận riêng.

| Thứ tự | PR/gói đề xuất | Thời lượng dự kiến | Bằng chứng để chuyển bước |
|---|---|---|---|
| 1 | TV3-A: baseline R1/R2 + VM evidence | 0,5–1 ngày | Test hồi quy, raw A/B, review; chưa tự merge |
| 2 | TV3-B: collector + tc/delta/namespace + schema | 1–2 ngày | Unit reset/missing và pilot VM có đủ link; bàn giao schema sớm cho TV2 |
| Song song 2 | TV2 bridge: lifecycle collector + provider config | 0,5–1 ngày phối hợp | Run/cancel/failure không rò tiến trình, context đúng |
| 3 | TV3-C: app/link windows + exporter + backend contract tests | Khoảng 1 ngày | Một web run thật có provider/API ready đúng nguồn |
| 4 | TV3-D: Detect/threshold/Recommend | 1–2 ngày | Test dương/âm; alert/recommendation thật qua API |
| Song song 3–4 | TV2 UI: link table/chart/refresh/live contract | 1–2 ngày phối hợp | UI đối chiếu raw; live được ghi rõ và test riêng |
| 5 | TV3-E: Compare/validation/multi-run statistics | 1–2 ngày cộng thời gian đo | Cặp hợp lệ/không hợp lệ được xử lý đúng; ma trận 24 lượt hợp lệ |
| 6 | Audit số liệu, tài liệu vận hành và bàn giao TV4 | Khoảng 0,5 ngày | Tái lập, manifest, report/RQ, review độc lập |

### Chọn base branch đúng

- Nhánh TV3 hiện bám main e55d0f3 nên chưa có backend web. Baseline và collector thuần có thể review riêng đối với main; không cần mang toàn bộ UI vào PR đó.
- Phần exporter/contract test cần code backend tại SHA thống nhất. TV1 phải chốt nhánh tích hợp/stack PR cùng TV2 trước khi mở PR phụ thuộc; có thể dùng nhánh backend đã xác nhận làm base. Không mặc nhiên coi draft PR #16 đã được duyệt.
- Mỗi PR ghi base/head SHA, task ID, file, lệnh/exit code/môi trường, evidence được phép chia sẻ, giới hạn, reviewer và phụ thuộc PR khác.
- Không force-push/overwrite nhánh thành viên khác hoặc merge toàn bộ fork vào main để “đồng bộ”. Sau merge phải kiểm tra commit thực tế và chạy lại test thích hợp.

## 12. Bộ kiểm thử và tiêu chí nghiệm thu cuối

### 12.1. Test tự động cần bổ sung

| Nhóm | Điều kiện bắt buộc |
|---|---|
| Baseline | R1/R2; profile/session/hash đổi; timeout/lỗi server; raw partial/exit code |
| Collector | dt thực; ifindex/namespace/session đổi; counter giảm; tc thiếu; reader lỗi; không điền 0 giả |
| App metrics | Warmup-only, empty/all-error CSV, residual âm, goodput hai chiều và cửa sổ đầy đủ |
| Detect/Recommend | Dương/âm, spike, server delay, insufficient data, cả hai spine bão hòa, c1-only, stale |
| Provider | Missing/pending; đúng envelope; sai run/hash/session/windows; sample_count=0/bool; NaN/Infinity; raw thiếu/tamper; traversal/symlink; atomic publication |
| Compare | Hai run trùng, sai thứ tự, failed/cancelled, hash/schema khác, load không sustained, window thiếu, tc khác, raw không khớp; A=0/n nhỏ |
| Lifecycle | Collector không ready, chết giữa run, cancel, API restart, worker/runner lỗi, reboot/recovery; không tự replay thao tác mạng |
| UI E2E | Render đúng link/đơn vị/nguồn, pending→ready, invalid/missing, exporter trễ, live/final, reconnect và Confirm/Ignore/Apply |

### 12.2. Kịch bản nghiệm thu VM tích hợp

1. VM Ubuntu 24.04, SHA nguồn và package versions được ghi; clone/setup theo tài liệu, kiểm tra không có testbed của người khác.
2. Operator dựng A bằng interface hiện có; TV2 chạy workload thật, TV3 collector ghi trong cùng lượt. Sau terminal, provider khớp summary/windows và API nhận ready.
3. TV4 chọn một window/link, tính tay delta bằng raw và dt, đối chiếu tc, CSV, API, UI; kiểm tra cả hướng tải chính và chiều ACK/request còn lại.
4. Chạy tải thấp: không có false positive. Chạy pilot quá tải có kiểm soát: xác định đúng link/hướng hoặc báo nghi ngờ đúng mức bằng chứng; không sửa raw để đáp ứng rule.
5. TV3 đưa recommendation hợp lệ nếu đủ điều kiện. Ignore giữ flow table; Apply chỉ sau Confirm và workload đã dừng; kiểm tra audit, verify và lỗi rollback theo QA hiện có.
6. Chạy B với cùng workload hiệu lực, xác minh c1→Spine1/c2→Spine2 bằng raw counter/PCAP/flow dump; đo lại, Compare chỉ ready nếu qua mọi guard.
7. Thử cặp không cùng tải/thiếu tc/counter reset; không nhận kết luận cải thiện. Thử raw tamper và file provider chưa có; UI hiển thị đúng trạng thái.
8. Thử cancel/collector failure/restart theo kế hoạch có kiểm soát; giữ partial, kiểm tra process ownership, không xóa tài nguyên của người khác.
9. Hoàn thành ma trận và review TV4/TV1; lưu liên kết từ bảng/figure tới raw/run. Bước người nhận tự chạy phải có người chạy thực, không lấy unit test AI thay E09.

### 12.3. Chỉ coi phần TV3 hoàn thiện khi

- [ ] Baseline sửa R1/R2 và có VM evidence đã review.
- [ ] Counter/metric cho 10 link, directions, tc và time window đối chiếu được raw.
- [ ] App metrics cùng run/window với workload, tách các loại latency/goodput.
- [ ] Provider/backend contract pass bằng test và bằng run thật.
- [ ] Detect và Recommend có rule/version/threshold, test dương và âm, không tự Apply.
- [ ] Dashboard nhận và render dữ liệu thật; live monitoring được kiểm chứng nếu tuyên bố hỗ trợ trong lúc chạy.
- [ ] Compare từ chối cặp sai; ma trận và thống kê có ≥3 lượt hợp lệ/ô.
- [ ] Tài liệu chạy lại, figures/results và giới hạn/RQ được bàn giao TV4.
- [ ] PR đã được reviewer khác xem; TV4 QA và TV1 duyệt. Chỉ sau đó cập nhật checklist/gate tương ứng.

## 13. Prompt giao Claude Code

Có thể gửi toàn bộ file report này cùng đoạn dưới. Claude cần truy cập repo và VM thật hoặc báo đúng phần chưa có môi trường; không được lấp khoảng trống bằng số liệu mô phỏng.

> Bạn là IMPLEMENTER cho phần TV3 của Nhóm 18. Codex là reviewer độc lập. Đọc AGENTS.md, CLAUDE.md, report này, Issue #10, metrics-spec, workload-spec, network-handoff, topology/model.py và code/tests HEAD trước khi làm. Nhiệm vụ lần này là TV3: baseline/collector/metrics/Detect/Alert/Recommend/Compare và interface bàn giao TV2; không làm lại module TV1 hoặc dashboard TV2. Các hướng dẫn ưu tiên #5/#6 dành cho bàn giao TV1 không có nghĩa TV3 phải chờ chúng mới viết collector.
>
> Trước tiên xác minh branch/SHA hiện tại. Bản baseline được review là ea5d194 trên fork HoanghAohaN53, backend là PR #16 SHA 322fda5 và dashboard tích hợp PR #18 SHA e8d2647, đều chưa merge main ở ngày chốt report. Nếu có cập nhật mới, đọc diff trước và không ghi đè work đã có.
>
> Làm PR TV3-A trước: sửa R1 gắn nhãn sai profile/session/hash và R2 bỏ thu/dọn server khi exception; bổ sung test hồi quy và giữ raw partial. Chạy unit test thật; chạy Ubuntu VM khi có môi trường rảnh; ghi command/exit code/environment/SHA/evidence. Không tự kết luận VM pass nếu chỉ dùng FakeRunner. Không tự merge hay đánh dấu nghiệm thu.
>
> Tiếp theo làm lần lượt gói B/C/D/E trong report bằng PR nhỏ: collector đúng namespace/tc/dt cho 10 link; ghép request log/window của runner; exporter đúng provider v1; Detect/threshold/Recommend; Compare và thống kê. Gửi schema cho TV2 ngay khi collector có cấu trúc ổn định, không chờ toàn bộ xong. Các tên module mới trong report là đề xuất; tránh trùng module đã có trên HEAD.
>
> Backend /telemetry đọc metrics.json của TV3; /metrics là thống kê request CSV do backend tính. Provider phải khớp run_id/workload hash/profile/session/toàn bộ windows và raw_source checksum. Backend hiện chỉ đọc file; nó chưa tự launch collector và provider kết quả cuối chưa bảo đảm live. Phối hợp TV2 làm lifecycle hook và hợp đồng live/renderer; không hạ validator, không mở root socket ra HTTP, không chạy API root và không tự sửa sâu runner/UI khi chưa thống nhất người phụ trách.
>
> Mọi số liệu minh họa phải ghi synthetic và chỉ ở tests/fixtures; không dùng làm raw measurement. Không mn -c, không pkill toàn cục, không stop testbed người khác, không tự Apply khi workload đang chạy. Profile B là static OpenFlow theo client subnet, không ECMP, không self-healing.
>
> Sau mỗi PR, trả về task ID, file thay đổi, base/head SHA, lệnh đã thực sự chạy và exit code, môi trường, raw/evidence được phép chia sẻ, điều chưa kiểm chứng, người nhận bàn giao. Ghi docs/ai-prompts-verification-log.md. Chờ Codex review, sửa nhận xét, rồi TV4 kiểm chứng và TV1 duyệt/merge. Nếu thiếu VM, vẫn làm phần pure logic/contract test có thể kiểm chứng và ghi CHƯA XÁC MINH VM; không báo toàn bộ phần TV3 đã hoàn thành.

## Phụ lục A. Kiểm thử reviewer đã thực sự chạy

**Môi trường:** macOS ARM64, Python 3.13.5. Source TV3 được dựng trong checkout tạm bằng base main e55d0f3 và đúng bốn file của commit ea5d194 tải từ GitHub; Git blob SHA từng file được đối chiếu trước test. Đây không phải chạy Ubuntu Mininet.

| Lệnh/probe | Working directory hoặc nguồn | Kết quả |
|---|---|---|
| python3 -m unittest tests.test_baseline -v | /private/tmp/nhom18-tv3-review-ea5d194 | 10 test đạt, exit 0 |
| python3 measurement/baseline.py --dry-run | Cùng checkout TV3 | 8 bước: 4 ping rồi 4 iperf3; exit 0 |
| python3 -m unittest discover -s tests -v | Cùng checkout TV3 | 40 test được liệt kê: 38 đạt, 2 loopback test bị skip; exit 0 |
| .venv/bin/python -m unittest tests.test_web_backend.ProviderContractTests -v | Checkout backend tại SHA 322fda5 | 4 test đạt, exit 0; fixture contract tổng hợp |
| ProfileChanges probe | FakeRunner chuyển A→B giữa bước | Return 0 nhưng CSV ghi A cho cả bốn bước; xác nhận R1 ở mức logic |
| ClientTimeout probe | FakeRunner ném TimeoutExpired sau start server | Return 1; finish không được gọi; thiếu raw server/log bước lỗi; xác nhận R2 ở mức logic |

Hai loopback test bị skip không được tính như đã kiểm chứng TCP. Backend contract tests chỉ chứng minh validator xử lý fixture, không chứng minh TV3 đã cung cấp output đo thật. Reviewer chưa chạy baseline mới/collector trên Ubuntu VM trong lần review này. Không có code triển khai, PR, merge hay trạng thái task nào được reviewer thay đổi.

## Phụ lục B. Probe tái hiện R1 và R2 để Claude chuyển thành regression test

Đoạn này dùng dữ liệu tổng hợp từ tests/test_baseline.py, chỉ chạy trong checkout có baseline.py tại commit được review. Không phải công cụ đo mạng và không dùng output của nó làm evidence VM.

~~~bash
python3 - <<'PY'
import contextlib
import csv
import io
import json
import subprocess
import tempfile
from pathlib import Path
from measurement import baseline
from tests.test_baseline import FakeRunner

class ProfileChanges(FakeRunner):
    def __init__(self):
        super().__init__(profile='A')
        self.observed = []

    def run(self, host, argv, timeout):
        if self.observed:
            self.profile = 'B'
        self.observed.append(self.profile)
        return super().run(host, argv, timeout)

with tempfile.TemporaryDirectory() as directory:
    runner = ProfileChanges()
    with contextlib.redirect_stdout(io.StringIO()):
        rc = baseline.main(['--out-root', directory, '--no-iperf3'], runner=runner)
    output = next(Path(directory).iterdir())
    with (output / 'baseline-summary.csv').open() as stream:
        reported = [row['profile'] for row in csv.DictReader(stream)]
    print(json.dumps({'probe': 'R1 synthetic', 'rc': rc,
                      'execution_profiles': runner.observed,
                      'reported_profiles': reported}))

class ClientTimeout(FakeRunner):
    def __init__(self):
        super().__init__()
        self.started = False
        self.finished = False

    def start(self, *args):
        self.started = True
        return super().start(*args)

    def run(self, host, argv, timeout):
        if argv[0] == 'iperf3':
            raise subprocess.TimeoutExpired(argv, timeout)
        return super().run(host, argv, timeout)

    def finish(self, *args):
        self.finished = True
        return super().finish(*args)

with tempfile.TemporaryDirectory() as directory:
    runner = ClientTimeout()
    with contextlib.redirect_stdout(io.StringIO()):
        rc = baseline.main(['--out-root', directory, '--pairs', 'c1-a1'], runner=runner)
    output = next(Path(directory).iterdir())
    logs = [json.loads(line) for line in (output / 'baseline-log.jsonl').read_text().splitlines()]
    print(json.dumps({'probe': 'R2 synthetic', 'rc': rc,
                      'server_started': runner.started,
                      'server_finish_called': runner.finished,
                      'logged_phases': [entry['phase'] for entry in logs],
                      'server_raw_exists': (output / 'c1-a1/iperf3-c1-a1-server.json').exists()}))
PY
~~~

Sau khi sửa, Claude phải viết assertion cho hành vi mong đợi mới thay vì giữ probe chỉ in ra màn hình. Các regression test phải chứng minh không còn thành công giả và có cleanup/log ở nhánh lỗi.
