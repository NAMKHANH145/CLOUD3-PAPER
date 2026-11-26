# HANDOFF — CLOUD-3 (CPU scheduling backlog-aware + semantic-aware)

Ngày: 26/11/2026. Repo: `/home/namkhanh/VirtualBox VMs/CLOUD-3` (remote `NAMKHANH145/CLOUD3-PAPER`, branch `main`, HEAD `0d90b60`).
Paper: `/home/namkhanh/Latex/CLOUD-3/CLOUD-3-CPU.{tex,pdf}` (5 trang, IEEEtran, 0 lỗi).

## 1. Mục tiêu cuối (chưa hoàn toàn đạt)

Claim được **cả hai đóng góp cốt lõi**:
1. **Semantic-aware (LATEST coalescing)**: +7,2–8,6 pp `X̃` trên 4 workload đăng ký (§9.29–9.30), +9,64 pp TB trên 36 instance nhiễu tham số.
2. **Backlog-aware (gap weights có hiệu chỉnh drop-remediability)**: +6,28 pp TB trên 36 instance; CI thật qua 20 workload instance ngẫu nhiên ±20% (Gate 9).
3. Kết hợp: +15,25 pp TB, thắng 36/36 instance, vượt cả `fair_coalesce` và `quota_gapdrop`.

Còn phải làm để "đủ Q1":
- M5 **so sánh policy thật trên ≥3 ESP32 vật lý** (hiện mới xác nhận đường dẫn dữ liệu, không phải policy).
- Gate 6/7/8 cho thấy ở 1000–2000 node backlog-aware chưa vượt semantic-only → ranh giới này phải được **đo lại sau khi có policy comparison trên phần cứng** hoặc được ghi rõ trong limitations.
- Paper dài 8–10 trang + kiểm chứng nốt citation (3 DOI đã verify: luo2021, xu2024bouncer, wang2024batchit; 9 mục còn lại chưa verify; §15.3 của ARCHITECTURE-PAPER không được trích).
- Thêm CI thật từ workload ngẫu nhiên đã có (Gate 9) — xong.

## 2. Trạng thái repo và commit chính

- `CLOUD-3-GATEWAY/src/cmd/eval`: modes `suite,cpu,het,esp32,esp32cpu,realnode,realnode8,fastcpu,coalesce,jitter,trace,trace2,betasweep,limit,ceilings`. Flags: `--nodes`, `--rate-mult`, `--ebytes-mult`, `--trace-dir`, `--split`, `--wmin`, `--escale`.
- `internal/schedsim/policy.go`: `Quota` có `GapWeights`, `DropAwareGaps`, `HybridWeights`, `EGapWeights`, `AdaptiveGap`, `GapFloor`+`FloorRatio`, `RegimeSelect`+`BLo/BHi/DHi`.
- `internal/schedsim/model.go`: `Config.GapDensityFloor`, `AdaptDropThreshold`.
- Firmware projects: `esp32-node-firmware` → `/home/namkhanh/MyEspProjects/c3-node-s3`; `esp32cam-firmware` → `c3-node-esp32cam`; `esp32d-firmware` → `c3-node-esp32d`. Cả 3 đã flash, cùng contract `telemetry_batch`, sensor ID `esp32s3-01`, `esp32cam-01`, `esp32d-01`, gateway `gw-test`, broker qua Jetson `192.168.1.2:1886`.
- Backend homeserver: `/home/namkhanh/CLOUD3/CLOUD3-SERVER`, binary `bin/cloud3-server` (data path tối giản, systemd `cloud3-server`, readyz=200). DB podman `c3pg` TimescaleDB pg16 port 5433.
- Broker laptop: container `c3-realbackend-broker` port 1883/8883/8884 (plain+TLS). Forwarder Jetson: `~/c3-e2e/tcp_forward.py` port 1886.

## 3. Bằng chứng đã có (không được xoá)

- `measurements/coalesce-20261124.csv` (1 seed, 4 workload, 24 policy): `fair_coalesce` +7,22/+8,02/+8,61/+7,50 pp.
- `measurements/coalesce-verify-20261126/`: chạy lại seed 7 trên source hiện tại, 0 field thay đổi; `TestFairCoalesceGate` PASS.
- `measurements/coalesce-multiseed-20261126/`:
  - Gate 4: 20 seed xác định → không gọi là CI; đã ghi rõ.
  - Gate 5: 36 instance nhiễu tham số, cả hai cơ chế + kết hợp thắng 36/36, baseline mạnh thua. `TestPerturbationGate` PASS.
  - Gate 9: ensemble ±20% 20 seed → CI thật cho cả hai (bảng trong `GATE9-RESULT.md`).
- `measurements/esp32-trace-20261126/` (corpus 1, 5 trace), `corpus2/` (3 trace), `corpus3/` (3 trace): tham số đo từ ESP32 thật.
- `measurements/m5-three-boards-20261126/`: 3 board physical commit backend; DB +120 dòng, 3 sensor ID.
- `measurements/e2e-realbackend-20261126/`: E2E backend thật, 8 node replay, 0 reject.
- Gates âm đã ghi vào `GATE-RESULT.md`, `GATE2/3/6/8-RESULT.md` — **không được xoá**, chỉ thêm limitations.

## 4. Gates đã chạy (để agent khác không chạy lại nhầm)

- PASS: `TestFairCoalesceGate`, `TestPerturbationGate`, `TestRegisteredGates`, `TestHorizonCohortRejectionRule`.
- FAIL (opt-in qua `C3_RUN_HISTORICAL_GATES=1`): `TestTraceHoldoutGate` (corpus1), `TestTraceHoldout2Gate` (corpus2), `TestTraceHoldout3Gate` (corpus3), `TestTraceHoldout6/7/8` chưa tồn tại nhưng Gate 6/7/8 FAIL ghi trong RESULT.md.
- Gate 8 FAIL: tại 1500–2000 node semantic-only dẫn đầu; mọi biến thể backlog-aware thua trung bình. **Không được tune threshold/seed để đảo kết quả này.**

## 5. Việc còn phải làm (theo thứ tự)

### A. M5 so sánh policy thật trên 3 ESP32 (chưa làm)
Hiện `gatewayingest` chỉ có policy `fair`/`semantic`/`both` với trọng số backlog xấp xỉ.
Cần:
1. Thêm cờ `-policy` vào `gatewayingest` (đã thêm: `fair`/`semantic`/`both`) và `-backend-topic` (đã thêm).
2. Chạy 3 policy × 60 s × 3 board thật, ghi `committed`, `coalesced`, `pending_end`, `egress_batches`.
3. Backend currently rejects firmware payload nếu có field lạ (`decodeBatchObject` khóa cứng). Đã sửa firmware bỏ `state_version` khỏi JSON; **không** thêm field mới vào payload.
4. Tính metric phần cứng: batches committed/s, pending backlog, drops. Nếu `both`/`semantic` > `fair` trên hardware → claim thêm M5.
5. Artifact: `measurements/m5-policy-hardware-<date>/`.

### B. Seed variance / CI
Đã có Gate 9 với ensemble ±20%. Nếu muốn CI cho chính 4 workload đã đăng ký, phải thêm jitter vào `coalesceWorkloads()` rồi đăng ký gate mới **trước** khi chạy. Không được reuse seed list 1..20 của Gate 9 như 20 lần lặp của cùng workload.

### C. Paper dài 8–10 trang + citation
- `paper/CLOUD-3-CPU.tex` hiện 5 trang. Cần thêm related work, methodology, ablation, threats to validity từ `ARCHITECTURE-PAPER.md`.
- Chỉ trích các mục đã verify DOI. 3 mục đã verify (`luo2021`, `xu2024bouncer`, `wang2024batchit`); còn lại phải verify qua Crossref trước khi đưa vào bibliography. **Không trích §15.3** (danh sách chưa xác thực).

### D. Nếu muốn claim dominance ở quy mô lớn
Không được tune trên Gate 8. Cần thiết kế cơ chế mới (ví dụ: chọn cơ chế theo chế độ quan sát được) và đăng ký gate 10 với holdout mới (nodes 1500/2000 chưa từng chạy), rồi chạy một lần. Gate 7/8 đã cho thấy semantic-only dẫn đầu ở quy mô lớn; cơ chế kết hợp chỉ thắng ở 8 node.

## 6. Ràng buộc (không được vi phạm)

- Không bịa số, không thêm theorem/citation chưa xác minh.
- Không tune seed/workload/trọng số/ngưỡng để đẹp kết quả; mọi cổng phải đăng ký trước khi đo.
- Giữ nguyên kết quả tiêu cực (lease/sàn hạn bị bác bỏ, Gates 2/3/6/8 thất bại) trong limitations.
- Không gọi M0–M2 là evaluation/field evidence; M5 mới là đánh giá chính sách.
- Không push mật khẩu WiFi/`sdkconfig` lên repo. `sdkconfig` và `sdkconfig.bak` chứa PSK — để `/tmp` hoặc repo firmware riêng, không commit.
- Không đổi mạng laptop của người dùng.
- Mọi source/artifact backend dưới `/home/namkhanh/CLOUD3/CLOUD3-SERVER`, không `/root`.
- Trả lời/tài liệu bằng tiếng Việt.

## 7. Lệnh kiểm tra nhanh

```bash
cd CLOUD-3-GATEWAY/src
export PATH=$HOME/sdk/go1.27.4/bin:$PATH
go build ./... && go vet ./... && go test ./... -count=1   # phải xanh
# gate đã đăng ký đang pass:
C3_RUN_HISTORICAL_GATES=1 go test ./cmd/eval -run 'TestFairCoalesceGate|TestPerturbationGate' -count=1 -v
# LaTeX:
cd /home/namkhanh/Latex/CLOUD-3 && pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex && bibtex CLOUD-3-CPU && pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex && pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex
```

## 0. Bắt đầu cho agent mới (đọc trước)

**Môi trường**
- OS: Linux. Go: `$HOME/sdk/go1.27.4/bin/go` (phiên bản 1.27.4). Python 3 + pyserial 3.5.
- Repo: `/home/namkhanh/VirtualBox VMs/CLOUD-3`, branch `main`, remote `https://github.com/NAMKHANH145/CLOUD3-PAPER.git`, HEAD hiện tại `0d90b60` (sau commit `c74a314`).
- Working tree sạch (`git status --porcelain` = 0). Không có thay đổi chưa commit.
- Homeserver: `root@100.72.161.110` (SSH key hoạt động, không cần mật khẩu).
- Jetson: `long@100.80.1.14` (Tailscale, SSH key hoạt động). IP LAN `192.168.1.2`.
- Laptop: Tailscale `100.89.132.84`, LAN `192.168.2.169` (WiFi `XIAOMI`), cable down (không được bật lại).
- ESP32: `/dev/ttyACM0` (S3), `/dev/ttyUSB0` (CAM, CH340), `/dev/ttyUSB1` (ESP32D, CP2102). Firmware đã flash cả 3, broker `mqtt://192.168.1.2:1886` qua Jetson forwarder.
- Broker laptop: container `c3-realbackend-broker` (port 1883/8883/8884). Forwarder Jetson: `~/c3-e2e/tcp_forward.py` port 1886.
- DB: podman `c3pg` TimescaleDB pg16 port 5433 trên homeserver.
- Backend: systemd `cloud3-server`, binary `bin/cloud3-server`, readyz=200.

**Kiểm tra trước khi làm gì**
```bash
cd /home/namkhanh/VirtualBox VMs/CLOUD-3
git status --short && git log -1 --oneline
timeout 15 ssh -o StrictHostKeyChecking=no root@100.72.161.110 'systemctl is-active cloud3-server; curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/readyz'
timeout 15 ssh -o StrictHostKeyChecking=no long@100.80.1.14 'pgrep -af tcp_forward | grep -v pgrep || echo DEAD'
docker ps --format '{{.Names}}' | grep c3-realbackend || echo BROKER_DOWN
```

**Quy tắc bắt buộc (không được vi phạm)**
1. Không bịa số, không thêm theorem/citation chưa xác minh; §15.3 của ARCHITECTURE-PAPER là danh sách CHƯA xác thực, không được trích.
2. Không tune seed/workload/trọng số/ngưỡng sau khi đã thấy holdout. Mọi cổng phải đăng ký trước khi đo.
3. Giữ nguyên kết quả tiêu cực (lease/sàn hạn bị bác bỏ; Gates 2/3/6/8 thất bại) trong limitations.
4. Không gọi M0–M2 là evaluation/field evidence; M5 mới là đánh giá chính sách.
5. Không push mật khẩu WiFi/`sdkconfig` lên repo. `sdkconfig` và `sdkconfig.bak` chứa PSK — để `/tmp`, không commit.
6. Không đổi mạng laptop của người dùng (cable đang down, không được bật).
7. Mọi source/artifact backend dưới `/home/namkhanh/CLOUD3/CLOUD3-SERVER`, không `/root`.
8. Trả lời/tài liệu bằng tiếng Việt.
9. Khi gặp giới hạn phần cứng (chỉ 3 board, brownout nguồn USB) phải ghi rõ, không bịa "1000 node thật".

## 9. Definition of Done (goal)

Goal đạt khi có thể viết vào paper:
- Semantics-aware cải thiện `X̃` +7,2–8,6 pp trên 4 workload đăng ký và +9,64 pp TB trên 36 instance nhiễu tham số, CI thật 95% cho cả hai đóng góp (Gate 9).
- Backlog-aware cải thiện +6,28 pp TB trên 36 instance, CI thật (Gate 9).
- Kết hợp +15,25 pp TB, 36/36 thắng, vượt baseline mạnh.
- M5: so sánh policy trên ≥3 ESP32 vật lý cho thấy semantic và/hoặc backlog vượt fair queue (chưa làm — hiện chỉ có data path).
- Paper 8–10 trang IEEE journal + citation đã verify.
- `go build/vet/test ./...` xanh, gate test pass.

## 10. No-go / không được làm

- Không xoá file `GATE*-RESULT.md` hay sửa số liệu đã ghi.
- Không tune threshold/seed sau khi thấy holdout.
- Không commit `sdkconfig`/`sdkconfig.bak` (chứa PSK).
- Không commit binary `eval` vào `src/` (đã bị xóa và restore trước đó).
- Không đổi working tree repo cha nếu có thay đổi của người dùng khác (hiện sạch).
- Không gọi `C3_RUN_HISTORICAL_GATES` gates là pass — chúng FAIL và phải giữ nguyên.

## 8. File quan trọng

- `ARCHITECTURE-PAPER.md` (§9.29–9.32): kết luận kỹ thuật và ranh giới.
- `PROPOSAL.md`: đề cương đã đồng bộ thực tế.
- `CITATION-VERIFICATION.md`: trạng thái verify DOI.
- `CLOUD-3-GATEWAY/measurements/coalesce-multiseed-20261126/GATE*-RESULT.md`: kết quả từng gate.
- `CLOUD-3-GATEWAY/measurements/m5-three-boards-20261126/README.md`: bằng chứng phần cứng.
- `paper/CLOUD-3-CPU.{tex,pdf}`: paper IEEE journal.
