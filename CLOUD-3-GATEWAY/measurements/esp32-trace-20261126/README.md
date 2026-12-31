# Trace ESP32-S3 thật làm cơ sở tham số mô phỏng — 26/11/2026

## Cách lấy

- 1 ESP32-S3 (MAC `9c:13:9e:f2:9b:bc`), WiFi station `TungKhanh`, IP `<ESP32_IP>`.
- Firmware `c3_node.c` publish MQTT thật tới `gateways/<gw>/telemetry/<sensor>`; CA/URI
  trong `sdkconfig` đổi từ `mqtt://<GATEWAY_IP>:1883` sang `mqtt://<GATEWAY_IP>:1886`
  (bản gốc lưu ở `/tmp/opencode/sdkconfig.bak`, **không** đưa vào repo vì chứa PSK WiFi).
- Đường đi: ESP32 → Jetson `<GATEWAY_IP>:1886` (forwarder TCP, `tcp_forward.py`) →
  Tailscale → laptop `<GATEWAY_IP>:1886` → broker mosquitto container.
- Serial `/dev/ttyACM0` 115200 baud, capture bằng `capture_esp32.py`; mỗi cấu hình
  flash lại rồi reset bằng `esptool chip_id`, ghi 75–180 s log `C3_TX`, `C3_PAYLOAD`,
  `C3_PARAM`.

| Trace | `rate_hz` | `tx_interval_ms` | beta | TX có ACK | bytes TB | `pub_us` mean / p95 / p99 | `dt_ms` mean | RSSI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 1000 | 100 | 100 | 803 | 931 | 3372 / 2946 / 17626 | 188 | −60,6 |
| rate100-int100 | 100 | 100 | 10 | 402 | 400 | 2839 / 2805 / 3607 | 138 | −58,6 |
| rate200-int50 | 200 | 50 | 20 | 452 | 458 | 2116 / 2863 / 3119 | 93 | −68,2 |
| rate500-int100 | 500 | 100 | 50 | 262 | 635 | 4801 / 2882 / 3449 | 163 | −60,2 |
| rate1000-int250 | 1000 | 250 | 100 | 165 | 931 | 2314 / 2925 / 3207 | 337 | −60,8 |

Boot self-test (`C3_PARAM`): encode 20 mẫu = 713 µs/batch (35,7 µs/mẫu),
encode 100 mẫu = 3260 µs/batch (32,6 µs/mẫu), sinh mẫu 449.999 mẫu/s.

## Cách dùng (bắt buộc)

Đây là **calibration corpus**, không phải kết quả đánh giá và không phải 1000 node vật lý.
Chia cố định trước khi chỉnh thuật toán:
- **Calibration**: `rate100-int100`, `rate200-int50`, `rate500-int100`.
- **Holdout**: `baseline`, `rate1000-int250`.

Chỉ được chỉnh tham số thuật toán/gateway/server/node trên calibration. Đăng ký gate
(điều kiện + baseline + seed list + tiêu chí) **trước khi** chạy holdout, rồi chạy holdout
một lần và báo kết quả kể cả âm.

## Threats to validity

- `c3_gen_samples()` dùng LCG: giá trị mẫu là tổng hợp, không phải tín hiệu cảm biến vật lý.
- Chỉ **1** ESP32 thật; thay đổi `rate_hz`/`tx_interval` tạo ra phân bố thời gian và kích
  thước khác nhau, không tạo ra 1000 node độc lập về WiFi/MAC/clock/outage.
- `dt_ms` chịu ảnh hưởng của in serial và reconnect; `pub_us` có outlier do reconnect
  (p99 baseline 17,6 ms) — phải dùng phân vị, không dùng giá trị trung bình đơn lẻ.
- Không được claim "đánh giá trên 1000 thiết bị"; claim đúng là "mô phỏng trace-driven
  với tham số đo trên phần cứng thật + kiểm chứng trên 1 node thật".
