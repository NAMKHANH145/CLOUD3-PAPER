# CLOUD-3 Gateway

Mã nguồn phía **gateway** cho bài báo CLOUD-3: pipeline ingest, durable outbox,
lập lịch CPU đa lớp, và harness offline dùng để kiểm chính sách.

Đây **không** phải bản fork đầy đủ của `TVTIT/project1_iot_server`. Kho gốc là
một nền tảng IoT ba tầng (gateway + backend + digital twin). Phần lớn mã trong
đó là backend: HTTP server, quản trị người dùng, cấp phát credential Mosquitto,
NGSI-LD digital twin, TimescaleDB. Bài báo chỉ nghiên cứu **một** câu hỏi —
chia ngân sách CPU hữu hạn của gateway cho nhiều lớp công việc — nên kho này
chỉ giữ phần trả lời câu hỏi đó.

## Đã bỏ gì, và vì sao

| Thành phần gốc | Trạng thái | Lý do |
|---|---|---|
| `internal/httpserver`, `internal/httpapi` | bỏ | REST API của backend, không nằm trên đường tới hạn của gateway |
| `internal/auth`, `internal/usermanagement` | bỏ | xác thực/phiên người dùng là bài toán backend |
| `internal/digitaltwin` | bỏ | NGSI-LD twin sống ở backend; gateway chỉ gửi byte |
| `internal/mqttcredential`, `internal/mosquittoreload` | bỏ | cấp phát DynSec là vận hành broker, không phải lập lịch |
| `internal/database`, `internal/config` | bỏ | kết nối PostgreSQL và cấu hình cloud |
| `internal/mqttingress` | bỏ | phía server nhận telemetry, không phải phía gửi |
| `cmd/server`, `cmd/mosquitto-*` | bỏ | binary của backend/broker |
| `migrations/`, `config/`, `scripts/`, `docker-compose.yml` | bỏ | hạ tầng Postgres/Mosquitto/Envoy |
| `docs/{backend,client,dynsec}` | bỏ | tài liệu backend |

Giữ lại `docs/protocols/mqtt-v1.md` vì đó là **hợp đồng dây** mà gateway phải
tuân theo khi nói chuyện với cloud.

`internal/gateway` và `internal/telemetry` được thu về đúng phần gateway dùng:
kiểm tra định danh, parse topic, decode/validate batch, và ACK commit. Không
còn một dòng nào chạm PostgreSQL.

## Cấu trúc

```
src/
├── cmd/
│   ├── gateway/     binary gateway: sinh telemetry tổng hợp, ghi outbox, publish, chờ ACK
│   └── schedsim/    CLI chạy harness offline và xuất JSON
└── internal/
    ├── gateway/     ValidateGatewayID, ValidateSensorID
    ├── telemetry/   hợp đồng dây: BatchDTO, Limits, Validator, CommitACK, topic
    ├── gatewaysim/  outbox bền vững, scheduler, transport MQTT, batch, ACK
    └── schedsim/    harness offline: model, allocate_cpu, 5 policy, oracle vét cạn
```

`internal/gatewaysim` là mô phỏng gateway **chạy được** (SQLite thật, MQTT thật
nếu có broker). `internal/schedsim` là mô hình **rời rạc theo epoch** dùng để so
sánh chính sách trên cùng một trace — nó không chạm mạng và không chạm đĩa.

## Build và test

Go 1.27 trở lên.

```bash
cd src
go build ./...
go test ./... -count=1
go test -race ./... -count=1
```

Không cần PostgreSQL, không cần Mosquitto, không cần Docker. `modernc.org/sqlite`
là SQLite thuần Go nên `CGO_ENABLED=0` vẫn build được, kể cả trên arm64.

## Chạy harness chính sách

```bash
cd src
go run ./cmd/schedsim -policy all -seed 7 -rate 3000 -cpu 0.4 -horizon 20 -check -out /tmp/burst.json
```

Cờ:

| Cờ | Ý nghĩa |
|---|---|
| `-policy` | `fifo`, `fixed_priority`, `edf`, `quota`, `quota_wc`, `all` |
| `-seed` | seed RNG; cùng seed ⇒ cùng trace |
| `-rate` | mẫu/giây/node ở chế độ danh nghĩa |
| `-nodes` | số node |
| `-horizon` | số epoch |
| `-cpu` | `P_opt` tính theo giây CPU mỗi epoch |
| `-check` | bật kiểm invariant mỗi epoch |
| `-oracle` | thêm oracle vét cạn (chỉ với instance nhỏ) |
| `-small` | instance nhỏ để oracle chạy được |
| `-out` | ghi JSON kết quả |

`-check` kiểm: ledger khớp tổng byte chưa ACK, `Q_i ≥ U_i + F_i` từng làn,
`ack + lost ≤ stored`, `enqueued ≤ stored`, `ack ≤ enqueued`, job `committed`
phải đã `acked` đủ. Vi phạm được **đếm và báo**, không bị nuốt.

## Integration có broker thật

`testbed/run-level2.sh` dựng một broker Mosquitto có TLS bằng Docker, sinh CA
tự ký, rồi chạy `cmd/ackstub` (đóng vai cloud tối thiểu) cùng `cmd/gateway`.
Kết quả mong đợi: mọi batch đều nhận ACK commit và outbox về 0 dòng. Script
là kiểm tra đường dẫn dữ liệu, **không** phải đo hiệu năng hay đánh giá chính
sách. Cần `docker`, `openssl`; script tự bỏ hạ tầng khi kết thúc.

## Phạm vi bằng chứng

Workload của `schedsim` là **tổng hợp**. Nó kiểm logic và tính tái lập của
chính sách, không phải bằng chứng thực địa và không phải kết quả đánh giá.
Mọi con số `c_f`, `c_m`, `s_f`, `s_m` trong bài báo được đo riêng trên Jetson
Nano; harness này chỉ dùng chúng làm tham số.

## Ghi chú về git

Kho này giữ `.git` của lần clone gốc, nên `git remote` vẫn trỏ tới
`TVTIT/project1_iot_server` và `git status` sẽ hiện một lượng lớn deletion.
Đó là chủ ý: lịch sử upstream còn nguyên để đối chiếu, nhưng working tree đã
được cấu hình lại thành kho gateway-only. Không push ngược lên remote đó.
