# Trình bày và demo NetLab

[Mở bộ 8 slide](Nhom18-NetLab.pptx). Bật Presenter View để xem gợi ý trình bày và nguồn số liệu.

| Người trình bày | Phần đề xuất |
|---|---|
| TV1 | Mục tiêu và đường đi qua hai spine |
| TV2 | Workload, biến kiểm soát và cách ghép cặp |
| TV3 | Luật cảnh báo, khuyến nghị và kết quả A/B |
| TV4 | Demo, đối chiếu minh chứng và giới hạn |

Dùng [kịch bản demo](../docs/demo-script.md) và [ảnh chạy trình duyệt](../evidence/qa/2026-12-12/netlab/). Các biểu đồ trong slide lấy từ [ma trận chính thức](../results/matrix-final/report.md).

## Câu hỏi phản biện

- **Vì sao B ít khác ở một luồng?** Luồng đơn từ c1 đi qua Spine 1 trong cả hai profile.
- **Vì sao P95 giảm trong khi goodput giữ nguyên?** Hai profile đều nhận đủ tải mục tiêu ở các lượt hợp lệ. Chia luồng làm giảm thời gian chờ ở nhánh bận.
- **Vì sao phải Verify sau Apply?** Verify kiểm tra lại luật, shaping và ping, giúp phát hiện cấu hình chưa được áp dụng đúng.
- **Vì sao cần cả ICMP và TCP/8000?** ICMP kiểm tra kết nối và đường đi. TCP/8000 kiểm tra đường đi của request/response ứng dụng.
- **Vì sao chưa thể suy rộng ra mạng thật?** Ma trận đo một topology Mininet, một cách lập lịch tải và một cấu hình kích thước gói.

## Kiểm tra gói nộp

Đối chiếu PDF và mã nguồn báo cáo do nhóm hoàn thiện. Đính kèm slide, commit bàn giao, [gói raw và SHA-256](../results/raw/nhom18-matrix-final.tgz.sha256) cùng [chỉ mục QA](../docs/qa-handoff.md). Mở thử PowerPoint và NetLab trước phần trình bày.
