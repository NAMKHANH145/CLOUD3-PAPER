# CLOUD-3 Gateway — `src/`

Mã nguồn Go của gateway + simulator cho bài báo CLOUD-3. Thuật toán nộp là
**realised-yield weights + weighted max-min** (`quota_yield` trong simulator;
`-policy yield` mặc định ở gateway). Các arm đối chứng còn lại trong
`gatewayingest` (`fair`, `backlog`, `semantic`, `dpp`, `wf2q`, `eevdf`, …)
được giữ vì script bằng chứng HIL trong `validation/hil/` dùng chúng.

## Cấu trúc hiện tại

```
src/
├── cmd/
│   ├── gatewayingest/  gateway thật: MQTT ingest → SQLite ledger → egress theo quota, earned chỉ tại ACK
│   ├── loadgen/        node giả lập trên laptop (phát telemetry_batch theo rate)
│   ├── nodesim/        node giả lập logic (nhiều node/goroutine + burst/outage)
│   ├── backendstub/    backend stand-in: durable commit (SQLite) rồi mới ACK
│   ├── acksvc/         ACK stand-in cho harness HIL cũ (validation/hil/build_x86.sh build nó)
│   ├── eval/           regression suite simulator: q1/gates/trace/... (mode -mode)
│   └── schedsim/       CLI harness offline: policies, -check invariant, oracle instance nhỏ
└── internal/
    └── schedsim/       model + allocator + policies (quota_yield và các baseline đã đăng ký)
```

Đã gỡ khỏi worktree (khôi phục được từ Git history): `cmd/gateway` cùng
`internal/{gatewaysim,telemetry,gateway}` — binary gateway mô phỏng đời đầu,
đã bị `gatewayingest` thay thế; `cmd/ackstub` (ACK vô điều kiện, thay bằng
`backendstub` commit-before-ACK); `cmd/costbench` (đo chi phí lịch sử).

## Build / test

```bash
export PATH="$HOME/sdk/go1.27.4/bin:$PATH"   # hoặc Go >= 1.27 có sẵn
cd src
go build ./... && go vet ./... && go test ./... -count=1
```

## Đường truyền chuẩn trên laptop

Node giả lập (`loadgen`/`nodesim`) → broker → `gatewayingest`
(`-policy yield`, mặc định) → backend (`backend/cmd/cloud3` trên Postgres,
hoặc `backendstub` cho đường đo nhanh). Lệnh đầy đủ ở README gốc của repo
(`../../README.md`, mục "Đường truyền chuẩn trên laptop"); kết quả đo:
`../../docs/PATH-B/LAPTOP-PATH-RESULT.md`.

## Simulator

```bash
cd src
go run ./cmd/schedsim -policy all -seed 7 -check -out /tmp/sim.json
go run ./cmd/eval -mode q1 -out /tmp/q1.csv    # tập đối chứng đã đăng ký
```

`-check` kiểm tra invariant từng epoch (ledger, quota/byte, ACK order);
vi phạm được đếm và báo cáo, không bị nuốt. Workload của simulator là tổng
hợp hoặc trace đã đóng băng — nó kiểm logic/tái lập của chính sách, không
phải bằng chứng thực địa.
