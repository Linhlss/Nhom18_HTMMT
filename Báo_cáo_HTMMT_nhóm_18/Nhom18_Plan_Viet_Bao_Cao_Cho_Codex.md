# NHÓM 18 — KẾ HOẠCH VIẾT BÁO CÁO DÀNH CHO CODEX

> **Loại tài liệu:** Đặc tả để Codex soạn báo cáo học thuật, **không phải** báo cáo hoàn chỉnh và không phải bằng chứng thực nghiệm.  
> **Môn:** Hệ thống và Mạng máy tính (MI4060).  
> **Cơ sở:** Feedback giảng viên (tên đề tài, bố cục hai chương), đề cương chi tiết Nhóm 18 và đặc tả sản phẩm đã chốt.  
> **Quy tắc cứng:** Đúng **2 chương**, mỗi chương **5 mục**; giữ nguyên tên và thứ tự mục bên dưới.

## 0. Yêu cầu tổng thể cho Codex

### 0.1. Nhiệm vụ

Viết **bản thảo báo cáo kỹ thuật bằng tiếng Việt** theo đề cương trong file này. Bản thảo phải mô tả rõ bối cảnh, câu hỏi nghiên cứu, Input/Output, mô hình hệ thống, phương pháp, thực nghiệm và kết quả/giới hạn. Tách bạch **kiến thức nền từ nguồn tham khảo** (Chương 1) với **thiết kế, triển khai và kiểm chứng của Nhóm 18** (Chương 2).

**Tên đề tài (dùng đúng nguyên văn):**

> **Nghiên cứu và xây dựng nguyên mẫu (prototype) giám sát, đánh giá cấu hình mạng Data Center Spine–Leaf cho lưu lượng AI Inference**

**Tên nhóm:** Nhóm 18.

**Sản phẩm mục tiêu:** prototype/testbed cho phép thực hiện quy trình:

`Tạo tải AI inference giả lập → Monitor → Detect → Recommend → Operator Confirm → Apply trên testbed → Verify → Compare`.

**Ranh giới:** không kết nối thiết bị Data Center thật; không self-healing; không tự quyết định/sửa cấu hình không có sự xác nhận; không dùng LLM/GPU thật; không tuyên bố đã khảo sát một doanh nghiệp cụ thể.

### 0.2. Nguồn tài liệu và mức độ tin cậy

Codex phải ưu tiên tài liệu được cung cấp trong repository theo thứ tự:

1. **Feedback của giảng viên** (ảnh/nội dung phản hồi, tên đề tài, bố cục Chương 1 và 2).
2. **Thông báo bài tập lớn MI4060** (tiêu chí topology; data flow & OSI/TCP-IP; RTT/`d_trans`/throughput/bottleneck; ít nhất một hướng AI; AI Prompts & Verification Log nếu có AI hỗ trợ code).
3. **`Nhom18_De_cuong_chi_tiet.md`** (phạm vi và yêu cầu chức năng đã chốt).
4. **Tài liệu kỹ thuật và mã nguồn thực tế của nhóm** (topology, config, scripts, test cases, log, CSV, biểu đồ, ảnh giao diện).
5. **Nguồn tham khảo học thuật/kỹ thuật uy tín có thể xác minh** được dùng để viết Chương 1. Ghi thông tin trích dẫn đầy đủ; không tạo trích dẫn giả.

Nếu không tìm thấy một file, tính năng hoặc kết quả thí nghiệm, ghi rõ **`[CẦN BỔ SUNG: ...]`**; không tự tạo số liệu, nguồn, thông số cấu hình, ảnh chụp, hiệu quả phần trăm hay tình trạng đã hoàn thành.

### 0.3. Nguyên tắc viết

- Văn phong học thuật, **ngắn, rõ, khách quan**, không kể lể, không quảng cáo, không tự xưng “AI đã làm...”.
- Không lặp lại cả quy trình `Detect → Recommend → Apply → Verify → Compare` ở mọi mục. Giới thiệu một lần tại **2.3**, các mục khác chỉ đề cập bước liên quan.
- Chỉ dùng cụm **“cấu hình tốt hơn trong các phương án đã kiểm thử”**; không tuyên bố tìm được cấu hình tối ưu toàn cục.
- Thuật ngữ thống nhất: *Spine–Leaf*, *AI inference workload*, *network emulation*, *link utilization*, *bottleneck*, *request/response*, *operator-approved Apply*, *baseline*, *single-path*, *flow-splitting*. Chỉ gọi **ECMP** nếu triển khai và kiểm chứng ECMP thật.
- Phân biệt **độ trễ truyền gói `d_trans = L/R`** (tính toán), **RTT** (đo khứ hồi) và **application response time** (bao gồm thời gian xử lý giả lập).
- Phân biệt **năng lực đường truyền (capacity/bandwidth)** với **throughput thực đo** và **offered load**.
- Chương 1 dùng tài liệu tham khảo; Chương 2 sử dụng minh chứng từ code/log/thực nghiệm của nhóm. Hạn chế lặp lý thuyết ở Chương 2.
- Các ngưỡng cảnh báo, payload và bandwidth nếu chưa được chọn chính thức phải để placeholder, không tự chọn như thể đã chốt.
- Kết quả trên Ubuntu VM/Mininet chỉ đại diện cho **testbed đang đánh giá**, không được suy rộng sang Data Center vật lý.
- Bản thảo nên dùng bảng và sơ đồ đúng lúc; mọi hình/bảng phải có tên, giải thích trong văn bản và nguồn (nếu không tự tạo).

### 0.4. Kết cấu bắt buộc

- Trang bìa đơn giản: **tên đề tài** và **NHÓM 18** (không nền trang trí, không thêm thông tin không được cung cấp).
- Mục lục (nếu xuất báo cáo dài).
- **Chương 1. CƠ SỞ LÝ THUYẾT** — 1.1 đến 1.5, giữ nguyên tên đề mục.
- **Chương 2. THIẾT KẾ HỆ THỐNG, TRIỂN KHAI VÀ THỰC NGHIỆM ĐÁNH GIÁ** — 2.1 đến 2.5, giữ nguyên tên đề mục.
- Tài liệu tham khảo.
- Phụ lục (nếu cần: bảng cấu hình, lệnh chạy, logs minh chứng, AI Prompts & Verification Log). **Không tạo Chương 3**.

---

# CHƯƠNG 1. CƠ SỞ LÝ THUYẾT

> **Mục đích chương:** cung cấp lý thuyết đủ để người đọc hiểu bài toán ở Chương 2; không mô tả như thể nhóm đã triển khai hay đã đo được số liệu.

## 1.1. Tổng quan kiến trúc mạng Data Center Spine–Leaf

**Cần trình bày theo thứ tự:**

1. Nêu nhu cầu kết nối máy chủ trong Data Center và vai trò của mạng chuyển mạch.
2. Giải thích các tầng **Leaf** và **Spine**, liên kết giữa chúng, đường đi east–west và ý nghĩa nhiều đường thay thế.
3. Giải thích khái niệm **network fabric**, khả năng mở rộng theo số leaf/spine và đặc điểm hop count ở mức kiến trúc.
4. So sánh khái quát Spine–Leaf với **traditional 3-tier** theo mục đích thiết kế; không khẳng định tuyệt đối một kiến trúc luôn vượt trội trong mọi trường hợp.
5. Giải thích **oversubscription** và điều kiện để một thiết kế đạt **non-blocking**; tuyệt đối không viết “mọi mạng Spine–Leaf đều non-blocking”.
6. Nêu vấn đề đường đi đa nhánh, chuyển tiếp L2/L3, yêu cầu ngăn loop/đảm bảo forwarding đúng.

**Hình/bảng bắt buộc:** sơ đồ nguyên lý 2 spine × 2 leaf; bảng so sánh ngắn Spine–Leaf và 3-tier.

**Không làm:** đi sâu GPU interconnect/NCCL hoặc thiết kế Data Center cấp nhà mạng không nằm trong scope.

**Cần dẫn nguồn:** tài liệu về Data Center fabric, Spine–Leaf và oversubscription.

## 1.2. Đặc thù lưu lượng AI Inference trong mạng Data Center

**Cần trình bày theo thứ tự:**

1. Phân biệt **AI training** và **AI inference** ở mức bối cảnh (ngắn), xác định nhóm chỉ nghiên cứu *inference serving request/response*.
2. Mô tả luồng **người dùng/client → dịch vụ AI → phản hồi**, đặc điểm request/response ở mức gói và kết nối.
3. Các tham số ảnh hưởng lưu lượng: **request size, response size, request rate, concurrent flows, inter-arrival time, server service delay**.
4. Phân biệt **latency mạng**, **RTT**, **server processing time**, **end-to-end response time**.
5. Giải thích vì sao workload mô phỏng có cấu trúc request/response phù hợp để **khảo sát ảnh hưởng mạng**, nhưng không thể xem là trace thực của một doanh nghiệp.
6. Định vị HTTP/TCP, IP và Ethernet ở các tầng giao thức liên quan (để nối sang mục 2.3).

**Hình/bảng bắt buộc:** sequence request/response đơn giản; bảng ý nghĩa và đơn vị các tham số workload.

**Không làm:** mô tả truyền đồng bộ giữa các GPU/cụm huấn luyện như trọng tâm; không hứa mô phỏng trung thực mọi đặc tính traffic của LLM production.

## 1.3. Bài toán nghẽn mạng và hiện tượng điểm nghẽn (Bottleneck)

**Cần trình bày theo thứ tự:**

1. Giải thích **congestion** khi nhiều luồng tranh chấp đường truyền/hàng đợi; nguyên nhân có thể liên quan capacity hữu hạn, burst và lập lịch/forwarding.
2. Định nghĩa **bottleneck link** và cách liên hệ với offered load, capacity, utilization, queueing.
3. Giải thích/định nghĩa các metric: **RTT, throughput tổng và theo flow, link utilization, packet loss (nếu đo), transmission delay**.
4. Ghi rõ công thức `d_trans = L/R`, với `L` là số bit gói, `R` là bitrate liên kết; đây là thành phần độ trễ truyền, không bằng RTT.
5. Phân tích ở mức nguyên lý mối liên hệ tải tăng → cạnh tranh hàng đợi → throughput bão hòa, RTT tăng, khả năng drop.
6. Nhấn mạnh: **không xác định bottleneck chỉ từ một mẫu utilization**; cần đối chiếu dấu hiệu và đường đi thực sự.

**Hình/bảng bắt buộc:** sơ đồ hàng đợi tại link giới hạn; bảng metric, ký hiệu, đơn vị, cách đo/tính.

**Không làm:** đưa biểu đồ/số liệu “kết quả Nhóm 18” khi chưa có thực nghiệm.

## 1.4. Công nghệ giám sát hiệu năng và hỗ trợ điều chỉnh cấu hình mạng

**Cần trình bày theo thứ tự:**

1. Nêu các cách thu thập **port/interface counters**, RTT, throughput, packet capture và vai trò mỗi loại dữ liệu.
2. Giải thích **baseline**, chu kỳ lấy mẫu và rule/ngưỡng theo thời gian; phân biệt quan sát với kết luận chẩn đoán.
3. Giải thích cảnh báo nghẽn có chứng cứ (metric + thời điểm + link + điều kiện ngưỡng).
4. Giới thiệu logic gợi ý **preset cấu hình** (single-path vs dual-path/flow-splitting, hoặc thử capacity trong test riêng), không khẳng định gợi ý luôn cải thiện.
5. Trình bày cơ chế **human-in-the-loop**: hệ thống gợi ý → kỹ sư chọn Confirm/Ignore → mới Apply lên testbed → verify → compare.
6. Phân biệt rõ **hỗ trợ đánh giá/điều chỉnh bán tự động** với **AI controller, tự phục hồi (self-healing), tự chuyển tuyến khi failure**.

**Hình/bảng bắt buộc:** sơ đồ vòng xử lý; bảng nguồn metric, tín hiệu cảnh báo và hành động kiểm chứng.

**Không làm:** tuyên bố hệ thống tự điều chỉnh mạng production hoặc tự chữa lỗi.

## 1.5. Môi trường mô phỏng và công cụ triển khai

**Cần trình bày theo thứ tự:**

1. Phân biệt mô hình lý thuyết, network simulation và **network emulation**; định vị Mininet phù hợp với đề tài.
2. Giải thích vai trò **Mininet**, **Open vSwitch (OVS)**, Linux network namespaces/veth và cách tạo host/switch ảo.
3. Giới thiệu Ubuntu Linux chạy trong VM trên Windows/macOS; cùng phiên bản tool và script cấu hình; lưu ý host x86 và Apple Silicon có thể cần VM image tương thích khác nhau.
4. Giới thiệu Python (client/server, runner, monitoring/dashboard), `ping`, `iperf3`, `tcpdump`/Wireshark và công cụ xuất CSV/biểu đồ.
5. Nêu **giới hạn của phép đo trên VM**: scheduling, CPU contention, software switch, timing; tính tái lập cần thông số host/VM rõ.
6. Làm rõ lựa chọn L2/L3/flow rule khi dùng hai spine; nhiều link không tự động bảo đảm chia tải hoặc ECMP.

**Hình/bảng bắt buộc:** sơ đồ `Windows/macOS host → Ubuntu VM → Mininet/OVS + Python`; bảng công cụ – chức năng – giới hạn.

---

# CHƯƠNG 2. THIẾT KẾ HỆ THỐNG, TRIỂN KHAI VÀ THỰC NGHIỆM ĐÁNH GIÁ

> **Mục đích chương:** thể hiện đóng góp thực tế của Nhóm 18. Tách rõ **thiết kế dự kiến / đã triển khai / đã kiểm chứng**, không biến kế hoạch thành kết quả thật.

## 2.1. Bối cảnh thực tế, vấn đề cần giải quyết và câu hỏi nghiên cứu

**Bắt buộc trình bày theo thứ tự:**

1. **Bối cảnh sử dụng:** doanh nghiệp giả định đang/chuẩn bị triển khai chatbot hoặc hệ thống hỏi đáp AI trong Data Center; người dùng mục tiêu của prototype là **Network/System Engineer** và bộ phận Hạ tầng CNTT, phối hợp AI Platform.
2. **Vấn đề tồn đọng:** tải inference đồng thời có thể làm nghẽn một liên kết; kiểm thử trực tiếp mạng thật tốn tài nguyên/rủi ro; chỉ nhìn metric đơn lẻ khó biết vị trí và phương án cải thiện.
3. **Khoảng trống mà nhóm xử lý:** cần **testbed tái lập được** để sinh tải, quan sát, phát hiện bottleneck, thử preset cấu hình có kiểm soát và **có số liệu trước–sau**.
4. **Giới hạn bối cảnh:** nhóm **chưa khảo sát hoặc vận hành Data Center doanh nghiệp thật**; đây là bối cảnh giả định có căn cứ kỹ thuật, không phải case study doanh nghiệp có dữ liệu nội bộ.
5. **Câu hỏi nghiên cứu chính:**
   > Với workload AI inference được kiểm soát, mạng Spine–Leaf biến đổi hiệu năng ra sao khi tải tăng, vị trí nghẽn được phát hiện như thế nào và việc thử các cấu hình đã chọn có cải thiện hiệu năng trong testbed không?
6. **Ba câu hỏi phụ, trình bày riêng:**
   - **RQ1:** Khi tăng 1/2/4/8 flow, RTT và throughput thay đổi như thế nào; mức tải nào xuất hiện dấu hiệu bão hòa trong testbed?
   - **RQ2:** Link bottleneck được xác định ra sao từ utilization, throughput, RTT và bằng chứng đường đi/port counters?
   - **RQ3:** Cùng workload, profile A và B có khác biệt hiệu năng như thế nào; Apply có xác nhận và Verify có cho phép so sánh khách quan trước–sau không?
7. **Mục tiêu:** xây prototype có Monitor/Detect/Recommend/Confirm/Apply/Verify/Compare; không hứa cải thiện chắc chắn mọi workload.

**Bảng bắt buộc:** `Vấn đề → Hệ quả → Chức năng sản phẩm giải quyết → Bằng chứng kiểm chứng`.

**Không lặp:** không giải thích lại toàn bộ nguyên lý Spine–Leaf hoặc TCP trong mục này.

## 2.2. Phân tích yêu cầu, đầu vào/đầu ra và phạm vi nguyên mẫu

**Bắt buộc có bốn nhóm thông tin:**

### A. Yêu cầu chức năng

| Mã | Yêu cầu | Bằng chứng nghiệm thu dự kiến |
|---|---|---|
| F01 | Dựng topology 10 node, 2 đường spine | Sơ đồ, `ping`, IP/route/interface |
| F02 | Sinh workload request/response 1/2/4/8 flow | Log request và response, tham số testcase |
| F03 | Thu RTT, throughput, per-link utilization | CSV có timestamp, unit và nguồn đo |
| F04 | Phát hiện/cảnh báo bottleneck theo rule | Evidence đường đi, port counter, low-load negative case |
| F05 | Đưa khuyến nghị có điều kiện | Rule và lý do gợi ý, không phỏng đoán lợi ích |
| F06 | Apply hoặc Ignore theo xác nhận người vận hành | Log trước/sau, xác nhận forwarding đã đổi; Ignore không đổi |
| F07 | Chạy Verify và Compare ở cùng tải | Bảng/đồ thị A–B và phân tích chênh lệch |
| F08 | Xuất/ghi lại kết quả để tái lập | Raw logs, configs, script chạy và README |

### B. Đầu vào

Tạo **bảng Input**: `Tên trường | Ý nghĩa | Đơn vị/kiểu | Nguồn nhập | Cố định/thay đổi | Trạng thái có dữ liệu`.

Các trường tối thiểu: topology; link bandwidth/delay; routing/firewall; profile A/B; request size; response size; request rate/inter-arrival; server service delay; concurrent flows; run duration; sampling interval; baseline; warning threshold.

Tách **thao tác người dùng Confirm/Apply/Ignore** thành luồng tương tác, không xếp nó như một chỉ số workload.

### C. Đầu ra

Tạo **bảng Output**: `Trường/Artifact | Ý nghĩa | Đơn vị/định dạng | Cách đo/tạo | Ai sử dụng`.

Đầu ra tối thiểu: RTT; throughput tổng/từng flow; `d_trans` (tính toán); utilization theo link; bottleneck + bằng chứng; warning + rule; khuyến nghị + lý do; Apply status/log; before/after comparison; raw CSV/JSON; charts; dashboard; README và mã nguồn.

Phân biệt **output khi chạy hệ thống** với **các file bàn giao của đồ án**.

### D. Phạm vi và phi chức năng

- **Mạng:** 2 client + 2 server emulator + 2 spine + 2 leaf + 1 gateway/router + 1 firewall = **10 node logic**.
- **Tác nhân:** 1 experiment operator; 2 client có thể mở tổng 8 flows; 2 server; 6 node hạ tầng.
- **Môi trường:** Windows/macOS host → Ubuntu VM → Mininet/OVS, Python và công cụ đo; dùng phiên bản/phụ thuộc được ghi lại.
- **Cấu hình A/B:** A = single-path; B = sử dụng hai đường có kiểm chứng (flow-splitting hoặc ECMP đúng nghĩa khi triển khai được); **không hứa ECMP nếu chỉ có hai link**.
- **Apply:** chỉ thao tác lên **testbed**, sau Confirm; không tự phục hồi/mạng doanh nghiệp thật.
- **Chi phí:** tận dụng máy cá nhân và phần mềm miễn phí; không có GPU/API/cloud trả phí bắt buộc.
- **NFR:** có log, ổn định đủ demo, đo lặp được, không tự tạo số liệu, xử lý trạng thái Apply lỗi.
- **Ngoài phạm vi:** AI-based routing, self-healing, GPU cluster, LLM thật, RDMA/NCCL, Kubernetes/multi-cloud, khảo sát doanh nghiệp chưa có bằng chứng.

**Hình/bảng:** use-case operator; bảng yêu cầu F01–F08; bảng I/O; ranh giới in/out of scope.

## 2.3. Thiết kế kiến trúc hệ thống và các module chức năng

**Bắt buộc trình bày theo thứ tự:**

1. **Kiến trúc 2 lớp:**
   - *Network Testbed*: Mininet/OVS, topology, host client/server, chuyển tiếp gói.
   - *Monitoring & Configuration Support*: runner, collector, detection, recommendation, approval/apply controller, verification/compare, UI, log storage.
2. **Topology 10 node:** thể hiện đúng kết nối `C1,C2 → Gateway/Router → Firewall → Leaf1 ↔ Spine1/Spine2 ↔ Leaf2 → A1,A2`; đảm bảo link Gateway/Firewall không gây bottleneck ngoài mục tiêu.
3. **Mô tả từng module:** nhiệm vụ, input, output, API/CLI/format file và dependency; phải thể hiện collector/detector khác với interface.
4. **Data flow & protocols:**
   - *Protocol stack*: `HTTP hoặc app protocol → TCP → IPv4 → Ethernet`.
   - *Network path*: `Client → Gateway/Firewall → Leaf1 → Spine → Leaf2 → Server`.
   - Giải thích ARP, ICMP (khi đo), encapsulation/forwarding/de-encapsulation. **Không ghép “Spine–Leaf” thành một tầng protocol**.
5. **Rule phát hiện bottleneck:** công bố metric, cửa sổ mẫu, baseline, kết hợp utilization kéo dài + throughput bão hòa và/hoặc RTT tăng; không chọn một ngưỡng rồi mặc nhiên kết luận đúng.
6. **Khuyến nghị có điều kiện:** ví dụ khi đường 1 gần bão hòa nhưng đường 2 còn tải thấp, gợi ý thử profile B; nếu cả hai đều bão hòa thì thử thêm capacity *trong thí nghiệm riêng*.
7. **Apply có xác nhận:** operator thấy đề xuất → Confirm/Ignore → controller áp dụng preset → kiểm chứng path/counter → log old/new config; không tự động chuyển mạng khi lỗi.
8. **Verify/Compare:** chạy lại đúng workload và tải, so sánh mức thay đổi của RTT/throughput/utilization/bottleneck; tính toán theo kết quả thực.

**Hình/bảng bắt buộc:** kiến trúc module; topology kết nối đầy đủ; data-flow diagram; sequence `Recommend → Confirm → Apply → Verify`; rule decision table; bảng module I/O.

**Lưu ý quan trọng:** dùng hai spine không tự nhiên tạo ra ECMP; chỉ được báo cáo phương thức forwarding thực sự triển khai và được kiểm tra bằng trace/counter.

## 2.4. Triển khai nguyên mẫu và xây dựng kịch bản thực nghiệm

**Bắt buộc trình bày theo thứ tự:**

1. **Môi trường:** Ubuntu VM phù hợp host CPU; version Mininet/OVS/Python; vCPU/RAM; cách cài dependencies; giới hạn VM. Chỉ điền **version cụ thể** khi nhóm xác nhận đã dùng.
2. **Triển khai topology:** script khởi tạo 10 node, IP/interface, route/forwarding, firewall; bằng chứng `pingall`, kiểm tra path/ports.
3. **Workload:** Python TCP/HTTP request–response, tham số request/response size, request rate, service delay; cách 2 client tạo 1/2/4/8 flow.
4. **Giám sát và giao diện:** collector, log, rule detection, cảnh báo, recommendation, Apply/Ignore, Verify/Compare; mô tả cách chạy đầu-cuối (không cần UI phức tạp).
5. **Profiles:** A single-path; B dùng hai spine theo **cơ chế được chứng minh**. Nếu đang thử nhiều phương pháp, ghi trạng thái dự kiến/đang kiểm chứng.
6. **Pilot:** chọn bandwidth và offered load để có **tình huống nghẽn được quan sát**, sau đó **khóa** các tham số trước thực nghiệm chính thức. Không giả định 8 flow chắc chắn gây nghẽn.
7. **Thiết kế testcase:**

| Testcase | Profile | Tải | Mục tiêu / bằng chứng |
|---|---|---|---|
| T01 | A | 1/2/4/8 flows | baseline RTT/throughput/utilization theo tải |
| T02 | B | 1/2/4/8 flows | kiểm tra forwarding hai đường, so sánh cùng tải |
| T03 | A → Confirm Apply B | tải đã chứng minh nghẽn | cảnh báo → đề xuất → Apply → trace → đo lại |
| T04 | A và B | ≥3 lượt mỗi ô | raw log và biến thiên kết quả |
| T05 | A ở tải thấp | tải không nghẽn | kiểm tra âm tính, không cảnh báo sai |

8. **Biến kiểm soát:** link configuration (trừ tham số đang thử), thời gian chạy, payload, inter-arrival, service delay, sample interval, môi trường VM; khi so A/B giữ **cùng offered load**, thay phương thức forwarding. Nếu muốn tăng bandwidth, xem như **testcase riêng**.
9. **Tính tái lập:** file cấu hình, commit/version, command/script, log timestamp, phương pháp lấy trung bình.

**Hình/bảng bắt buộc:** bảng môi trường thật đã kiểm chứng; bảng testcase; bảng biến; screenshot CLI/dashboard khi chạy; hình đường đi A/B nếu có bằng chứng.

**Không làm:** nêu các output ví dụ như “RTT giảm 30%” nếu chưa đo được.

## 2.5. Đánh giá hiệu năng, kiểm chứng điều chỉnh cấu hình và thảo luận kết quả

**Chỉ ghi “Kết quả” khi đã có dữ liệu thí nghiệm. Nếu chưa có, viết “Kế hoạch đánh giá” và để placeholder.**

**Bắt buộc trình bày theo thứ tự:**

1. **Phương pháp đánh giá:** định nghĩa metric, đơn vị và cách thu; cấu hình máy/VM và thời lượng chạy; >=3 lượt mỗi testcase.
2. **Kết quả theo tải (trả lời RQ1):** RTT, throughput tổng/từng flow, utilization (có thể bổ sung packet loss). Biểu đồ 1/2/4/8 flow cùng chú thích điều kiện.
3. **Chẩn đoán bottleneck (RQ2):** link bị xác định, metric/time window/baseline dẫn đến cảnh báo; xác minh bằng port counter/trace; kết quả negative case tải thấp.
4. **So sánh cấu hình (RQ3):** bảng cùng workload/cùng offered load giữa A và B; trạng thái profile Apply; verification path; chênh lệch RTT/throughput/utilization/bottleneck.
5. **Độ lặp và sai khác:** trung bình, min-max hoặc độ lệch chuẩn giữa các lượt; phân tích VM noise nếu thấy phù hợp.
6. **Thảo luận:** giải thích lợi ích/chưa đạt, chi phí và giới hạn của giải pháp, trường hợp profile B không tốt hơn A; không tự gán nguyên nhân nếu chưa có bằng chứng.
7. **Kết luận:** trả lời riêng RQ1, RQ2, RQ3; xác định chức năng prototype đã hoàn thành/chưa hoàn thành; nêu giới hạn và hướng phát triển ngoài scope.

**Bảng/biểu đồ bắt buộc:** metric theo tải; comparison A/B; vị trí bottleneck và trạng thái cảnh báo; các lượt lặp; before/after với cơ chế xác nhận Apply.

**Giới hạn bắt buộc nêu:** workload giả lập chứ không phải trace doanh nghiệp; 10 node; VM có sai số; quy tắc recommendation cố định; không chứng minh năng lực Data Center sản xuất.

---

# PHỤ LỤC CHO NGƯỜI VIẾT / CODEX

## A. Danh mục minh chứng cần lấy từ nhóm (không được tự tạo)

| Mã | Bằng chứng | Dự kiến đặt tại |
|---|---|---|
| EV01 | Hình topology 10 node và port/link mapping | 2.3 |
| EV02 | File config A/B và cách xác nhận đường đi | 2.3, 2.4 |
| EV03 | Script workload, tham số request/response | 2.2, 2.4 |
| EV04 | Ping/trace/counter minh họa TCP/IP flow | 2.3, 2.4 |
| EV05 | Log RTT, throughput, utilization theo từng test | 2.4, 2.5 |
| EV06 | Rule/alert positive & negative | 2.3, 2.5 |
| EV07 | Giao diện Confirm/Ignore, log Apply thực | 2.3, 2.5 |
| EV08 | Bảng/biểu đồ trước–sau cùng offered load | 2.5 |
| EV09 | Repeated runs (ít nhất 3) và thống kê | 2.5 |
| EV10 | README/setup, AI Prompts & Verification Log (nếu dùng AI viết code) | Phụ lục |

## B. Bảng kiểm chất lượng bản thảo

- [ ] Đúng tên đề tài giảng viên và **Nhóm 18**.
- [ ] Chính xác **2 chương × 5 tiểu mục** với tên/thứ tự như kế hoạch này.
- [ ] Có bối cảnh **giả định**, nêu rõ người dùng dự kiến và vấn đề tồn đọng.
- [ ] Có RQ chính và RQ1–RQ3, được trả lời ở mục 2.5 bằng dữ liệu thật hoặc placeholder rõ.
- [ ] Có bảng **Input** và **Output** với trường/đơn vị/phạm vi.
- [ ] Có sản phẩm cuối, chức năng F01–F08 và ranh giới Apply có xác nhận.
- [ ] Topology đúng 10 node, nhưng 8 flows không đồng nghĩa 8 hosts.
- [ ] Mạng Spine–Leaf được mô tả đúng, không mặc định non-blocking/ECMP.
- [ ] Phân tích OSI/TCP-IP và network path riêng; nêu rõ giao thức ứng dụng.
- [ ] Metrics gồm RTT/`d_trans`/throughput/bottleneck; có utilization phục vụ detection.
- [ ] Mọi so sánh A/B giữ cùng offered load và có >=3 lần chạy.
- [ ] Bản thảo không có kết quả, trích dẫn, hình ảnh, doanh nghiệp hoặc chức năng được bịa ra.
- [ ] Có giới hạn emulation/VM, không khẳng định hiệu năng production.
- [ ] Có AI Prompts & Verification Log nếu nhóm dùng AI hỗ trợ viết code.
- [ ] Tài liệu tham khảo được đánh số và có nguồn xác minh; không đưa URL không kiểm tra.
- [ ] Không lặp cùng một ý dài dòng ở 1.4, 2.3, 2.4 và 2.5.

## C. Thứ tự Codex nên thực hiện

1. Đọc `Nhom18_De_cuong_chi_tiet.md` và tài liệu giảng viên; lập **ma trận nguồn → mục báo cáo**.
2. Kiểm kê các tệp code/config/log đã có. Viết danh sách `[CẦN BỔ SUNG]` cho các phần còn thiếu.
3. Soạn **khung Markdown gồm đúng tiêu đề và các bảng rỗng có schema**; chưa viết kết quả.
4. Viết Chương 1 bằng lý thuyết có tham khảo nguồn có thể xác minh.
5. Viết mục 2.1–2.3 từ phạm vi đã chốt và hiện trạng repo; không giả định đã có module chưa triển khai.
6. Viết mục 2.4 theo những scripts/config thực sự chạy được; chỉ nêu kế hoạch ở phần chưa làm.
7. Điền mục 2.5 từ CSV/log/ảnh thực nghiệm **khi chúng tồn tại**; không có thì để kế hoạch đánh giá.
8. Rà trùng lặp, kiểm tra tính nhất quán của từng metric, source, số node, profile, constraint.
9. Chỉ khi bản Markdown đạt checklist thì xuất `report.tex`/PDF; giữ phong cách LaTeX **đen trắng, mặc định, trang bìa chỉ có tên đề tài và Nhóm 18**.

## D. PROMPT ĐƯA TRỰC TIẾP VÀO CODEX

> Hãy đọc toàn bộ file `Nhom18_Plan_Viet_Bao_Cao_Cho_Codex.md` và các nguồn liên quan hiện có trong repository. Đóng vai người biên soạn báo cáo kỹ thuật môn Hệ thống và Mạng máy tính, viết báo cáo Nhóm 18 bằng tiếng Việt theo **đúng 2 chương và 10 đề mục** quy định. Không đổi đề tài hay mở rộng scope. Tập trung vào bối cảnh doanh nghiệp giả định, RQ1–RQ3, Input/Output, prototype Mininet/OVS 10 node, phương pháp monitor–detect–recommend–confirm–apply–verify–compare, protocol/OSI-TCP-IP và đối chứng A/B có đo lặp. Trước khi viết, hãy kiểm kê nguồn, code và kết quả thực nghiệm thật; phần nào chưa có phải ghi `[CẦN BỔ SUNG]`, tuyệt đối không tự tạo số liệu, trích dẫn, hình ảnh hoặc tuyên bố sản phẩm đã chạy. Sinh trước file `report_draft.md` có đủ bảng/hình cần bổ sung, sau đó rà soát theo checklist ở cuối plan. Chưa compile LaTeX cho tới khi bản Markdown được rà xong; nếu được yêu cầu thì tạo `report.tex` dùng kiểu trình bày mặc định, bìa chỉ tên đề tài và Nhóm 18.

---

**Câu chốt để không lạc đề:** Nhóm 18 nghiên cứu **khả năng đánh giá cấu hình mạng** phục vụ lưu lượng AI inference trên một **testbed có thể kiểm chứng**, không nghiên cứu huấn luyện LLM hay xây hệ thống tự phục hồi Data Center thật.
