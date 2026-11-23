# CLOUD-3 — Kế hoạch tiếp theo

## 0. Trạng thái chốt (cập nhật 2026-11-24)

- **Goal kỹ thuật: ĐẠT.** Win strict của `fair_coalesce` so với `fair_queue`: +7,22 / +8,03 / +8,61 / +7,50 pp `X̃` trên bốn workload E-dominant đã đăng ký (§9.29–§9.30, `TestFairCoalesceGate` PASS).
- **Artifact sẵn:** LaTeX mới `paper/CLOUD-3-CPU.{tex,pdf}` (3 trang, build sạch), figure, `ARCHITECTURE-PAPER.md`, `PAPER_DRAFT.md`, `PROPOSAL.md`, simulator, firmware ESP32-S3, log Jetson/homeserver/node thật.
- **Repo:** https://github.com/NAMKHANH145/CLOUD3-PAPER — sạch, đã push (`main`).
- **Chưa xong:** E2E commit vào **backend thật**; chưa có nhiều ESP32; firmware chưa có `version` LATEST xuyên restart.

## 1. Việc còn lại (ngoài thiếu ESP32)

| Ưu tiên | Việc | Trạng thái | Ghi chú |
|---|---|---|---|
| P0 | Debug E2E backend thật | **XONG** | Đã sửa timestamp ≤6 chữ số, migration 21–25, fixture graph, topic sensor_id. Gateway committed 22 batch, backend `telemetry=233` |
| P0 | Firmware LATEST có `version` | **Code xong, chưa flash verify** | `state_version` lưu NVS, tăng xuyên reboot, đã đưa vào payload; build ESP-IDF PASS nhưng cổng `/dev/ttyACM1` mất trước khi flash lần cuối |
| P1 | M5 baseline suite trên phần cứng | Chưa làm | Cần ≥3 node thật; hiện replay 1 node thành 8 node logic |
| P1 | Backend thật thay stub trong E2E | P0 ở trên | Service đã chạy: TimescaleDB 27 migration, `healthz/readyz=200`, client MQTT TLSv1.3 đã kết nối |
| P2 | Tham khảo §15.3 | Chưa xác thực | 25 mục chưa验证; không được trích khi chưa kiểm DOI |
| P2 | Venue & format chuyển đổi | Chưa làm | LaTeX hiện IEEEtran 3 trang; cần mở rộng thành 6–8 trang cho conference/Q1 |

## 2. Debug backend thật — bước tiếp theo (P0)

1. Xác nhận backend đã subscribe: bật log debug hoặc dùng `mosquitto_sub -v -h 100.89.132.84 -p 8883` trên laptop trong đúng cửa sổ gateway egress (t≈32–46 s sau khi gateway start).
2. So sánh payload gateway gửi với contract backend:
   - topic `gateways/gateway_001/telemetry/sensor_001`;
   - `message_id` UUIDv7, `message_type=telemetry_batch`, `boot_id`, `first_sequence`, `sample_count`, `samples[]`.
3. Kiểm tra validator backend (`internal/telemetry/validation.go`): giới hạn payload, độ lệch `measured_at`, `MaxFutureSkew`; log reject nếu có.
4. Nếu backend sub đúng mà vẫn không commit: kiểm tra `MQTT_INGRESS_ENABLED`, sink/repository và quyền ghi bảng `telemetry` của `iot_backend_app`.
5. Tiêu chí xong: `telemetry > 0`, `processed_messages > 0`, gateway `committed > 0`, có ACK topic `gateways/gateway_001/acks/{message_id}`.

Lệnh tham khảo (đã dùng):

```sh
# broker thật (laptop)
docker run -d --name c3-realbackend-broker -p 8883:8883 -p 8884:8884 \
  -v /tmp/c3-realbackend/certs:/mosquitto/certs:ro \
  -v testbed/mosquitto-real-node.conf:/mosquitto/config/mosquitto.conf:ro \
  eclipse-mosquitto:2

# backend (homeserver) — đã chạy, healthz/readyz=200
MQTT_INGRESS_ENABLED=true MQTT_BROKER_URL=ssl://100.89.132.84:8883 \
MQTT_TLS_CA_FILE=/root/c3backend-ca.crt /root/backend-server
```

## 3. Kế hoạch thử nghiệm khi có thêm ESP32

### 3.1 Ma trận fixture

| Fixture | Node thật | Backend | Mục tiêu |
|---|---|---|---|
| F0 | 0 | stub | Smoke pipeline (đã xong) |
| F1 | 1 ESP32-S3 | stub | Đo tham số node, payload thật (đã xong) |
| F2 | 1 ESP32-S3 | thật | Debug commit端到端 (P0 hiện tại) |
| F3 | 3 ESP32-S3 | thật | M3: baseline suite, lease/SRAM thật |
| F4 | 3 ESP32-S3 + replay | thật | M4/M5: scale, workload duy nhất |

### 3.2 Workload đăng ký (giữ nguyên)

- Near-budget, burst đồng thời + query đắt, outage uplink 20% trong 30 s, quá tải kéo dài.
- E-dominant 50% LATEST, 2 MiB/epoch — cấu hình win strict.
- Mỗi cấu hình chạy ≥5 lượt; seed và trace lưu artifact; **không tune sau khi thấy kết quả**.

### 3.3 Chỉ số bắt buộc

- Chính: `X̃`, `s_k` theo lớp, deadline miss, throughput, p50/p95/p99.
- Cơ chế: `COALESCED` tách `LOST`, `L_reclaim`, CPU X, backlog `B_i/Q_i/U_i/F_i`.
- Điều kiện bác bỏ: §9.7 (governing), §9.29 (F1–F3), §6.6 PROPOSAL.

### 3.4 Trình tự chạy một bài

```sh
# 1. simulator (đã có)
cd CLOUD-3-GATEWAY && ./testbed/run-full-eval.sh measurements/m5-final
# 2. node thật → broker → gateway → backend thật
./testbed/run-real-node.sh measurements/real-node-final
# 3. kiểm chứng win
cd src && go test ./cmd/eval -run TestFairCoalesceGate -v -count=1
```

## 4. Nguyên tắc giữ vững

- Không đổi seed/workload/ngưỡng để đẹp kết quả; mọi cổng đăng ký **trước** khi đo.
- Kết quả tiêu cực (lease, sàn hạn, β sweep) giữ nguyên trong limitations.
- Không gọi M1/M2 là field evidence; không gán stub ACK là commit cloud thật.
- Không đẩy mật khẩu WiFi/sdkconfig firmware lên repo công khai.
