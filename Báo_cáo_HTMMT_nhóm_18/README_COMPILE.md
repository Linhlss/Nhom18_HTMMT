# Biên dịch báo cáo HTMMT Nhóm 18

Mở `main.tex` trong thư mục này. Trên TeX Live hoặc MacTeX, chạy lệnh sau để tạo `main.pdf` và cập nhật mục lục, danh sách hình và trích dẫn.

```bash
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

Để dùng XeLaTeX, thay `-pdf` bằng `-xelatex`. Trên Overleaf, tải lên cả thư mục, chọn `main.tex` làm Main document và chọn pdfLaTeX hoặc XeLaTeX.

## Bản báo cáo đang dùng

Bản hiện tại tiếp tục từ bản sơ bộ TV4 tại commit `5bbc60e`. Chương 1 trình bày cơ sở lý thuyết. Chương 2 mô tả hệ thống và phương pháp thực nghiệm. Các vị trí chờ số liệu ở Chương 2 và Kết luận dành cho kết quả TV2 và TV3 bàn giao.

Các ảnh trong `image/evidence/` chụp từ lượt kiểm tra giao diện của nhóm ngày 12/12/2026. [Ảnh gốc và nhật ký lượt kiểm tra](../evidence/qa/2026-12-12/netlab/)

## Nguồn số liệu và minh chứng

- Kết quả ping, iperf3 chẩn đoán và kiểm tra đường đi qua hai spine. [Minh chứng hạ tầng](../evidence/network/README.md) · [Lượt đo TV3 tuần 1](../evidence/tv3-week1/README.md)
- Kết quả smoke test, các ca lỗi và phát hiện F1/F2 khi kiểm tra log. [Lượt kiểm tra TV2 tuần 1](../evidence/tv2-week1/README.md) · [Biên bản QA tuần 1](../qa/week1-review.md)
- Dữ liệu A/B, thông tin môi trường, PCAP và minh chứng NetLab. [Bảng kết quả](../results/matrix-final/report.md) · [Chỉ mục QA](../docs/qa-handoff.md)
- Nhật ký yêu cầu, sửa đổi và kiểm tra khi dùng AI. [AI Prompts & Verification Log](../docs/ai-prompts-verification-log.md)

Bản tiến độ trước khi nhận bản TV4 có thể tra lại ở commit `e8b2401`.
