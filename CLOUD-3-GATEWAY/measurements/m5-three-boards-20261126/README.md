# M5 — 3 ESP32 vật lý khác loại, 26/11/2026

## Thiết bị

| Board | Cổng | Firmware project | Sensor ID | MAC |
|---|---|---|---|---|
| ESP32-S3 | `/dev/ttyACM0` (USB-JTAG) | `c3-node-s3` | `esp32s3-01` | 9c:13:9e:f2:9b:bc |
| ESP32D (CH340) | `/dev/ttyUSB0` | `c3-node-esp32d` | `esp32d-01` | 80:f3:da:aa:dc:78 |
| ESP32-CAM (CP2102) | `/dev/ttyUSB1` | `c3-node-esp32cam` | `esp32cam-01` | 30:c9:22:e2:62:c4 |

Ba project firmware nằm trong repo qua symlink `esp32-node-firmware`,
`esp32d-firmware`, `esp32cam-firmware`. Cùng contract `telemetry_batch`,
WiFi station `TungKhanh`, broker qua Jetson `192.168.1.2:1886` → laptop → backend.

## Lỗi đã sửa (nguyên nhân thật, không phải tune kết quả)

1. Firmware gửi thêm field `state_version` trong payload. Bộ decode backend dùng
   `batchFieldNames` khóa cứng và **từ chối mọi field lạ** → mọi bản tin bị drop
   `invalid_payload`. Đã bỏ field khỏi JSON (vẫn giữ trong NVS/log serial).
2. `measured_at` ban đầu là hằng `2026-01-01T00:00:00Z` → quá cũ so với cửa sổ chấp nhận.
   Đã đặt clock từ `C3_BASE_EPOCH` lúc build + `settimeofday`, format RFC3339 giây.
3. ESP32-CAM brownout khi bật Wi-Fi full công suất: hạ TX power 8 dBm và tắt BOD
   trong bản đo (ghi rõ đây là workaround nguồn USB, không phải cấu hình sản phẩm).
4. CP2102 của ESP32D từng mất kết nối ở tầng driver (`-71`); sau khi user cắm lại
   và erase-flash, nạp firmware thành công.

## Kết quả đo (95 s đồng thời, 3 board)

| Sensor | TX có ACK | `pub_us` mean | bytes TB | Dòng `telemetry` trong DB |
|---|---:|---:|---:|---:|
| `esp32s3-01` | 254 | 2209 µs | 557 B | 80 |
| `esp32d-01` | 249 | 4590 µs | 556 B | 80 |
| `esp32cam-01` | 248 | 4207 µs | 558 B | 40 |

Backend: `telemetry` 2523 → **2643** (+120), `processed_messages` → 250.
Broker xác nhận 3 client `c3s3-<MAC>`; serial log `C3_PAYLOAD` của cả 3 board.

## Giới hạn

- Đây là **xác nhận đường dẫn dữ liệu phần cứng** (M2/M3 mở rộng), **không phải
  đánh giá chính sách M5**: gateway chạy replay trên Jetson, không phải ba policy
  khác nhau được biên dịch vào ba board.
- Claim backlog-aware + semantic-aware vẫn dựa trên Gate 5 (36 instance CPU-limited
  8 node). Gate 6 cho thấy ở 1000 node backlog+floor không vượt semantic-only.
- Brownout workaround và clock đặt lúc build là đặc thù testbed; firmware sản phẩm
  cần SNTP và nguồn cấp riêng cho ESP32-CAM.
