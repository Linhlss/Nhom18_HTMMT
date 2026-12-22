# Nhóm 18 — Hệ thống và Mạng máy tính

NetLab là hệ thống thực nghiệm giám sát mạng trung tâm dữ liệu Spine–Leaf với lưu lượng AI inference giả lập. Testbed có 10 node, chạy trên Mininet và Open vSwitch trong Ubuntu 24.04 VM. Giao diện kết nối với backend để phát tải, đọc số đo từng liên kết, hiển thị cảnh báo và so sánh các lượt A/B.

## Bắt đầu từ đây

| Bạn cần | Tài liệu |
|---|---|
| Mở NetLab và kết nối VM | [Chạy NetLab](#chạy-netlab) · [Hướng dẫn giao diện](docs/netlab-handoff.md) |
| Xem kiến trúc và luồng xử lý | [Sơ đồ HTML](Nhom18_So_do_he_thong.html) · [Bàn giao hạ tầng](docs/network-handoff.md) |
| Xem kết quả A/B và minh chứng | [Kết quả chính thức](results/matrix-final/report.md) · [Chỉ mục QA](docs/qa-handoff.md) |
| Thuyết trình cuối kỳ | [Bản HUST, 24 slide và 4 trang ngăn phần](Slide%20B%C3%A1o%20c%C3%A1o%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.pdf) · [Kịch bản chung và câu hỏi phản biện](Slide%20B%C3%A1o%20c%C3%A1o%20MMT%20N18/HUST_FRC/Kich_ban_trinh_bay_Nhom18.md) · [Mã nguồn LaTeX](Slide%20B%C3%A1o%20c%C3%A1o%20MMT%20N18/HUST_FRC/Nhom18_Slide_Bao_Cao_HUST.tex) |
| Trình diễn hệ thống | [Kịch bản demo](docs/demo-script.md) · [Bản demo 8 slide](slides/README.md) · [Ảnh demo](evidence/qa/2026-12-12/netlab/) |
| Hoàn thiện báo cáo | [Mã nguồn LaTeX và cách biên dịch](B%C3%A1o_c%C3%A1o_HTMMT_nh%C3%B3m_18/README_COMPILE.md) · [PDF báo cáo cuối kỳ](B%C3%A1o_c%C3%A1o_HTMMT_nh%C3%B3m_18/Nh%C3%B3m%2018%20CK%20MMT.pdf) |

Để mở sơ đồ tương tác, tải file HTML bằng **Download raw file** trên GitHub rồi mở trong trình duyệt. Phần tiến độ trong sơ đồ là ảnh chụp ngày 10/12/2026. [Sơ đồ HTML](Nhom18_So_do_he_thong.html)

## Chạy NetLab

### 1. Cài backend trong Ubuntu 24.04 VM

Dùng Ubuntu ARM64 trên Mac Apple Silicon hoặc Ubuntu AMD64 trên máy Windows Intel/AMD và Mac Intel. Với VM đã cài NetLab, làm theo hướng dẫn nâng release trong tài liệu backend. [Ma trận môi trường](docs/env-matrix.md) · [Vận hành backend](docs/web-backend-guide.md)

Trong VM mới có Git, chạy các lệnh sau.

```bash
git clone --branch main https://github.com/Linhlss/Nhom18_HTMMT.git
cd Nhom18_HTMMT
sudo bash scripts/setup-ubuntu.sh
sudo bash scripts/install-web-backend.sh
sudo systemctl status nhom18-api nhom18-worker --no-pager
```

### 2. Mở giao diện trên máy cá nhân

Mở terminal trên máy Mac hoặc Windows để chuyển tiếp API ra cổng 18080. Ví dụ dưới đây dùng NAT với SSH của VM được chuyển tiếp qua `127.0.0.1:2222`. Thay thông tin SSH theo VM của bạn. [Cách cấu hình tunnel](docs/web-backend-guide.md#3-truy-cập-từ-windows-hoặc-mac)

```bash
ssh -N -L 18080:127.0.0.1:8080 -p 2222 ubuntu@127.0.0.1
```

Giữ terminal SSH mở. Trong terminal khác, từ gốc bản clone trên **máy cá nhân**, chạy lệnh sau. Trên Windows có thể dùng `python` thay cho `python3`.

```bash
python3 scripts/serve-ui.py --port 8080
```

Mở [NetLab trên máy cá nhân](http://127.0.0.1:8080/he_thong/index.html), chọn **Kết nối** rồi nhập API base URL `http://127.0.0.1:18080/api/v1`. Trong một phiên SSH riêng vào VM, dùng `sudo cat /etc/nhom18/api.token` để lấy token. Dán vào ô **Bearer token**, nhập tên người thao tác rồi chọn **Kết nối & kiểm tra**. Khi thấy **Sẵn sàng**, có thể khởi động testbed bằng NetLab. [Hướng dẫn NetLab](docs/netlab-handoff.md)

## Hệ thống hoạt động thế nào

- **Topology và định tuyến.** Profile A đưa lưu lượng giữa hai leaf qua Spine 1. Profile B dùng luật OpenFlow tĩnh để đưa c1 qua Spine 1 và c2 qua Spine 2. [Topology và quy tắc định tuyến](docs/network-handoff.md)
- **Workload và điều khiển.** FastAPI tiếp nhận lệnh từ NetLab. Worker trong VM thực thi workload TCP/8000 ở các mức 1, 2, 4 và 8 luồng. Người vận hành xác nhận trước khi Apply và dùng Verify để kiểm tra lại mạng. [Đặc tả workload](docs/workload-spec.md) · [OpenAPI](backend/openapi.json)
- **Giám sát và Compare.** Collector lấy bộ đếm thật trên từng liên kết. NetLab hiển thị mức sử dụng, cảnh báo, khuyến nghị và kết quả đối chiếu hai lượt A/B có cùng cấu hình tải. Mục **Khám phá tuyến A/B** mô phỏng đường đi trên giao diện và có thể dùng ngoại tuyến. [Luật cảnh báo](docs/thresholds.md) · [Hướng dẫn pilot](docs/tv3-pilot.md)

## Kết quả A/B và kiểm chứng

Ma trận chính thức có **24 lượt hợp lệ, 12 cặp Compare**, gồm 2 profile × 4 mức tải × 3 lần lặp. Ở mức 8 luồng, P95 trung bình giảm từ **208,0 ms ở A xuống 100,4 ms ở B**, trong khi goodput của cả hai là **21,0 Mbit/s**. Kết quả được đo trên một testbed Mininet với bộ tải giả lập của nhóm. [Bảng kết quả và biểu đồ](results/matrix-final/) · [Dữ liệu gốc và SHA-256](results/raw/) · [Quy trình đo](docs/experiment-plan.md)

- **Ubuntu VM của nhóm.** Đã kiểm chứng vòng Bỏ qua → Apply có xác nhận → Verify → chạy B → Compare, đường đi TCP/8000 và bài resume đủ 4 ô, 2 cặp. [Chỉ mục QA](docs/qa-handoff.md) · [Phân tích PCAP](qa/protocol-capture.md)
- **Ubuntu độc lập.** Lượt GitHub Actions đã xác minh bản `a3c01eb`. Có thể chạy lại đúng bản này từ nhánh `main` bằng nút **Run workflow**. [Workflow tái lập](https://github.com/Linhlss/Nhom18_HTMMT/actions/workflows/nhom18-independent-repro.yml) · [Lượt đã chạy](https://github.com/Linhlss/Nhom18_HTMMT/actions/runs/48933504204) · [Log lưu trong repo](evidence/qa/2026-12-12/hosted-ubuntu/)

## Tiến độ bàn giao

Phần triển khai kỹ thuật, bộ số đo và minh chứng QA đã có trên `main` sau khi gộp PR #21. Các mục dưới đây vẫn mở trên GitHub. [PR #21](https://github.com/Linhlss/Nhom18_HTMMT/pull/21)

| Issue | Việc cần chốt |
|---|---|
| [#7 — E09](https://github.com/Linhlss/Nhom18_HTMMT/issues/7) | TV2 và TV3 chạy từ clone sạch trên VM riêng, gửi SHA, thông tin môi trường, lệnh và log để TV4 kiểm tra |
| [#8 — Pilot A/B](https://github.com/Linhlss/Nhom18_HTMMT/issues/8) | Đối chiếu minh chứng pilot và chốt bàn giao sau khi có xác nhận E09 |
| [#11 — TV4](https://github.com/Linhlss/Nhom18_HTMMT/issues/11) | Nghiệm thu theo E01–E10 và chốt báo cáo, slide, demo |

## Tài liệu của nhóm

- [Đề cương và tài liệu gốc](README_BAT_DAU.md) · [Phân công 12 tuần](Nhom18_Phan_cong_Checklist_12_tuan.md) · [Bảng tiến độ](Nhom18_Progress_Tracker.xlsx)
- [Review tuần 1 và gate G1](qa/week1-review.md) · [Minh chứng hạ tầng](evidence/network/README.md) · [Kế hoạch nghiệm thu E01–E10](qa/integration-plan.md)
- [AI Prompts & Verification Log](docs/ai-prompts-verification-log.md)
