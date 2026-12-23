# CLOUD-3 — realised-yield CPU scheduling cho IoT gateway

Một thuật toán duy nhất được nộp: **realised-yield weights** (`w_k ∝ s_k/W_k`,
utility chỉ earned tại terminal ACK) đưa vào **weighted max-min allocator**.
Operating envelope là phạm vi đo được (ACK in the loop), không phải thuật toán thứ hai.
Tài liệu: [`docs/README.md`](docs/README.md) — người mới vào dự án đọc mục
"Người mới vào dự án" trong file đó trước (bối cảnh + thứ tự đọc + thuật ngữ).

## Bản đồ source (đã thu gọn về bản tốt nhất)

| Đường | Nội dung |
|---|---|
| `CLOUD-3-GATEWAY/src/internal/schedsim/` | Simulator + allocator; policy nộp là `Quota{YieldWeights:true, NoLease:true, NoFloors:true}` (`quota_yield`). Baseline đối chứng (fair/WF²Q/EEVDF/DPP/Whittle/MaxWeight/EDF) giữ để đo. |
| `CLOUD-3-GATEWAY/src/cmd/gatewayingest/` | Gateway thật; `-policy` mặc định **`yield`**. |
| `CLOUD-3-GATEWAY/src/cmd/{nodesim,loadgen}/` | Node giả lập trên laptop (phát MQTT). |
| `CLOUD-3-GATEWAY/src/cmd/backendstub/` | Backend stand-in commit-before-ACK (SQLite durable) cho đường đo cục bộ. |
| `CLOUD-3-GATEWAY/src/cmd/{acksvc,eval,schedsim}/` | ACK stand-in cho HIL cũ; eval/simulator CLI. |
| `backend/` | Paper fork đã cắt: MQTT ingress → Postgres → ACK (`cmd/cloud3`). |
| `paper/` | IEEE manuscript (12 trang, 5 hình, 11 bảng, 54 refs) + repro manifest (`./reproduce.sh`). |
| `validation/hil/data/` | Bằng chứng đóng băng (`4fcf644`) — chỉ đọc. |

Các probe/variant đã bác bỏ (MPC, LSBS, chain, selector ρ>3, weight variants…)
chỉ còn bản ghi ở `docs/PATH-B/EVIDENCE.md`; code gỡ khỏi worktree,
khôi phục được từ Git history.

## Lệnh chạy

```bash
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"
cd CLOUD-3-GATEWAY/src && go test ./... -count=1        # toàn bộ test
cd paper && ./reproduce.sh                              # build manuscript
```

## Đường truyền chuẩn trên laptop (node giả lập → gateway → backend)

Ba tiến trình trên một broker (mosquitto TLS 8883, CA tự ký):

```bash
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"
cd CLOUD-3-GATEWAY/src
go build -o /tmp/c3/gatewayingest ./cmd/gatewayingest
go build -o /tmp/c3/backendstub   ./cmd/backendstub
go build -o /tmp/c3/loadgen       ./cmd/loadgen
CA=/tmp/x3ca/ca.crt   # hoặc CA của broker đang chạy

# 1) backend: durable commit rồi mới ACK
/tmp/c3/backendstub -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
  -db /tmp/c3/backend.db -count 0 &

# 2) gateway: policy mặc định là yield, 1 core, egress thật gzip+HMAC/AES
/tmp/c3/gatewayingest -broker-in ssl://127.0.0.1:8883 -broker-out ssl://127.0.0.1:8883 \
  -ca $CA -gateway gw-test -policy yield -ccpu 1 -egzip 9 -esign \
  -duration 35s -db /tmp/c3/gateway.db -epoch-out /tmp/c3/epochs.csv

# 3) node giả lập (tiến trình khác): 2 sensor × 40 batch/s × 256 mẫu
/tmp/c3/loadgen -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
  -sensor sensor-00 -rate 40 -samples 256 -duration 30s &
/tmp/c3/loadgen -broker ssl://127.0.0.1:8883 -ca $CA -gateway gw-test \
  -sensor sensor-01 -rate 40 -samples 256 -duration 30s &
```

Đo: `sent` của loadgen; cột `acked/committed/egress_batches/admitted` trong
epoch CSV của gateway; số dòng `commit_log` trong SQLite của backendstub
(ground truth persistence). Kết quả lần đo chuẩn gần nhất:
[`docs/PATH-B/EVIDENCE.md`](docs/PATH-B/EVIDENCE.md).
