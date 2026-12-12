# Tái lập trên Ubuntu độc lập

GitHub Actions dựng một Ubuntu 24.04 x86_64 mới và checkout chính xác `a3c01eb`. Codex khởi chạy bài kiểm thử dưới tài khoản dự án. [Run và log gốc](https://github.com/Linhlss/Nhom18_HTMMT/actions/runs/48933504204)

- Setup từ clone sạch, verify 8 hướng ping và HTB trên 20 interface. [Môi trường](environment.json) · [Verify](verify.json) · [HTB](htb.json)
- Smoke workload gồm lượt chính và ba ca lỗi. Probe đạt ping 20/20 và iperf3. Lưu bộ đếm và lớp HTB ở hai interface leaf–spine. [Smoke](smoke.log) · [Probe](probe.log)
- Cài backend, kiểm tra toàn bộ vòng operator 13/13 và ca tranh chấp bridge 5/5. [Operator](operator-cycle.json) · [Bridge](bridge.log)
- PCAP và hai ca biên cảnh báo đạt 9/9. Resume đạt 7/7, 4 ô và 2 cặp, đủ SHA và run ID. [PCAP](pcap-report.json) · [Resume](resume-report.json)

Minh chứng này xác nhận khả năng tái lập trên hạ tầng tách khỏi VM của TV1. Issue #7 còn yêu cầu xác nhận nguồn máy và người thực hiện là thành viên nhận bàn giao. [Issue #7](https://github.com/Linhlss/Nhom18_HTMMT/issues/7)
