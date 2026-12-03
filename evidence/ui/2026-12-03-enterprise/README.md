# UI-20261203 — minh chứng kiểm thử giao diện

Ngày 03/12/2026; macOS ARM64, browser tích hợp; frontend nhánh
`codex/tv2-enterprise-ui`, base `e8d264774db8ee54a30f4ee9ed2e6f444f596ed0`.
API Ubuntu VM giữ release `429abffb30fd2db8a300a9a16075fbf2b6301c8a`.
Không chứa token, SSH config, SQLite thật, VM image hay raw measurement mới.

- `desktop-overview.png`, `desktop-tooltip.png`: phát lại run thật Profile B,
  banner phân biệt với mạng hiện tại; đường dày và đủ icon gốc; thiếu TV3 hiện `—`.
- `desktop-experiment.png`: bản cuối ở 1440×900 CSS, testbed tắt nên Start bị khóa
  và có hướng dẫn khởi động. Cấu hình/lịch sử lấy từ catalog VM.
- `desktop-monitor.png`, `desktop-compare.png`: metrics lịch sử thật;
  các provider TV3 chưa sẵn sàng được hiển thị đúng.
- `integrity-check.json`: kết quả kiểm tra API/actions/SVG/binding từ source.
- `mobile-checks.json`: kiểm tra DOM năm trang, viewport 390×844 CSS.
- `fixture-browser-result.json`: snapshot kết quả **fixture riêng**, không phải VM.
  Có hai job: cancelled và failed sau recovery acknowledgement; ba operation
  Apply/Verify/Ignore đều succeeded. Config `ui_recovery` cố ý sinh recovery.

83 test Python đạt exit 0. Log test đầy đủ và ảnh responsive khác được giữ cục bộ
tại `output/ui-integration/` trong worktree; không phải log measurement.
Hướng dẫn và ma trận kiểm thử: [ui-enterprise-handoff.md](../../../docs/ui-enterprise-handoff.md).

Đây là verification của người triển khai; TV4 chưa nghiệm thu độc lập đợt UI này.
