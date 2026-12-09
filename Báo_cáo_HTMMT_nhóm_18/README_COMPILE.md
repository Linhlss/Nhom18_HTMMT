# Biên dịch báo cáo HTMMT Nhóm 18

Mở `main.tex` và biên dịch bằng **pdfLaTeX**. Danh mục từ viết tắt nằm trong `00_viettat.tex`. Dự án giữ lớp `article`, bộ font tiếng Việt và bố cục của mẫu cũ.

Trong thư mục này, với MacTeX/TeX Live có các package của mẫu:

```bash
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

Lệnh tạo `main.pdf` và tự chạy các lượt cần thiết để cập nhật mục lục, trích dẫn và danh sách hình. Trên Overleaf, tải cả thư mục và chọn `main.tex` làm Main document, Compiler là pdfLaTeX.

## Bản PDF

Thư mục chỉ giữ một bản: `main.tex` → `main.pdf` (bản chính). Bản tiến độ lần 2 và bản “những gì đã làm được” đã được gỡ khỏi thư mục (21/11/2026).

## Nội dung hiện tại

- Chương 1 được viết hoàn chỉnh theo năm mục của kế hoạch, kèm sơ đồ TikZ, bảng, công thức và nguồn tham khảo; văn phong đã viết lại theo thể chủ động và dùng thuật ngữ tiếng Việt (20/11/2026).
- Chương 2 trình bày thiết kế đã chốt, phần đã triển khai, kết quả kiểm tra ban đầu lấy từ minh chứng trong repository và thứ tự công việc còn lại (biên tập câu chữ ngày 22/11/2026); phần chưa có dữ liệu được trình bày bằng câu hoàn chỉnh về kế hoạch kiểm chứng. Đã làm rõ thao tác của người vận hành trong quy trình Apply, phân biệt chức năng hiện có với thực nghiệm dự kiến và thống nhất cách gọi lượt kiểm tra chức năng. Không thay đổi số liệu thực nghiệm.
- Thành viên (cập nhật 18/11/2026 theo danh sách lớp): TV1 Trần Bùi Tùng Linh 20227057, TV2 Đinh Nghĩa Hải 20237431, TV3 Nguyễn Văn Duy 202419049, TV4 Vương Mạnh Hiếu 20237332. Cột đánh giá đóng góp còn để trống.
- Đã xoá các hình và chương của mẫu blockchain cũ cùng các bản sao lưu báo cáo cũ (20/11/2026); thư mục `image/` chỉ còn `hust.png`.
- Tài liệu tham khảo nằm riêng trong `tailieuthamkhao.tex`; sửa nội dung tại các file `.tex` tương ứng rồi biên dịch lại.

PDF bàn giao đã được biên dịch và kiểm tra bố cục. Chỉ dẫn trong file kế hoạch là tài liệu tham chiếu; cách trình bày của báo cáo này theo mẫu LaTeX cũ đã được lựa chọn.

## Bàn giao cho TV4

Dùng `chuong1.tex` và `chuong2.tex` để tiếp tục biên tập. `main.tex` là tệp biên dịch và `main.pdf` là bản xem trước 57 trang. Giữ bố cục hai chương, mỗi chương năm mục. File kế hoạch cùng thư mục là tài liệu tham khảo về bố cục và phạm vi.

Chương 2 phản ánh tiến độ tháng 11/2026. Khi cập nhật phần triển khai, đối chiếu runner, backend và giao diện trên nhánh `main` với [bản bàn giao tích hợp](../docs/review-main-integration-2026-12-03.md). Dùng [kết quả kiểm tra runtime 04/12](../docs/reviews/runtime-review-2026-12-04.md) và [thư mục minh chứng](../evidence/) để phân biệt kết quả đã đo, lỗi còn mở và phép đo cần thực hiện. Ghi nguồn cho từng số liệu mới và biên dịch lại PDF sau khi sửa nguồn.
