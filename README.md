# CLOUD-3 — backlog-aware CPU scheduling for IoT gateways

Paper, gateway implementation, hardware testbed và hai validation towers.

> **Bắt đầu tại [`docs/00-INDEX.md`](docs/00-INDEX.md)** — mục lục duy nhất: cái gì đọc trước, số liệu nằm ở đâu, file cũ/historical nằm ở đâu. README này chỉ giữ bản đồ thư mục + lệnh chạy; không chứa số liệu.

## Bản đồ

| Thư mục | Nội dung |
|---|---|
| `paper/` | IEEE manuscript (`CLOUD-3-CPU.tex`), figures, submission pack |
| `CLOUD-3-GATEWAY/` | Thuật toán lõi bằng Go (`src/`) + `measurements/` đóng băng (chỉ đọc) |
| `validation/batsim/` | SIM: Batsim/SimGrid độc lập |
| `validation/hil/` | HIL: gateway Jetson + ESP32 thật + backend/Postgres |
| `backend/` | cloud3-server (MQTT ingress → Postgres) cho HIL; bản cắt cho paper ở `backend/docker-compose.paper.yml` (chỉ `cmd/cloud3`) |
| `firmware/` | ESP32 node firmware |
| `docs/` | Tài liệu hệ thống — xem `docs/00-INDEX.md` để biết file nào canonical |

## Lệnh chạy

| Việc | Lệnh |
|---|---|
| Rebuild paper | `cd paper && ./reproduce.sh` |
| Gateway build/test | `cd CLOUD-3-GATEWAY/src && go build ./... && go test ./internal/schedsim` |
| Simulation | `python3 validation/batsim/gen.py && python3 validation/batsim/run_matrix.py` |
| Hardware-in-the-loop | `validation/hil/env_check.sh` rồi `validation/hil/run_hil.py` |

## Bằng chứng

- Đóng băng tại commit `4fcf644`; map từng bảng/số ở `paper/REPRO-MANIFEST.md`.
- Số liệu canonical nằm trong `validation/hil/CALIBRATION.md`, `validation/batsim/RESULT.md` và `validation/**/data/*.jsonl` — không lấy số từ README hay slide.
- Path B (preregistration → result) nằm ở `docs/PATH-B/`; index mục 1–2 phân loại rõ file nào được trích làm bằng chứng.
- Session blind đang chạy: không sửa harness/data và không phân tích trước khi đủ runs theo preregistration.
