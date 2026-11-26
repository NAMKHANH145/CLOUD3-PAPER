# Gate 11 — tách đóng góp backlog-only và semantic-only (27/11/2026)

Chạy sau `GATE11-PREREG.md` (viết trước khi đo), **không đổi policy/seed/lưới**.
Artifact: `gate11-*.csv` (8 file), `run-gate11.sh`, `analyze-gate11.py`. 32 instance,
42 policy trong mỗi CSV; seed 7; `violations = 0` ở mọi dòng.

Sửa lỗi đi kèm: `Quota.Name()` giờ trả `quota_yield` cho `YieldWeights` không
`CoalesceLatest`; trước đó policy này bị gọi là `fair_queue` và trộn vào baseline.
`TestYieldAblationGate` PASS (X̃ yield-only 0,6833 so với fair_queue 0,5679,
`COALESCED = 0`).

## 1. Kết quả theo khối

| Khối | Policy | mean Δ vs `fair_queue` | CI 95% | min | thắng |
|---|---|---:|---|---:|---:|
| 8 node (ô mới, 16) | `fair_coalesce` (semantic-only) | +0,0721 | [+0,0479, +0,0962] | +0,0151 | 16/16 |
| 8 node | `quota_yield` (**backlog-only**) | **+0,1694** | [+0,1457, +0,1931] | +0,0792 | 16/16 |
| 8 node | `quota_yield_coalesce` (both) | **+0,1959** | [+0,1722, +0,2196] | +0,0917 | 16/16 |
| 1000/1600 node (16) | `fair_coalesce` | +0,0525 | [+0,0420, +0,0630] | +0,0250 | 16/16 |
| 1000/1600 node | `quota_yield` | +0,0758 | [+0,0483, +0,1033] | +0,0000 | 14/16 |
| 1000/1600 node | `quota_yield_coalesce` | **+0,0793** | [+0,0607, +0,0979] | +0,0369 | 16/16 |

Ghép cặp `both − từng phần`:

| Khối | `both − semantic` | `both − backlog` |
|---|---|---|
| 8 node | +0,1239 CI [+0,0963, +0,1514], 16/16 | +0,0265 CI [−0,0032, +0,0563], 10/16 |
| 1000/1600 | +0,0268 CI [+0,0067, +0,0469], 10/16 | +0,0035 CI [−0,0075, +0,0144], 7/16 |

## 2. Phần tách (tiêu chí A3)

`interaction = Δboth − Δsemantic − Δbacklog` (mỗi Δ so với `fair_queue` cùng instance):

| Khối | mean | CI 95% | âm |
|---|---:|---|---:|
| 8 node | **−0,0456** | [−0,0758, −0,0153] | 14/16 |
| 1000/1600 | **−0,0490** | [−0,0650, −0,0330] | 14/16 |

Hai cơ chế **chồng lấn (sub-additive)** ở cả hai khối: tổng hai phần đơn lẻ lớn hơn
phần kết hợp. Không được cộng +0,0721 + 0,1694 để suy +0,1959. Đây là kết quả đo,
không tune để làm phần tách bằng 0.

## 3. Đánh giá tiêu chí đã đăng ký

| Tiêu chí | Yêu cầu | Kết quả |
|---|---|---|
| A1 — `both` > `fair_queue` | ≥ 30/32 | **PASS — 32/32** |
| A2 — mean `both` ≥ max(đơn lẻ) ở **cả hai** khối | 2/2 khối | **PASS** (0,1959 > 0,1694 > 0,0721; 0,0793 > 0,0758 > 0,0525) |
| A3 — báo phần tách kèm CI | bắt buộc | **PASS** (bảng mục 2) |
| A4 — `backlog-only` > `fair_queue` | ≥ 28/32 | **PASS — 30/32** |

`backlog-only` có 2 instance không thắng ở khối quy mô, trong đó có ca `min = 0,0000`
(hoà) — giữ nguyên, không loại bỏ. `COALESCED = 0` ở nhánh backlog-only (bởi test),
`violations = 0` ở mọi policy.

## 4. Kết luận được phép viết

- **Mỗi đóng góp có hiệu ứng riêng đo được trên holdout mới**: semantic-only
  +7,21 pp (8 node) / +5,25 pp (quy mô); backlog-only +16,94 pp / +7,58 pp,
  cả hai có CI dưới > 0 (riêng backlog-only quy mô có 2/16 không thắng).
- Kết hợp không kém hơn từng phần ở mức trung bình ở cả hai khối, nhưng **chồng lấn**
  (tương tác âm ~−4,6 đến −4,9 pp) — không cộng tuyến.
- Gate 11 **không** phá được ranh giới Gate 10 về thắng strict; đây là phép tách phần,
  không phải thay thế kết quả đó. §9.33 vẫn giữ nguyên các limitations.
- Không đưa `em=0,5` vào gate này (đã có CI âm ở Gate 10, giữ là limitation).
