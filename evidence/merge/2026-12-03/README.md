# Evidence MERGE-20261203

Source runtime: `3fac2c87af38cba0ff142cf91375a4b24aeb3b60`.

- `mac-python-tests.log`: 83 unit test trên macOS, exit 0.
- `ubuntu-python-tests.log`: cùng 83 test trên Ubuntu 24.04 ARM64, exit 0;
  source nằm trong `/tmp` riêng, dịch vụ đang chạy không thay đổi.
- `mac-concurrency-tests.log`, `ubuntu-concurrency-tests.log`: 5 test legacy
  mỗi môi trường, gồm 8 luồng **loopback** và CSV. Không phải số đo Mininet.
- `runtime-sha256.json`: 41 file runtime để kiểm tra backend và UI giữ nguyên
  sau khi hợp nhất; log test chứa fixture/negative cases có nhãn trong source tests.

Node HTTP/SSE/CSV/presentation: 18 entries đạt exit 0 trong tool transcript.
VM health/ready 200 và API/worker active được kiểm tra chỉ đọc. Không chạy
Start/Stop/Apply, không restart worker/API, không đổi image hoặc raw lịch sử.
Test log không chứa token/SSH key/catalog thật. Kết luận và phạm vi:
[review-main-integration-2026-12-03.md](../../../docs/review-main-integration-2026-12-03.md).
