# UI-PUBLISH-20261203 — đưa giao diện lên GitHub và dọn nhánh

> Cập nhật tích hợp 03/12/2026: source chuẩn dùng tiếp là `main`; các tên nhánh/trạng thái dưới đây ghi lại đợt làm trước. Xem [review hợp nhất](review-main-integration-2026-12-03.md) để biết kiểm thử hiện tại và giới hạn VM/TV3.

Yêu cầu TV1 ngày 03/12/2026: đẩy toàn bộ giao diện mới và highlight lên repo,
xóa các nhánh không còn tác dụng. Không merge hoặc thay bước nghiệm thu chéo.

## Giao diện đã được đẩy

Repo: [Linhlss/Nhom18_HTMMT](https://github.com/Linhlss/Nhom18_HTMMT).
Nhánh dùng tiếp: [codex/tv2-enterprise-ui](https://github.com/Linhlss/Nhom18_HTMMT/tree/codex/tv2-enterprise-ui).

- `e924d42`: toàn bộ giao diện năm trang trên frontend nối backend thật,
  script/style, test, hướng dẫn và minh chứng.
- `5de61cada6d1264d3f16086ed90e42a7b04c57b6`: highlight đường nối/thiết bị,
  hiệu ứng giảm đậm phần không liên quan, focus bàn phím, test và ảnh thực tế.
- Commit ghi biên bản này bổ sung lịch sử xuất bản, không sửa chức năng.

Sau khi chuyển máy, chọn đúng nhánh này để nhận giao diện mới. `main` vẫn ở
`e55d0f35b72a77d1a7994a382eacfc5ab62cd954`; chưa đưa chuỗi PR đang chờ review vào main.
Hướng dẫn chạy và các giới hạn: [ui-enterprise-handoff.md](ui-enterprise-handoff.md).

## Nhánh đã xóa

| Nhánh | SHA trước xóa | Lý do / nơi giữ lịch sử |
|---|---|---|
| `UI` | `e2a3bb8cece0bdd3a3bdc07ab598be07659c096c` | Studio minh họa cũ đã bị thay thế; lưu tag `archive/UI-2026-12-03` |
| `UI-1` | `ff8dfe2eef10a0f28ac091a8fe25e6c31b7ec4a3` | Có cây file giống hệt `UI`; lưu tag `archive/UI-1-2026-12-03` |
| `claude/complete-week1-n18-3fc6c1` | `f7814d0edeeaf3feb3fc9db956fada2664b47d67` | Đã merge ở PR #4; commit còn trong lịch sử main. Xóa cả nhánh local không gắn worktree |

Hai tag lưu trữ đã được push và kiểm tra đúng commit trước khi xóa nhánh.
[PR #12](https://github.com/Linhlss/Nhom18_HTMMT/pull/12) được đóng với ghi chú
đã thay bản tham chiếu; không đánh dấu merged/nghiệm thu.
Lệnh xóa remote dùng `--atomic` và `--force-with-lease` cho **từng SHA cụ thể**
để từ chối nếu có ai cập nhật nhánh trong lúc dọn. Không force-push main.

## Nhánh còn tác dụng, được giữ lại

| Nhánh | Vai trò hiện tại |
|---|---|
| `main` | Nhánh mặc định, giữ lịch sử đã tích hợp |
| `codex/tv2-enterprise-ui` | Bản giao diện và highlight mới đã đẩy |
| `claude/tv2-dashboard-integration` | PR #18 đang mở; worktree Claude còn gắn nhánh này |
| `codex/tv2-web-backend` | PR #16 đang mở; là base của PR #18 |
| `codex/tv2-runner-correctness` | PR #15 đang mở; là base của PR #16 |
| `tv2-ui` | PR #17 đang mở; commit riêng chưa được merge |
| `tv2-fix-runner-blockers` | PR #14 đang mở; commit riêng chưa được merge |
| `tv2-r2-01-csv-fix` | PR #13 đang mở; commit riêng chưa được merge |

Không coi nhánh còn PR/chưa tích hợp là nhánh bỏ đi chỉ vì đã cũ.
Không xóa worktree hoặc file đang làm của thành viên khác.

## Verification thực hiện

- `node --test tests/test_ui_presentation.js tests/test_ui_csv_preview.js`:
  16 ca presentation và regression CSV đạt, exit 0.
- `git diff --check`: exit 0. Không sửa code trong đợt xuất bản này.
- `git push --set-upstream origin codex/tv2-enterprise-ui`: exit 0.
- Push hai annotated tag lưu trữ, xóa đúng ba ref remote và prune: exit 0;
  `git branch -d claude/complete-week1-n18-3fc6c1`: exit 0.
- Đọc lại GitHub: branch mới đúng SHA, ba branch cũ không còn, còn tám branch;
  hai tag trỏ đúng SHA và PR #12 closed/unmerged. Các PR #13–#18 vẫn giữ.
- Các ảnh/log kiểm tra UI trong `evidence/ui/2026-12-03-enterprise/` và
  `evidence/ui/2026-12-03-hover/` được đưa lên cùng nhánh.

Đợt này không điều khiển Ubuntu VM, không Apply, không tạo measurement và không
tự xác nhận QA. Người nhận: TV2 dùng nhánh giao diện mới; TV4 kiểm tra chéo; TV1
duyệt tích hợp sau review theo chu trình của repo.
