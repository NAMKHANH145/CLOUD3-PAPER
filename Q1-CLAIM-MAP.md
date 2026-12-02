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
| **H. Đường bao vận hành** | CPU-bound/mẫu cứu được: yield có lợi; uplink-bound: thua nhẹ; T vắng/tải rất cao: hoà | Gate 11 8-node +16,94 pp; HIL H +55 % batch; Gate 12 âm 3 trace | Gate 15: phân loại bằng `s_E<0,5 & drops>0` chỉ khớp 3/11, 2/32, 7/16 → **FAIL**, không claim predictive | Đường bao là **mô tả**, chưa tiên đoán được; không cộng +sem+back (interaction −4,56/−4,90 pp) |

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

## 2. Bằng chứng âm phải giữ nguyên

- Lease/sàn hạn bị bác bỏ; Gates 1(corpus1)/2/3/6/7/8 thất bại.
- Gate 6: `GapFloor=0.5` đảo burst 1000 node từ −2,61 pp → +0,0567 pp nhưng vẫn thua
  semantic-only +0,0676 pp; cơ chế **yield** mới phá ở mức trung bình, không phải gap weights cũ.
- Gate 8: 1500–2000 node `regime` thua `fair_coalesce`, CI [−0,0276,+0,0029].
- Gate 10: `em=0,5` −0,0231 CI [−0,0473,+0,0012]; `rm=1` n≥2400 xấp xỉ nhau;
  12/16 instance `rm=8/n` thoái hoá (lỗi prereg, đã ghi).
- Gate 2/3/4: chỉ có prereg + prose, **không có result artifact** (`GATE-ARTIFACT-GAPS.md`).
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

Q1-candidate Phase A: paper 15 trang, 12 hình, 19 bảng, 40/40 refs; `./reproduce.sh` sạch;
PROPOSAL↔IEEE không mâu thuẫn; §15.3 của `ARCHITECTURE-PAPER.md` không được trích.
Phase B tách artifact, không sửa Phase A.

## 4. Kiểm tra nhanh

```bash
cd "CLOUD-3-GATEWAY/src"
export PATH=/tmp/opencode/go/bin:$PATH
go build ./... && go vet ./... && go test ./... -count=1
go test ./cmd/eval -run 'TestYield|TestYieldScale|TestYieldAblation' -count=1
```
