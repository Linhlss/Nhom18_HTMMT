# Backend web TV2 — vận hành và hợp đồng tích hợp

Task TV2-WEB-01…06. Backend chạy trong Ubuntu 24.04 VM. Đây là bản triển khai theo yêu cầu trực tiếp của TV1 ngày 01/12/2026; TV3 review dữ liệu, TV4 kiểm chứng độc lập và TV1 duyệt merge. Không tự đổi trạng thái task/gate.

## 1. Cấu trúc và quyền

| Thành phần | Vị trí mặc định | Quyền và nguồn sự thật |
|---|---|---|
| FastAPI/uvicorn | `127.0.0.1:8080`, user `nhom18-api` | HTTP, token, SQLite, projection và SSE; không có quyền root |
| Worker | `/run/nhom18-web/worker.sock` | Root, chỉ nhận RPC đóng; kiểm tra peer UID, giới hạn message và validate lại |
| Code release | `/opt/nhom18/releases/…`, `/opt/nhom18/current` | Root sở hữu; API không được ghi. Worker từ chối code/ancestor cho group/world ghi |
| API catalog | `/var/lib/nhom18-api/catalog.sqlite3` | SQLite schema 1; config bất biến, job/outbox/idempotency, events/cursor |
| Execution journal | `/var/lib/nhom18-worker/state` | Root-only, atomic write + fsync; trạng thái thực thi, worker ID/sequence, session sở hữu |
| Raw/artifacts | `/var/lib/nhom18-worker/runs/<run_id>` | Root ghi; API chỉ đọc. Manifest ghi size/SHA256. Giữ partial khi lỗi/hủy |
| Token | `/etc/nhom18/api.token` | File 0600, ngoài Git; không ghi URL/log. Actor là nhãn operator khai báo, token không phải danh tính từng người |

API không truy cập socket root-only của networkctl và không nhận argv, shell, đường dẫn code/raw tùy ý. Worker dựng lệnh từ release bảo vệ. Topology 10 node và CLI cũ được giữ. B là phân luồng OpenFlow tĩnh theo subnet client.

API DB là catalog/outbox; worker journal là nguồn thực thi. Cùng job ID + digest chỉ thực thi một lần. API nhập event + state + cursor trong một transaction, khử trùng theo worker ID/sequence. API restart không quản lý tuổi thọ runner. Worker/runner bị kill được đối soát theo boot ID, PID/PGID, process start ticks và manifest đăng ký trước exec. Launch lock đóng race giữa đăng ký tiến trình và cleanup. Chỉ nhóm tiến trình có identity khớp mới nhận signal; không có `mn -c` hay stop testbed khác.

## 2. Cài đặt

Trong checkout của nhánh backend đã review, khi không có job/testbed của người khác:

```bash
sudo bash scripts/setup-ubuntu.sh
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.lock
.venv/bin/python -m unittest discover -s tests -v
sudo bash scripts/install-web-backend.sh
sudo systemctl status nhom18-api nhom18-worker --no-pager
```

Installer yêu cầu tracked code đã commit, dùng `git archive HEAD` tạo release mới, cài venv API riêng và systemd services. Mininet/runner dùng `/usr/bin/python3` hệ thống. Không commit token, SQLite, journal, socket, venv hoặc image VM. Cấu hình API tùy chọn trong `/etc/nhom18/api.env`, ví dụ `NHOM18_ORIGINS=http://127.0.0.1:8081,http://localhost:8081`. Origin phải khớp chính xác; `file://`/Origin null bị từ chối. Service bind localhost; bật lại services sau reboot không tự dựng topology. Sau khi VM tắt đột ngột, bấm Khởi động: bridge cũ của dự án được dọn tự động. Nếu NetLab báo **Testbed cần khởi động lại**, Open vSwitch đã mất luật hoặc giới hạn băng thông (thường do Ubuntu tự cập nhật); hãy Dừng rồi Khởi động. Installer đã cấu hình để cập nhật không tự khởi động lại Open vSwitch.

Worker yêu cầu mọi thư mục cha của release, gồm `/opt`, thuộc root và chặn ghi từ group/other. Installer báo rõ thư mục cần kiểm tra trước khi cài. Trong VM thử một lần của GitHub, workflow kiểm tra và chuẩn hóa quyền `/opt` trước khi cài. [Minh chứng Ubuntu độc lập](../evidence/qa/2026-12-12/hosted-ubuntu/)

Khi nâng release, kiểm tra danh sách run/operation và trạng thái mạng, chờ job kết thúc rồi chủ động dừng API/worker trước khi chạy installer. Dừng worker lúc đang chạy sẽ kích hoạt recovery ở lần khởi động kế tiếp. Không sửa DB/journal để xóa trạng thái busy.

Mac ARM dùng guest ARM64; Windows Intel/AMD dùng Ubuntu AMD64 VM. Script không phụ thuộc UTM nhưng image ARM64 đang dùng trên Mac không thay thế guest AMD64 trên Windows. Việc import VM và thao tác trình duyệt Windows cần kiểm chứng trên máy đích.

## 3. Truy cập từ Windows hoặc Mac

Dùng SSH tunnel vào **SSH của guest Ubuntu**, với host/port/key phù hợp cấu hình VM của bạn:

```powershell
ssh -N -L 8080:127.0.0.1:8080 -p <VM_SSH_PORT> ubuntu@<VM_SSH_HOST>
```

Ví dụ trên máy có NAT SSH guest được chuyển tiếp ở `127.0.0.1:2222`, dùng `-p 2222 ubuntu@127.0.0.1`. Giữ khóa SSH ngoài repo. Tunnel chỉ vận chuyển HTTP, không cần đưa socket root ra ngoài VM. Token do operator lấy qua phiên SSH riêng và nhập vào API client/frontend; không đưa token vào query string hay hard-code HTML.

Có thể thử trong VM mà không in token:

```bash
sudo /opt/nhom18/venv/bin/python - <<'PY'
import json, pathlib, urllib.request
secret = pathlib.Path('/etc/nhom18/api.token').read_text().strip()
req = urllib.request.Request('http://127.0.0.1:8080/api/v1/health/ready', headers={'Authorization': 'Bearer ' + secret})
with urllib.request.urlopen(req) as response:
    print(json.load(response))
PY
```

### Mở dashboard điều khiển

NetLab là giao diện chính. Xem [hướng dẫn NetLab](netlab-handoff.md) để mở dashboard với cổng đang dùng và phân biệt dữ liệu đo với mô phỏng tuyến.

Dashboard `he_thong/index.html` gọi API thật qua `ui/api-client.js`. Không mở bằng `file://` vì backend từ chối Origin null.

1. Mở tunnel API ra cổng **18080**: như lệnh `ssh` ở trên, thay `-L 8080:127.0.0.1:8080` bằng `-L 18080:127.0.0.1:8080`.
2. Ở gốc repo, chạy giao diện ở cổng **8080**:

```bash
python3 scripts/serve-ui.py --port 8080
```

3. Mở `http://127.0.0.1:8080/he_thong/index.html`, bấm **Kết nối**, nhập base URL `http://127.0.0.1:18080/api/v1` và tự dán token.

Giữ đúng hai cổng này thì không cần sửa gì trong VM. Không chạy `python3 -m http.server` ở gốc repo. Lệnh đó đưa cả `.local/` (khóa SSH của VM) và `.git/` ra cổng localhost, chương trình khác trên máy có thể tải về.

- Token chỉ nằm trong bộ nhớ tab. Tải lại trang thì nhập lại. localStorage chỉ giữ base URL, actor và run_id đang theo dõi.
- Huy hiệu kết nối phân biệt `SẴN SÀNG`, `TOKEN SAI (401)`, `ORIGIN BỊ CHẶN (403)`, `BACKEND: 503` (chỉ đọc lịch sử, khoá thao tác mới, tự kiểm tra lại mỗi 15 s) và `MẤT KẾT NỐI`.
- Trạng thái run/operation đến từ SSE (`fetch` stream có Bearer, nhớ cursor); các số đo đến từ `/runs/{id}/metrics`; dữ liệu TV3 hiện đúng `data_status` của provider.
- Ô "Xem trước CSV offline" ở màn So sánh chỉ đọc file trên máy, không dùng để nghiệm thu.

Kết quả nối và kiểm thử ghi trong `docs/frontend-integration-report.md`.

## 4. API v1

[OpenAPI đã xuất](../backend/openapi.json); lấy schema của service đang chạy qua `GET /openapi.json` có Bearer token. Tái tạo bằng `.venv/bin/python scripts/export-web-openapi.py`. Mọi POST cần Content-Length; không nhận transfer encoding. Body tối đa 256 KiB. Token bảo vệ dữ liệu và thao tác, health/live công khai ở localhost.

| API | Ý nghĩa |
|---|---|
| `GET /api/v1/health/live`, `/health/ready` | Process sống; worker/catalog sẵn sàng |
| `GET /api/v1/network/status`, `/topology` | Networkctl status thật, session/profile/hash, inventory. Capacity được ghi rõ **configured**, chưa phải tc đo thực tế |
| `POST /api/v1/configs/validate`, `POST /configs`, `GET /configs`, `/configs/{record}` | Validate, lưu version bất biến, đọc cấu hình |
| `POST /api/v1/runs`, `GET /runs`, `/runs/{id}`, `POST /runs/{id}/cancel` | Start async, snapshot + cursor, Cancel bền vững |
| `GET /api/v1/runs/{id}/artifacts`, `/artifacts/{artifact_id}` | Manifest và tải byte đã xác minh size/SHA256, chặn traversal/symlink |
| `GET /api/v1/events?cursor=<seq>&run_id=<optional>` | SSE toàn cục hoặc theo job; Last-Event-ID hỗ trợ replay |
| `GET /api/v1/runs/{id}/metrics` | Thống kê request CSV thật, loại warmup, window/hash/source rõ |
| `GET /api/v1/runs/{id}/telemetry`, `/alerts`, `/recommendations` | Hợp đồng nguồn TV3, không giả dữ liệu khi thiếu |
| `POST /api/v1/compare` | Đọc kết quả Compare do TV3 cung cấp, kiểm tra provenance |
| `POST /api/v1/network/start`, `/stop`, `/verify`, `/decisions` | Operator async, có ID đối soát và guard session/hash/busy |
| `GET /api/v1/operations`, `/operations/{id}` | Lịch sử/audit/verify/rollback thật |
| `POST /api/v1/jobs/{id}/recovery-acknowledgement` | Operator xác nhận đã kiểm tra job recovery_required; không replay Apply hay thay đổi mạng |

Start và các thao tác network cần `Idempotency-Key` 1…128 ký tự ASCII in được. Cùng key + cùng payload trả lại job gốc, kể cả khi worker tạm dừng. Cùng key + payload khác trả 409. Một job đang active hoặc recovery_required chặn job mới. HTTP 202 là đã ghi nhận, cần theo dõi trạng thái để biết thực thi đạt hay lỗi. Preflight network của run được thực hiện async; session sai có thể được ghi nhận 202 rồi chuyển failed với mã `network_changed`.

Payload Start:

```json
{"config_record_id":"<opaque immutable record UUID hex>","profile":"A","expected_session_id":"<16 hex>","expected_network_config_hash":"<64 hex>"}
```

Lấy config từ các JSON trong `workload/configs`, validate/lưu trước để nhận record ID. Run giữ nguyên snapshot dù logical config_id có version mới. `workload_config_hash` schema 2 gồm endpoint order/subset, cap, seed và tham số hiệu lực; không gồm description/config_id/profile. `canonical_sha256` là SHA của JSON lưu chuẩn hóa, `config_sha256` của runner là SHA file snapshot thực chạy. Hash legacy schema 1 không được đổi lại hoặc so lẫn với schema 2. Seed được lưu provenance; client hiện tạo workload kích thước/rate cố định, không dùng RNG.

State: queued → preparing → running → finalizing → succeeded/failed; Cancel có cancelling và chỉ kết thúc cancelled sau cleanup. `recovery_required` nghĩa chưa thể xác nhận cleanup/kết quả thao tác. Không đổi UI thành thành công ngay khi nhận 202. Nếu mất kết quả thao tác operator do transport/timeout, giữ recovery_required và không tự replay Apply. Apply có budget cho verify và rollback; status chưa đọc được khi socket còn tồn tại thì không cho acknowledgement. Snapshot run/list có event_cursor trong cùng transaction; lấy snapshot rồi stream sau cursor để tránh mất sự kiện. SSE hiển thị phase thật, không có số request live khi runner chưa xuất kết quả.

Apply payload gồm expected_session_id/hash, actor, profile, decision=`apply`, confirmed=`true`. Ignore dùng decision=`ignore`, confirmed boolean và giữ forwarding. Worker/daemon kiểm tra busy và session/hash; Apply/Verify bị chặn khi có command active. Stop chỉ được thực hiện với session worker đã tự start. Riêng Stop chấp nhận expected_network_config_hash=null khi rollback thất bại làm profile/hash unknown; Apply/Verify/run vẫn đòi hash xác định. Sau mất response, lấy lại operation ID bằng cùng idempotency key, không tự tạo thao tác khác.

Lỗi có `error.code`, `message`, `request_id`, `details`. 401 token, 403 host/origin, 404 ID, 409 key/busy/session/state, 422 schema/Confirm, 503 worker/storage/provider. Danh sách run đã tồn tại có thể đọc khi worker mất kết nối; readiness và thao tác mới phản ánh 503.

## 5. TV3 provider

Worker mặc định thu dữ liệu vào `NHOM18_TV3_PROVIDER=/var/lib/nhom18-tv3`, thư mục root sở hữu và API chỉ đọc. Hai service đọc cấu hình tùy chọn từ `/etc/nhom18/tv3.env` do root quản lý. Xem [cách chạy pilot và kiểm tra dữ liệu](tv3-pilot.md). File `<run_id>/{metrics,alerts,recommendations}.json` phải có schema_version=1, data_source=real, run_id/workload_config_hash/profile/network_session_id/windows khớp runner summary, units object, sample_count integer >0, validity object, raw_source và data. `raw_source` là danh sách `{relative_path,sha256}` trong provider root; API kiểm tra file thật/checksum và chặn symlink/traversal. File provider sai/stale không thành dữ liệu ready.

Thiếu provider → dependency_unavailable; provider chưa tạo file → pending; lượt đã kết thúc mà không xuất được số đo → unavailable kèm reason; provenance/format/checksum sai → invalid; data luôn null ở các trạng thái này. Lượt `failed` đã đo hết cửa sổ, ví dụ do quá tải, vẫn có metrics, telemetry, alerts và recommendations; validity ghi `all_requests_ok=false`. Các lượt này không dùng được cho Compare. Chỉ trả alerts=[] khi provider hợp lệ xác nhận không có cảnh báo. GET dùng HTTP 200 cho trạng thái dữ liệu. POST Compare thiếu provider/file trả 503.

Compare đọc `<run_a_id>--<run_b_id>/compare.json` nếu TV3 đã tạo file, cần schema_version=1, data_source=real, input_provenance ánh xạ từng run tới workload_config_hash/network_config_hash/network_session_id/profile/windows, validity.network_condition_equivalent=true, raw_source kiểm chứng và data phân tích. API kiểm tra hai run thành công, A/B đúng thứ tự, cùng workload hash, load_sustained=true và window hoàn chỉnh. Nếu thiếu file cặp, API có thể đối chiếu trực tiếp hai đầu ra đã xác minh của collector tích hợp. Kết quả khi đó có `pair_count=1`. Thống kê nhiều lần lặp thuộc bộ thực nghiệm chính thức. Fixture unit test có nhãn không thay measurement TV3.

## 6. Test, restart và xử lý lỗi

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s workload -p test_concurrency.py -v
node tests/test_ui_csv_preview.js
sudo /usr/bin/python3 scripts/verify-web-backend.py --out /tmp/web-acceptance-unique --fault-injection --benchmark
```

Các script verify-web-edge-cases.py và verify-web-rollback.py lần lượt thử endpoint order/warmup/concurrent Start và hai nhánh rollback thật; chúng cũng đòi testbed rảnh và chỉ tác động session tự tạo. Script HTTP đòi testbed ban đầu chưa hoạt động, tự tạo session và chỉ dừng session của nó; không chạy song song test của người khác. Vòng benchmark dùng 2 s warmup + 10 s đo; smoke dùng duration 2 s và cap 3. Driver ghi source SHA, hash driver, HTTP/log, cửa sổ, counter từ đúng interface root namespace và exit code. Đây là kiểm tra backend, không thay ma trận chính thức 3 repeats do TV2/TV3/TV4 nghiệm thu.

- API down: `sudo systemctl restart nhom18-api`; worker/job tiếp tục. Browser reconnect bằng snapshot + cursor.
- Worker/runner bị kill: chờ worker reconcile; raw partial được giữ. Kiểm tra cleanup, không báo cancelled/succeeded khi recovery_required.
- Journal/DB disk full hoặc DB locked: readiness/thao tác trả lỗi rõ, không công bố success giả. Giải phóng/cấp lại lưu trữ rồi restart worker; giữ backup DB + journal + raw cùng nhau.
- recovery_required: xem audit, network status và process ownership. Chỉ sau khi người vận hành kiểm tra, POST recovery-acknowledgement `{ "actor": "…", "confirmed": true }`. Endpoint không đổi network; vẫn từ chối khi có process/namespace command active. Job kết thúc failed với audit acknowledgement, dùng request/key mới cho thao tác tiếp theo.
- `sudo journalctl -u nhom18-api -u nhom18-worker --no-pager` xem service logs. Không sửa raw hoặc xóa lock/runtime để ép chạy.

[FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) dùng cho vòng đời coordinator, [SQLite transaction](https://docs.python.org/3.12/library/sqlite3.html) cho outbox/projection. Hành vi cụ thể phải được đối chiếu test/evidence của commit bàn giao.
