# E2E 3 host với backend thật — 26/11/2026

Đây là **kiểm chứng đường dẫn dữ liệu (M2 plumbing)**, không phải đánh giá chính sách (M5)
và không phải bằng chứng hiện trường.

## Môi trường

| Vai trò | Máy | Thành phần |
|---|---|---|
| Broker + node | laptop | `eclipse-mosquitto:2`, `nodesim` (8 node logic) |
| Gateway | Jetson Nano `sanslabthayvinh` (aarch64) | `gwingest-arm64`, epoch 500 ms, `cCPU=4`, `rCmd=0.10`, `cCtl=0.005`, `cE=0.0005` |
| Backend | homeserver | `cloud3-server` (sync từ `develop`), systemd, DB TimescaleDB `c3pg` |

Backend chạy binary tối giản `src/cmd/cloud3`: chỉ nối MQTT ingress → commit TimescaleDB
→ ACK, cộng 3 endpoint health. Các route/ worker Supabase, admin, digital twin, control,
media, websocket, credential API không được khởi tạo.

Fixture DB trước khi đo: `gw-test` + `sensor-00..sensor-08`, 9 twin entity, 9 quan hệ
`hasSensor`, 9 `twin_states`. Mọi bản tin đều phải đăng ký resource trước khi đo.

## Kết quả

| Chỉ số | Giá trị |
|---|---|
| Node gửi | 2320 sample (8 node × 10 sample/s × 30 s) |
| Gateway ACK (`committed`) | 79 |
| `telemetry` | 863 → 1663 (**+800**) |
| `telemetry` riêng `gw-test` | 630 → 1430 (**+800**) |
| `processed_messages` | 87 → 167 (**+80**) |
| `unknown_gateway` / `unknown_sensor` / `resource_graph` | **0** trong 3 phút cuối |

Gateway báo cáo `done committed=79`; 800 dòng tương ứng 80 batch × 10 sample, khớp với
số ACK. Phần còn lại bị coalesce theo ngữ nghĩa LATEST của bộ điều phối, không phải lỗi;
không gộp vào `LOST`.

Đối chứng `fsync=false` trên cùng tải: `committed=76`, `telemetry +780`. Chênh lệch nằm
trong nhiễu → fsync của ledger **không phải nút thắt** trong testbed này; nhịp egress của
gateway (~1 batch/epoch, phát theo cụm 8 batch) là yếu tố giới hạn, không phải backend.

## Lược bỏ tính năng phụ

| | `cmd/server` (đầy đủ) | `cmd/cloud3` (data path) |
|---|---|---|
| Gói `iot-platform/internal/*` được link | 20 | 15 |
| Kích thước binary | 32 MB | 28 MB |
| `/healthz`, `/readyz`, `/v1/health` | 200 | 200 |
| `/v1/gateways`, `/v1/telemetry`, `/v1/twins`, `/v1/admin/users`, `/api/v1/gateways` | có | **404** |

Một số gói (auth, digitaltwin, media, ...) vẫn được link vì `internal/config` import chúng
để đọc cấu hình; chúng **không được khởi tạo và không có route** trong binary tối giản.

## Điều không được suy ra

- Tỷ lệ 800/2320 là hệ quả của coalescing dưới nhịp egress của testbed, không phải độ tin cậy
  của mạng và không phải thông số paper.
- Không có ESP32 thật trong lần này; 8 node là replay logic. M3/M5 cần phần cứng thật.
- `readyz=200` có nghĩa transport MQTT đã kết nối; không chứng minh độ trễ commit.
