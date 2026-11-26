# M5 policy comparison trên 3 ESP32 — trạng thái và runbook (26/11/2026)

## Trạng thái: ĐÃ CÓ BOARD — prereg đã khoá, đang chạy sweep

3 board đã được cắm lại và xác nhận đang phát:

| Board | USB serial | Sensor ID |
|---|---|---|
| ESP32-S3 | `/dev/ttyACM0` (Espressif USB-JTAG) | `esp32s3-01` |
| ESP32 (CP2102) | `/dev/ttyUSB0` | `esp32d-01` |
| ESP32-CAM (CH340) | `/dev/ttyUSB1` | `esp32cam-01` |

Đo trực tiếp trên broker `c3-realbackend-broker`: 147 batch / 10 s (~14,7 batch/s),
40 mẫu/batch, `sample_interval_us=2500`, tất cả trên `gateways/gw-test/telemetry/+`.

Cấu hình đo đã khoá trong **`M5-PREREG.md`** (đọc file đó trước khi đọc kết quả).
Script chạy: **`run-m5.sh`**. Kết quả: `results.csv` + `epoch-*.csv` + log
`stdout/stderr-*.log`.

## Cảnh báo hiệu lực (phải đọc trước khi đọc kết quả)

`-policy semantic|both` đang coalesce **batch telemetry chưa gửi của cùng một sensor**.
Telemetry batch là chuỗi HISTORY (mỗi mẫu là một quan sát khác nhau), không phải LATEST.
Bỏ batch cũ ở đây là **mất dữ liệu**, không phải "supersede một giá trị LATEST" như đóng
góp semantic-aware (§5.3, §9.29–§9.30). Vì vậy:

- **Không** được báo nhánh `semantic` trên telemetry là bằng chứng cho semantic-aware.
  W3 trong prereg là **kiểm tra hợp lệ** (dự đoán trước: semantic commit *ít* mẫu hơn),
  không phải một phép so sánh thắng/thua của đóng góp.
- Muốn M5 hợp lệ cho đóng góp semantic, firmware phải phát thêm một **luồng trạng thái
  LATEST** (cùng key, có `version`/timestamp, giá trị mới thay giá trị cũ), hoặc gateway
  phải có một lớp E riêng với semantics LATEST. Việc này cần sửa firmware và flash lại
  3 board — **chưa làm**, và không nằm trong M5 hiện tại.
- Nhánh `backlog`/`both` dùng trọng số **tỷ lệ cầu** (`c_T`, `c_E`), **không phải** quy
  tắc realised-yield §9.33 (`y_k/V_k^off`), vì gateway chưa theo dõi offered/earned
  utility theo lớp. Ghi rõ là xấp xỉ, không phải cơ chế đã claim.
- Chỉ có **một lớp tắc nghẽn thật là E**; lớp Q không có workload trên đường phần cứng.
  M5 không tái hiện được tranh chấp 3 lớp như M1.

## Đã sửa trong lần chạy này (lỗi thật, không phải tuning)

- **`message_id` trùng trong một boot.** Firmware sinh `message_id` chỉ từ một giá trị
  random mỗi boot, nên mọi batch trong một boot dùng chung một UUID. Ledger
  (`PRIMARY KEY message_id`) và backend (`ON CONFLICT (gateway_id,message_id)`) sẽ bỏ
  hết trừ batch đầu tiên. Gateway giờ viết lại id thành `orig[:24] + %012x(first_sequence)`
  và thay đúng chuỗi đó trong payload, **không cần flash lại**; backend echo lại id mới
  trong ACK nên map in-flight vẫn khớp.
- **Trọng số `both` chia `c_T` cho 1000** làm T gần như bằng 0
  (`samples * 10.81e-6 / 1000.0` → `samples * 10.81e-6`), sau đó thay hẳn bằng trọng số
  tỷ lệ cầu `wT/(wT+wE)`.
- **ACK xoá `latest[sensor]` sai**: chỉ xoá khi ACK đúng là message mới nhất.

## Runbook (đã thực thi)

```bash
cd "CLOUD-3-GATEWAY/measurements/m5-policy-hardware-20261126"
./run-m5.sh          # 4 policy × 2 cấu hình × 3 vòng = 24 lượt × 60 s
```

`run-m5.sh` có hỗ trợ tiếp tục: một dòng đã `invalid=0` trong `results.csv` được bỏ qua,
dòng `invalid=1` được chạy lại đúng chỉ số. Đính chính 3 trong `M5-PREREG.md` ghi rõ
§8 bản đầu còn `CC=0.004`; script luôn dùng `0.008` nên không lượt nào chạy cấu hình cũ.

Mỗi lượt: DB SQLite mới, file epoch riêng, đếm `max(sample_id)` trên TimescaleDB
trước/sau để lấy **Δ dòng telemetry** làm nguồn độc lập với counter của gateway.

## Kết luận trung thực (giữ nguyên)

M5 là **xác nhận đường dẫn dữ liệu phần cứng** (3 board → broker → backend → DB) cộng
một phép đo tải thật cho xấp xỉ demand-proportional, **không** phải so sánh policy 3 lớp
và **không** phải bằng chứng cho semantic-aware. Hai đóng góp cốt lõi được chứng minh
bằng M1 simulator + CI thật (Gate 5-CI, Gate 10, §9.33), không phải bằng M5.
