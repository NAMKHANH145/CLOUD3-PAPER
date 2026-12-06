# Q1 — bản đồ claim: backlog-aware là chính, semantic-aware là bổ trợ (chốt 27/11/2026)

Mọi số dưới đây được đối chiếu lại trực tiếp từ CSV bằng script; không có số mới,
không trích §15.3, không citation chưa verify. Paper do người dùng làm sau.

## Kết luận hiện tại

**Goal đạt: hai đóng góp đều có bằng chứng định lượng riêng biệt trong miền đã đăng ký.**
Đóng góp **chính** là backlog-aware (A1) kèm đường bao vận hành; đóng góp **bổ trợ** là
semantic-aware (A2), đóng vai trò ablation để tách phần (Gate 11 A1–A4 đều PASS). M5 đã
chạy 24/24 lượt và M5MECH 18/18 lượt. Vẫn **không** được nâng cấp thành "dominance strict ở
mọi quy mô" hay "field evaluation" — các ranh giới ở mục 2 được giữ nguyên.

**Sản phẩm chốt:** (1) bài journal định dạng IEEE Q1/Q2 — mục tiêu chính; (2) bài IEEE
conference — sản phẩm đi kèm; (3) mã nguồn tại `CLOUD3-PAPER`; (4) prototype Edge/IoT
Gateway (3 ESP32 + gateway Go + TimescaleDB). Giảng viên gọi là "Edge AI Gateway", nhưng
đề tài không nhắc AI và prototype chưa có workload suy luận, nên không tuyên bố thành phần AI.

## 1. Ma trận claim

| Claim | Bằng chứng chính | CI / thống kê | Điều kiện phản bác đã đăng ký | Ranh giới phải giữ |
|---|---|---|---|---|
| **A1. Backlog-aware (yield, `w_k=y_k/V_k^off`) — đóng góp chính** | Holdout Gate 10 16 instance: thắng `fair_queue` 16/16; replication 1000 node 12 instance: mean +0,0449 | Gate 10 paired yield−semantic mean +0,0171, t-CI [+0,0020,+0,0322], bootstrap [+0,0049,+0,0319]; replication CI [+0,0198,+0,0701] | Gate 10 **tiêu chí 3 TRƯỢT** (8 thắng/7 hoà/1 thua; sign test p=1,00) → chỉ claim **trung bình** | `em=0,5` thua −0,0231; `rm=1`, n=2400/3200 xấp xỉ; subset 1200/1600 là post-hoc |
| **A2. Semantic-aware (LATEST/coalesce) — đóng góp bổ trợ** | 4 workload: +7,22/+8,02/+8,61/+7,50 pp (`coalesce-20261124.csv`); 36 instance: mean +0,0964, 36/36 (`GATE5-CI-RESULT.md`); 20 workload jitter: 4/4 CI dưới >0 (`GATE9-RESULT.md`) | 36 instance CI [+0,0687,+0,1241]; Gate 9 n=20 CI [+0,0591,+0,0767] … [+0,0807,+0,0935] | `TestFairCoalesceGate` PASS; nếu win mất thì test fail | M5 trên telemetry HISTORY **không** phải bằng chứng cho A2 (coalesce ở đó là mất dữ liệu) |
| **Kết hợp A1+A2** | `quota_yield_coalesce` đã gồm `CoalesceLatest`; 36 instance mean +0,2020, 36/36; paired so với A2 +0,1056, 33/36 | t-CI [+0,1800,+0,2240]; paired [+0,0808,+0,1305]; bootstrap paired [+0,0815,+0,1288] | `TestYieldGate`, `TestYieldScaleGate` PASS | Lưới 36 là **calibration/in-sample** cho A1; xác nhận ngoài mẫu là Gate 10 |
| **C. Tách phần A và B** | Gate 11, 32 instance holdout mới: 8 node semantic +7,21 pp, backlog-only +16,94 pp; quy mô +5,25 / +7,58 pp | Cả 4 CI dưới >0; backlog-only thắng 30/32; phần tách −0,0456 CI [−0,0758,−0,0153] và −0,0490 CI [−0,0650,−0,0330] → **chồng lấn, không cộng tuyến** | A1 ≥30/32, A2 both ≥ max ở cả 2 khối, A3 báo tách kèm CI, A4 ≥28/32 — **đều PASS** | Không cộng +sem +back; backlog-only có 2/32 không thắng (giữ nguyên) |
| **D. Đường dẫn phần cứng (M5)** | 3 board thật → broker → backend → TimescaleDB; **24/24** lượt, W1 đạt 24/24 | W2 backlog thắng 2/3 vòng (L) và 3/3 (H); W3 âm 12/12 như dự đoán | `M5-PREREG.md` W1/W2/W3; sweep 1 vô hiệu do echo, đã ghi | Không flash firmware; không claim M5 là field evaluation, so sánh 3 lớp hay bằng chứng A/B |
| **D2. HIL cơ chế (M5MECH)** | gateway chạy cùng `WeightsFromYield`; 18/18 lượt, T/E thật + Q tổng hợp | H (CPU khan): yield thắng fair 3/3, paired +0,1027, commit 14.480 so với 9.547; L: yield thua fair theo `xtilde` do Q trễ 23,33% | M1 FAIL (yield thua backlog), M3 FAIL (late L), M2 một phần, M4 PASS | Không claim HIL xác nhận yield là tốt nhất hay kiểm semantic |
| **E. Ngoại suy 11 trace thật (Gate 12)** | semantic **11/11** trace dương; backlog-only/both **8/11** | mean semantic +0,0564, backlog +0,0955, both +0,1053 | T1/T2 **trượt** (8/11 < 9/11); T3 PASS; không tune | 3 trace uplink chậm/tải nặng thua nhẹ → limitation cạnh `em=0,5` |
| **F. Độ nhạy metric (Gate 13)** | H∈{20,40,80}, U ratios 3 mức, 8 instance | cả 3 policy dương ở 18/18 ô; backlog có 3 ô hoà (U_T×2), không ô âm | S1/S3 PASS; S2 báo 3 ô hoà | Không suy ra ngoài miền H/U đã quét |
| **G. Headroom (Gate 14)** | best-of-policies per instance, **cận trên yếu** | Gate 10: Δ/U = 3,24; Gate 11: 4,50; ci36: 14,29 | Không được gọi là oracle/tối ưu; không tune | 5/16 instance Gate 10 vẫn do `fixed_priority` dẫn → không dominance strict |
| **H. Đường bao vận hành** | CPU-bound/mẫu cứu được: yield có lợi; uplink-bound: thua nhẹ; T vắng/tải rất cao: hoà | Gate 11 8-node +16,94 pp; HIL H +55 % batch; Gate 12 âm 3 trace | Gate 15: phân loại bằng `s_E<0,5 & drops>0` chỉ khớp 3/11, 2/32, 7/16 → **FAIL**, không claim predictive | Đường bao là **mô tả**, chưa tiên đoán được; S1 guard +0,00192 (p=0,041, n=123), P1/P2/P3 âm; không cộng +sem+back (interaction −4,56/−4,90 pp) |

## 1b. Hiệu chuẩn phần cứng → simulator (HIL)

| Tham số | Nguồn đo thật | Dùng trong simulator ở đâu |
|---|---|---|
| `c_f = 158,25e-6`, `c_m = 10,81e-6` core·s/mẫu | Go/SQLite tại Jetson, paper Table constants | `Config.CF`, `Config.CM`, `yieldWeights` prior; không gọi `c_m` là toàn bộ `c_T` |
| `c_E = 40e-9` core·s/byte + `CEF=200e-6` | gateway/backend thật, §9.2.1 | `Config.CEM/CEF`, prior |
| `c_Q = 791,25e-6` core·s/query | calibration đăng ký | `Config.CQ`, `YieldDefaults()` |
| 11 trace MQTT (5+3+3) | 3 board thật | `-mode trace`, Gate 1/12 |
| 3 board → broker → backend → DB | M5, 24/24 lượt | kiểm tra luồng dữ liệu, không scale |

Scale-up (8–3200 node logic) được đánh giá **trong simulator đã calibrate**, không phải
trên phần cứng. Đây là thiết kế chuẩn; không được gọi là "thực nghiệm 1000 node".

## 1c. Hạ claim theo bằng chứng (03/12/2026)

Các claim gốc A1/A2/A1+A2/C/D/D2/E/F/G giữ nguyên số. Riêng phần **đường bao + xoay**
được hạ xuống đúng mức sau P1/P2/P3:

| Nội dung | Mức được claim | Bằng chứng | Không được claim |
|---|---|---|---|
| Đường bao vận hành | mô tả + guard corner | D1 hồi cứu: 3/3 ca âm, 0/108 dương oan | "tiên đoán được", "validated predictive" |
| Xoay ours ↔ `fair_coalesce` (S1) | bảo hiểm đuôi: **+0,00192 X̃**, n=123, **p=0,041**, CI [+0,00000,+0,00440]; 3/123 kích hoạt | `P2-RESULT.md` | tăng trung bình lớn, "portfolio switch" |
| Fine switch semantic → +yield | **âm** | P1: 0/11 ca âm, gain 0; P3: rule 0,6012 < ours 0,6036 | "khi nào nên thêm yield" |
| Portfolio 4 hành động | **âm** | P2: +0,0000, CI [0,0], accuracy 0,435 | "chọn policy tối ưu" |
| 3 board | data path only, 24/24 lượt | `README.md` + `CALIBRATION-GAP.md` | policy/switch trên 3 board, field eval |

Câu chốt: đường bao là **biên cơ chế** (`DropAwareGaps`), không phải bộ tiên đoán; xoay
chỉ đáng dùng như guard, mặc định vẫn là thuật toán của ta. P1/P2/P3 là negative result
về **identifiability**, không phải lỗi mô phỏng.

## 2. Bằng chứng âm phải giữ nguyên

- Lease/sàn hạn bị bác bỏ; Gates 1(corpus1)/2/3/6/7/8 thất bại.
- Gate 6: `GapFloor=0.5` đảo burst 1000 node từ −2,61 pp → +0,0567 pp nhưng vẫn thua
  semantic-only +0,0676 pp; cơ chế **yield** mới phá ở mức trung bình, không phải gap weights cũ.
- Gate 8: 1500–2000 node `regime` thua `fair_coalesce`, CI [−0,0276,+0,0029].
- Gate 10: `em=0,5` −0,0231 CI [−0,0473,+0,0012]; `rm=1` n≥2400 xấp xỉ nhau;
  12/16 instance `rm=8/n` thoái hoá (lỗi prereg, đã ghi).
- Gate 2/3/4: Gate 4 không có artifact; Gate 2/3 đã có artifact **tái dựng** ngày 03/12
  (`GATE2-RECONSTRUCTED-RESULT.md`, `GATE3-RECONSTRUCTED-RESULT.md`), cả hai vẫn FAIL
  theo prereg; không dùng để nâng claim.
- 20 seed xác định cho `X̃` giống hệt — không gọi là CI; Gate 4 prereg còn dòng
  `1,96·SE/20 seed` nhưng chưa từng chạy.
- Gate 12: backlog-only/both thua ở 3 trace uplink chậm (`rate1000-int250`,
  `rate1000-int500`, `rate2000-int100`) — giữ nguyên, không tune.
- Gate 13: 3 ô backlog-only hoà exact 0,0000 khi `U_T×2` — giữ nguyên.
- Gate 14: cận trên là best-of-policies, **không** phải oracle; không claim tối ưu.
- `ci36` có cấu trúc 9 ô → CI t coi 36 ô là iid là lạc quan; dùng bootstrap theo cụm
  trong `STATS-ROBUSTNESS.md` (cận dưới vẫn > 0 ở cả 3 paired).
- Gate 15: phân loại CPU/uplink-bound bằng counter thất bại (3/11, 2/32, 7/16) →
  **không** gọi đường bao là tiên đoán được.
- P1 (30 ô `escale 6/10`): D1 decline 0/30, bỏ 11 ca âm, `P1−combined = 0,000000` → FAIL.
- P2 (train gate10/11 → test gate12+P1): `P2−ours = +0,0000`, CI [0,0], accuracy 0,435 → FAIL.
- P3 (pilot `quota_yield−quota`): `rule = 0,6012 < ours 0,6036`, bỏ 9 ca âm → FAIL; đạo hàm
  trên `quota` không chuyển sang `coalesce`.
- P4 (pilot 8 epoch trên arm coalesced): n=6 `+0,0255` (CI [0,0000;0,0532]); mở rộng
  **n=150** còn `+0,003758`, CI [−0,0005;+0,0081], bắt 25/55 ca âm → **chưa đủ**, không nâng claim.
- Lý thuyết: `THEORY-ENVELOPE.md` — điều kiện `ρ` bị bác bỏ (0,6667 < always-yc 0,6855);
  `THEORY-COUPLED.md` — mô hình CPU–egress–deadline; sweep phát triển ủng hộ `g≥1`
  (0,739069 vs 0,735751/0,731285) nhưng **xác nhận prospective FAIL**: rule 0,734058 <
  always-fc 0,738279, CI [−0,0199;+0,0115], g=1 âm −0,026 → không claim (`COUPLED-RESULT.md`).
- Nhánh theorem: `THEOREM-MODEL.md` — fluid LP CPU+egress+deadline, Proposition 1 (cap egress),
  Theorem fluid-limit, Corollary (C1) ρ-order + (C2) `q_T b ≤ B D_T` + (C3) `s_T/w_T ≤ B/b`.
  Đây là khung chứng minh, **chưa có claim thực nghiệm**; các thất bại cũ được đọc là thiếu C2/C3.
- Synthetic validation (`THEOREM-SIM-RESULT.md`): U≤0,75 yield luôn âm; U=1 đổi dấu theo D
  (−0,1305 tại D=4 → +0,0155 tại D=16); U≥1,25 dương mọi D (tối đa +0,0426). Xác nhận cơ chế C2/C3.
  Burst: U=1 vẫn âm ở D=16 (−0,0029), dương từ U=1,25 → C2 là ràng buộc thật.
  Strict T-priority sụp (0,4931 vs 0,9257) → quota là bắt buộc, không phải priority tuyệt đối.
  Ứng viên quota50 + cổng `U≥1`: +0,0254 (không burst) / +0,0236 (burst) so fair — synthetic,
  **chưa claim trace**; go/no-go ở `FEASIBILITY.md`.
  Kiểm tra trace (`CAP50-RESULT.md`): overall −0,0001; corpus2 −0,012, corpus3 +0,023,
  original −0,017; g=1 chỉ +0,011 nhưng corpus2/original âm → **FAIL, không claim**.
- Quota theo định lý (`MATCH-RESULT.md`): synthetic rất mạnh (U<1 +0,16…+0,17 so fair);
  trace overall +0,00133, CI [−0,01245;+0,01492], corpus2/original âm → **FAIL trace**;
  `TMatchK` 1,5/2,0 giống hệt k=1 → quota không phải nút cổ chai.
  Chứng minh đầy đủ: `THEOREM-PROOF.md`; khóa thống kê: `STATS-LOCK.md`.
  Baseline ngoài: `BASELINES-RESULT.md` — yield +0,00178 pooled; greedy_density −0,185,
  EDF −0,169, fair_queue −0,055; drop −15,5k, on-time T +4,7 pp.
  **Correction:** với `X̃`, density là `1/(wλ)`, không phải `u/w`; C1 cũ chỉ đúng cho
  mục tiêu tổng utility hoặc khi `λ` bằng nhau.
- Pseudo-replication: 150 dòng = 30 cụm; cluster CI pilot [−0,0056;+0,0138] → không significant.
- 3 board chỉ là data path (24/24), không có per-policy `X̃`; `pub_us` 2209/4590/4207 µs,
  trace corpus chỉ phản ánh board nhanh nhất.
- Gate 12 là limitation trung tâm của đóng góp chính (backlog-aware), không được chôn: semantic bền 11/11,
  backlog chỉ 8/11 trên trace thật.
- Gate 11 interaction âm: ở 1000/1600 `both − backlog = +0,35 pp`, CI [−0,75,+1,44], 7/16
  → coalescing gần như không thêm gì trên nền yield ở quy mô lớn. Không cộng hai phần.

## 3. Trạng thái công việc — tất cả đã hoàn tất

| Việc | Trạng thái |
|---|---|
| M5 24 lượt + `GATE-M5-RESULT.md` | ✅ Xong 24/24, W1 24/24 |
| M5MECH 18 lượt + `GATE-M5MECH-RESULT.md` | ✅ Xong 18/18; M1/M3 trượt, M2 một phần, M4 PASS |
| Ablation `quota_yield` + sửa `Name()` + `TestYieldAblationGate` | ✅ build/vet/test xanh, test PASS |
| Gate 11 prereg + 32 instance + result | ✅ Xong, A1–A4 PASS |
| `STATS-ROBUSTNESS.md` | ✅ Xong (bootstrap 10k + sign test) |
| `GATE-ARTIFACT-GAPS.md` | ✅ Xong |
| §9.34 trong `ARCHITECTURE-PAPER.md` | ✅ Đã viết |
| `HANDOFF.md` HEAD/trạng thái | ✅ Cập nhật Phase A Q1-candidate; bằng chứng `4fcf644`, không đổi số/policy |
| Commit | ✅ Phase A chỉ sửa prose/docs/citation/hình; không đụng `measurements/`; không tuyên bố Q1 accepted |
| P1/P2/P3 + hạ claim | ✅ `P1-PREREG.md`, `P1-RESULT.md`, `P2-PREREG.md`, `P2-RESULT.md`, `P3-RESULT.md`, mục 1c |
| P0.1/P0.2 | ✅ `THEOREM-PROOF.md`, `STATS-LOCK.md` |
| P1 baseline ngoài | ✅ `BASELINES-RESULT.md`; yield +0,0018 pooled, baseline −0,055…−0,185 |
| P2 sửa paper | ✅ `paper/CLOUD-3-CPU.tex` 16 trang, thêm theorem/baseline/metric/phase; compile sạch |
| Cover letter | ✅ `paper/COVER-LETTER-IOTJ.md` |
| Giảm trang | ✅ `paper/SUPPLEMENT-PLAN.md` (16→12,5–13,5 trang) |
| Reproducibility | ✅ `paper/REPRO-MANIFEST.md`; `./reproduce.sh` rc=0, 16 trang |
| Consistency audit | ✅ `paper/CONSISTENCY-AUDIT.md`; 0 undefined, claim–số khớp |

Q1-candidate Phase A: paper 16 trang, 13 hình, 21 bảng, 40/40 refs; `./reproduce.sh` sạch;
PROPOSAL↔IEEE không mâu thuẫn; §15.3 của `ARCHITECTURE-PAPER.md` không được trích.
Phase B tách artifact, không sửa Phase A.

## 4. Kiểm tra nhanh

```bash
cd "CLOUD-3-GATEWAY/src"
export PATH=/tmp/opencode/go/bin:$PATH
go build ./... && go vet ./... && go test ./... -count=1
go test ./cmd/eval -run 'TestYield|TestYieldScale|TestYieldAblation' -count=1
```

## 5. Post-lock transport checks (03/12/2026, exploratory)

- `P5-PREREG.md` / `P5-RESULT.md`: trace nodes 4/8/16, escale 0,5/1,5/6,
  n=54. adapt40 − yield **+0,01166** [+0,00568;+0,01860]; yield − fair −0,00364.
- `P6-PREREG.md` / `P6-RESULT.md`: fresh trace nodes 6/12, escale 1/3,
  DT 6/10, n=48. adapt40 − yield **+0,00839** [+0,00428;+0,01306];
  yield − fair −0,00006.
- `P7-EXPLORATORY.md`: synthetic ci36 shape, n=36. yield − fair **+0,10563**;
  adapt40 − yield **−0,05058** [−0,07376;−0,02734].
- `MAXWEIGHT-RESULT.md`: queue-aware max-weight baseline, frozen 24-cell grid,
  n=24. max_weight − fair **−0,11964** (24/24 âm); mạnh hơn EDF/FIFO/greedy
  nhưng vẫn thua fair.
- `WHITTLE-RESULT.md`: exact index cho finite-state batch/geometric-deadline
  relaxation, cùng 24 cell. whittle_queue − fair **−0,130134** (0/24 thắng);
  đây là relaxation, không phải full MDP; vẫn là negative baseline, không thêm
  vào bảng paper.
- `paper/FINITE-SAMPLE-BOUND.md`: certified finite-horizon resource LP bound
  (đúng cho mọi policy), kiểm tra 18 cell synthetic đều dưới bound; **không**
  phải finite-sample convergence theorem.
- `P8-PREREG.md` / `P8-RESULT.md`: guard `s_T<0,30` → fair, lưới mới n=24.
  guard − yield **+0,00423** CI **[−0,00113;+0,01119]** → **H1 FAIL**, không
  triển khai; H2/H3 pass.
- `GUARD-RUNTIME-RESULT.md`: runtime guard theo epoch, cùng ngưỡng. guard −
  yield P5 **+0,00422**, P6 **+0,00174**, P8 **+0,00380**, P7 **0,00000**;
  pooled trace **+0,00320** [+0,00114;+0,00575]. P8 riêng chứa 0.
- `P9-PREREG.md` / `P9-RESULT.md`: runtime guard trên lưới mới n=48. guard −
  yield **−0,00043** [−0,00348;+0,00282] → **H1 FAIL**; guard − fair −0,00032,
  H2 pass. Nhánh runtime đóng; không claim.

Kết luận: **đảo hạng theo miền workload**. Không thay thuật toán/claim; paper
phải ghi đây là scope limitation. “Fair coalescing là đối thủ mạnh nhất” chỉ
đúng trong tập baseline ngoài, không đúng với biến thể nội bộ adaptive-gap.
