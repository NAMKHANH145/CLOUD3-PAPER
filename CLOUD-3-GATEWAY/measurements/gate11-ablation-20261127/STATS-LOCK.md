# STATS-LOCK — khóa phân tích cho mức B (03/12/2026)

Mục đích: chốt đơn vị thống kê, CI, và cách đọc mọi con số trước khi viết paper.
Từ đây **không chạy thêm grid để tìm positive**; mọi phân tích mới là exploratory.

## 1. Đơn vị tái lập

- **Đơn vị độc lập:** một trace (file) × một cấu hình `(g, DT)`; không phải seed.
- 5 seed trong trace mode cho cùng kết quả (deterministic); 150 dòng P4 thực chất
  là **30 trace-cluster**, không phải 150 mẫu độc lập.
- Bootstrap: resample **theo trace**, không theo dòng; 10.000 lần; percentile 2,5/97,5.
- Với qmatch/cap50: 8 trace-cluster (corpus2: 3, corpus3: 3, original: 2).

## 2. Bảng claim đã khóa

| # | Claim | Ước lượng | CI / đếm | Nguồn | Mức |
|---|---|---|---|---|---|
| 1 | Yield − fair (Gate 10, 16 instance) | **+0,0171** | [+0,0020; +0,0322] | Gate 10 | trung bình, không strict |
| 2 | Coalesce − fair (36 instance) | **+0,0964** | [+0,0687; +0,1241] | Gate 5 | mạnh |
| 3 | Combined − fair (36 instance) | **+0,2020** | [+0,1800; +0,2240] | Gate 5-CI | mạnh, in-sample |
| 4 | Envelope: semantic trên 11 trace | **+0,0564**, 11/11 dương | — | Gate 12 | mô tả |
| 5 | Envelope: backlog trên 11 trace | **+0,0955**, 8/11 dương | — | Gate 12 | mô tả, có 3 âm |
| 6 | Guard D1 so với always-ours (S1) | **+0,00192** | [+0,00000; +0,00440], n=123 | S1 | **directional**, CI chạm 0 |
| 7 | Guard bắt ca âm | **3/3** | 0/108 dương oan | S1 | hồi cứu |
| 8 | P4 pilot rule (n=6) | **+0,025463** | [0,000000; 0,053241] | P4 | nhỏ, đã dùng trace |
| 9 | P4b (n=150 → 30 cluster) | **+0,003758** | [−0,000531; +0,008070] | P4 | **không đạt** |
| 10 | Cap50 − fair (72 dòng) | **−0,00010** | [−0,01760; +0,01808] | CAP50 | **FAIL** |
| 11 | qmatch − fair (72 dòng) | **+0,00133** | [−0,01245; +0,01492] | MATCH | **FAIL** |

## 3. Chi tiết các claim thất bại

### 3.1. Cap50

- corpus2: −0,01175; corpus3: +0,02276; original: −0,01689.
- Theo `g`: 0,5 → −0,0251; 1,0 → +0,0116; 1,5 → +0,0084.
- 26 dương / 46 âm / 0 hoà.

### 3.2. qmatch

- corpus2: −0,00398; corpus3: +0,01197; original: −0,00665.
- Theo `g`: 0,5 → −0,00154; 1,0 → +0,00528; 1,5 → +0,00025.
- 24 dương / 21 âm / **27 hoà** (cap không bind).
- `TMatchK` 1,5 và 2,0 cho kết quả **giống hệt** k=1: quota không phải nút cổ chai.

### 3.3. Switching rules

- P1: D1 − always-combined = **0,000000** [0; 0]; 25/30 dương, 5 hoà, 0 âm.
- P2: P2 − ours = **+0,00000**; accuracy 0,435; ours 0,6036, always-fc 0,5765,
  fixed-priority 0,4377, oracle 0,6275.
- P3: rule − ours = **−0,0024**; bỏ 9 ca âm, 6 ca hại >1 pp.
- P4b: +0,003758 [−0,000531; +0,008070]; bắt 25/55 ca âm, accuracy 0,70.

## 4. Synthetic (không phải trace)

`synth_coupled.py`, 5 seed, C=4, λ=(2,1,1), w=1, u=(1,2;1;1), `X` = trung bình
`served/offered`. qmatch = cấp T `min(1,U)·demand_T`.

| U | fair | q50 | qmatch |
|---:|---:|---:|---:|
| 0,50 | 0,6661 | 0,6361 | **0,8318** |
| 0,75 | 0,7093 | 0,6438 | **0,8617** |
| 1,00 | 0,9073 | 0,9448 | 0,9448 |
| 1,25 | 0,9149 | 0,9448 | 0,9448 |
| 1,50 | 0,9162 | 0,9448 | 0,9448 |
| 2,00 | 0,9166 | 0,9448 | 0,9448 |

Burst: qmatch 0,8139–0,8919 ở U≤0,75; 0,9307–0,9785 ở U≥1.
Đây là **kiểm chứng cơ chế**, không dùng để suy ra trace.

## 5. Cách đọc CI

- CI của guard chạm 0: chỉ được nói “directional, dương ở 3/3 lần kích hoạt”,
  **không** nói “significant”.
- P4b CI chứa 0: không claim.
- qmatch/cap50 CI chứa 0: không claim.
- A1 Gate 10 CI dương nhưng tiêu chí strict 8/16 thắng: chỉ claim **trung bình**.

## 6. Multiplicity và stop rule

- Các phân tích P1–P4, cap50, qmatch đã dùng cùng 8–30 trace; không có holdout mới.
- Không thêm p-value; không đổi ngưỡng; không chọn ô đẹp.
- Stop rule: sau 03/12/2026, mọi thay đổi threshold/quota là **post-hoc**, phải ghi rõ
  và không được nâng claim.

## 7. Rủi ro còn lại

1. 8 cluster là quá ít cho CI tin cậy; mọi CI chỉ là tham khảo.
2. Không có hardware policy A/B; M5 chỉ data-path.
3. Không có baseline ngoài (Whittle/utility accrual) — reviewer sẽ hỏi.
4. Theorem là fluid-limit, chưa có finite-sample bound.

## 8. Kết luận khóa

**Mức B:** claim 1–7 là phần đứng; claim 8–11 là negative/exploratory, chỉ dùng để
giải thích envelope và giới hạn. Không có claim “switching thắng” ngoài guard.

## 9. Post-lock transport, baseline and guard checks (P5–P9, exploratory)

Sau khi khóa, ba lưới transport mới so `quota_yield_coalesce` với biến thể có sẵn
`quota_adapt40_coalesce`:

| Lưới | n | yield − fair | adapt40 − yield |
|---|---:|---:|---:|
| P5 trace (nodes 4/8/16; escale 0,5/1,5/6) | 54 | −0,00364 | **+0,01166** [+0,00568;+0,01860] |
| P6 trace (nodes 6/12; escale 1/3; DT 6/10) | 48 | −0,00006 | **+0,00839** [+0,00428;+0,01306] |
| P7 synthetic coalesce (ci36) | 36 | **+0,10563** | **−0,05058** [−0,07376;−0,02734] |

Đây là **đảo hạng**, không phải một thuật toán thắng mọi nơi. P5/P6 cho thấy
adaptive-gap mạnh hơn trên trace; P7 cho thấy yield mạnh hơn nhiều trên lưới
tổng hợp đang giữ các claim +0,0171/+0,0964/+0,2020.

Không thay thuật toán, không đổi claim, không thêm dòng vào bảng khóa. Nếu đưa
vào paper, chỉ được viết như scope limitation: “fair coalescing là đối thủ
ngoài mạnh nhất; một biến thể nội bộ adaptive-gap mạnh hơn trên trace nhưng yếu
hơn trên lưới tổng hợp”.

Bổ sung sau P5–P8:

- **Max-weight baseline** (`MAXWEIGHT-RESULT.md`): −0,11964 so fair trên đúng
  lưới 24 cell; 24/24 cell âm. Mạnh hơn EDF/FIFO/greedy nhưng vẫn thua fair;
  không thay thế Whittle.
- **Guard P8** (`P8-PREREG.md`, `P8-RESULT.md`): `s_T<0,30` → fair, lưới mới
  n=24. guard − yield +0,00423, CI [−0,00113;+0,01119] → H1 FAIL. Không triển
  khai; H2/H3 pass. Đây là counterfactual theo cell, không phải runtime switch.
- **Runtime guard** (`GUARD-RUNTIME-RESULT.md`): cùng ngưỡng, chạy theo epoch
  sau warm-up. Post-hoc: guard − yield P5 +0,00422, P6 +0,00174, P8 +0,00380,
  P7 **0,00000**; pooled trace n=126 +0,00320 CI [+0,00114;+0,00575].
- **P9 runtime, fresh grid** (`P9-PREREG.md`, `P9-RESULT.md`): n=48, guard −
  yield **−0,00043** CI [−0,00348;+0,00282] → H1 FAIL; guard − fair −0,00032,
  H2 pass. Nhánh runtime **đóng** theo luật P9; không tune threshold/warm-up.
- Không sửa threshold sau P8/P9; P9 được prereg trước khi chạy.
## 10. Baseline ngoài (03/12/2026)

`trace2`, 3 corpus × 3 g × DT=8, paired theo workload (n=24). Δ so `fair_coalesce`:

| Policy | Δ |
|---|---:|
| `quota_yield_coalesce` | **+0,00178** |
| `quota_cap50_yield_coalesce` | +0,00052 |
| `fair_queue` | −0,05452 |
| `edf` | −0,16916 |
| `greedy_density` | −0,18529 |
| `fixed_priority` | −0,18529 |

Metric phụ: yield giảm `node_dropped` 15.456, tăng `on_time_T` +0,0469, giảm
`latp50_T` 0,479; `latp99_T` không đổi. Không claim “thắng mọi baseline” vì
`fair_coalesce` vẫn là đối thủ mạnh nhất và chênh lệch nhỏ.
