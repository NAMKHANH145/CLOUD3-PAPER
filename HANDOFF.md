# HANDOFF — CLOUD-3 (CPU scheduling backlog-aware + semantic-aware)

Ngày: 27/11/2026. Repo: `/home/namkhanh/VirtualBox VMs/CLOUD-3` (remote `NAMKHANH145/CLOUD3-PAPER`, branch `main`, HEAD `c20effc` + Phase A docs cục bộ; không đẩy lên remote trong goal này). Bằng chứng đóng băng tại commit `4fcf644`; không đổi số đo, ngưỡng, seed, tập tải, policy hay `measurements/`.
Paper: `paper/CLOUD-3-CPU.{tex,pdf}` (15 trang, IEEEtran, 0 lỗi; 12 hình; 19 bảng; 40/40 refs; `./reproduce.sh` sạch).

## 1. Mục tiêu cuối — ĐÃ ĐẠT (27/11/2026)

Claim được **cả hai đóng góp**, có thứ tự ưu tiên rõ ràng theo định hướng thu gọn của giảng viên:
1. **Backlog-aware (realised-yield `w_k=y_k/V_k^off`) — đóng góp chính**: holdout Gate 10 thắng `fair_queue` 16/16, vượt semantic-only trung bình +1,71 pp CI [0,20;3,22] (tiêu chí strict TRƯỢT: 8 thắng/7 hoà/1 thua). Riêng phân bổ +16,94 pp (8 node) / +7,58 pp (1000/1600) tại Gate 11. HIL CPU-khan thắng `fair` 3/3 vòng, paired +0,1027. Cơ chế gapdrop cũ +6,28 pp TB trên 36 instance (Gate 5).
2. **Semantic-aware (LATEST coalescing) — đóng góp bổ trợ/ablation**: +7,2–8,6 pp `X̃` trên 4 workload đăng ký (§9.29–9.30), +9,64 pp TB trên 36 instance nhiễu tham số, dương 11/11 trace thật. Giữ để tách phần, không cộng tuyến.
3. Kết hợp: `quota_yield_coalesce` = +20,20 pp TB trên lưới 36 instance (**calibration/in-sample**), paired +10,56 pp so với semantic-only.

**Sản phẩm chốt:** (1) journal IEEE-format Q1/Q2 — mục tiêu chính; (2) IEEE conference — sản phẩm đi kèm; (3) mã nguồn `CLOUD3-PAPER`; (4) prototype Edge/IoT Gateway 3 ESP32 + gateway Go + TimescaleDB (giảng viên gọi "Edge AI Gateway", nhưng đề tài không nhắc AI và chưa có workload suy luận → không tuyên bố AI).

Đã hoàn tất (xem `Q1-CLAIM-MAP.md` và §9.34):
- Gate 11 tách phần: semantic-only +7,21 pp (8 node) / +5,25 pp (quy mô); backlog-only +16,94 / +7,58 pp; kết hợp +19,59 / +7,93 pp; A1–A4 PASS. Phần tách âm ~−4,6 đến −4,9 pp → hai cơ chế chồng lấn, không cộng tuyến.
- M5 24/24 lượt: xác nhận đường dẫn phần cứng + đo tải; W1 24/24, W2 backlog thắng (2/3 L, 3/3 H), W3 semantic/both mất dữ liệu đúng dự đoán. **Không** phải field evaluation hay bằng chứng semantic.
- M5MECH 18/18 lượt: H (CPU khan) yield thắng fair 3/3, paired +0,1027; L yield commit nhiều nhất nhưng `xtilde` thấp do Q trễ 23,33%. M1/M3 trượt, M4 PASS — giữ nguyên.
- Gate 6/7/8 thua của gap weights và Gate 10 trượt strict vẫn giữ nguyên trong limitations. Không tune ngược.

Việc còn lại (ngoài phạm vi Q1, defer theo yêu cầu người dùng):
- Q1-candidate Phase A: paper 15 trang, 12 hình, 19 bảng, 40/40 refs verified, `./reproduce.sh` sạch, PROPOSAL↔IEEE không mâu thuẫn; §15.3 của ARCHITECTURE-PAPER không được trích; không thêm citation chưa verify.
- Phase B (B1-B5): tách artifact/branch, đăng ký trước, không sửa Phase A và không sửa số cũ.
- Thêm CI thật từ workload ngẫu nhiên đã có (Gate 9) — xong.

## 2. Trạng thái repo và commit chính

- `CLOUD-3-GATEWAY/src/cmd/eval`: modes `suite,cpu,het,esp32,esp32cpu,realnode,realnode8,fastcpu,coalesce,jitter,trace,trace2,betasweep,limit,ceilings`. Flags: `--nodes`, `--rate-mult`, `--ebytes-mult`, `--trace-dir`, `--split`, `--wmin`, `--escale`.
- `internal/schedsim/policy.go`: `Quota` có `GapWeights`, `DropAwareGaps`, `HybridWeights`, `EGapWeights`, `AdaptiveGap`, `GapFloor`+`FloorRatio`, `RegimeSelect`+`BLo/BHi/DHi`, `YieldWeights`. `Name()` có nhánh riêng `quota_yield` cho ablation không coalesce (nếu thiếu sẽ trộn vào `fair_queue`).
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
  - Gate 10: holdout n=1200/1600/2400/3200, `quota_yield_coalesce`; `GATE10-RESULT.md`.
  - Gate 5-CI: 36 instance, đã gắn nhãn **in-sample** cho yield; `STATS-ROBUSTNESS.md` (bootstrap 10k + sign test).
  - Gate 11: `GATE11-PREREG.md` + `run-gate11.sh` + `analyze-gate11.py` + `GATE11-RESULT.md` — A1/A2/A3/A4 đều PASS. Xem mục 1 và `Q1-CLAIM-MAP.md`.
- M5: `GATE-M5-RESULT.md` (24/24 lượt, W1 24/24, W2 PASS, W3 đúng dự đoán).
- M5MECH: `GATE-M5MECH-RESULT.md` (18/18 lượt; H: yield thắng fair 3/3, paired +0,1027; L: thua theo xtilde do Q trễ 23,33%; M1/M3 trượt).
- `go build/vet/test ./...` xanh; `TestYieldAblationGate`/`TestYieldGate`/`TestYieldScaleGate`/`TestYieldSharedRuleGate`/`TestHILSnapshotInvariants` PASS.
- §9.34 trong `ARCHITECTURE-PAPER.md` đã chốt cả Gate 11 + M5; §9.35 chốt Gate 12/13/14 + bootstrap theo cụm.
- Gate 12 (11 trace thật): semantic 11/11 dương; backlog-only/both 8/11 → T1/T2 trượt, ghi limitations, không tune.
- Gate 13 (H/U): 18/18 ô dương, 3 ô hoà ở `U_T×2`; Gate 14: headroom Δ/U = 3,24 (holdout), cận trên yếu.
- `STATS-ROBUSTNESS.md` có thêm bootstrap theo cụm 9 ô: cả 3 paired CI dưới > 0.
- `measurements/GATE-ARTIFACT-GAPS.md`: Gates 2/3/4 chỉ có prereg/prose, không có result artifact.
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

### C. Paper Q1-candidate + citation
- `paper/CLOUD-3-CPU.tex` hiện 15 trang, 12 hình, 19 bảng, 40/40 refs. Không thêm claim/số; không thêm citation chưa verify; không trích §15.3.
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
- Jetson: `root@100.80.1.14` (hostname `sanslabthayvinh`) (Tailscale, SSH key hoạt động). IP LAN `192.168.1.2`.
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
timeout 15 ssh -o StrictHostKeyChecking=no root@100.80.1.14 'pgrep -af tcp_forward | grep -v pgrep || echo DEAD'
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

Goal Phase A đạt khi PROPOSAL.md + paper IEEE Q1-candidate tái lập và không mâu thuẫn:
- Bằng chứng đóng băng `4fcf644`; không đổi số/policy/seed/tập tải; không bịa số/citation; không trích §15.3.
- Ba số không thay thế nhau: `+0,2020` hiệu chuẩn 36 cấu hình; `+0,0171` ngoài mẫu vs đối chứng mạnh nhất; `+0,1027` HIL khan CPU vs chia đều. Không cộng; không nâng claim.
- Giữ kết quả âm: Gate10 strict FAIL; 3 trace uplink thua; `em=0,5` âm; M5MECH M1/M3 FAIL; Gate15 3/11&2/32&7/16; Gate11 scale `12/16` `rm=8/n`.
- Paper 15 trang; 12 hình; 19 bảng; 40/40 refs; `./reproduce.sh` sạch; paper compile 0 lỗi.
- `go build/vet/test ./...` xanh; M5 24/24; M5MECH 18/18; deterministic; cửa sổ chốt sau ack sót lại.
- Q1-CLAIM-MAP/HANDOFF/README cập nhật; `measurements/` không đụng; git sạch.
- Phase B (B1-B5) tách artifact; đăng ký trước; không sửa Phase A.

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
