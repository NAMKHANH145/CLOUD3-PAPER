# P4 — pilot-window trên arm coalesced: tín hiệu dương, chưa đủ (03/12/2026)

## Thiết lập

- Prereg: `P4-PREREG.md`; K=8/40 epoch; rule `X̃_pilot(yc) > X̃_pilot(fc)` → chọn yc.
- Trace corpus2 + corpus3, split holdout, seed 7: **n=6**.
- `RunPrefix` chấm cohort đến trước epoch 8; full run vẫn là `X̃` chuẩn.

## Kết quả

| | mean X̃ |
|---|---:|
| always `fair_coalesce` | 0,452272 |
| always `quota_yield_coalesce` | 0,484947 |
| **pilot rule** | **0,510410** |

- `rule − fc = +0,058138`; `rule − yc = +0,025463`, bootstrap 10k CI **[0,000000, 0,053241]**,
  sd 0,039691, p một phía ≈ 0,06.
- 4 ca âm; rule bắt **2/4** — đúng hai ca lớn (`trace2-rate1000-int500` −0,0833,
  `trace2-rate2000-int100` −0,0694) — bỏ hai ca nhỏ (`−0,0141`, `−0,0056`).
- Accuracy chọn đúng dấu: 4/6.

## Đọc kết quả

Pilot 8 epoch **thấy được cơ chế âm lớn** (T bão hoà/rơi) và tránh được nó; không thấy
được ca âm nhỏ interior — đúng như D1. Đây là tín hiệu ủng hộ, **không phải xác nhận**:
n=6, CI chạm 0, và 6 trace này đã từng dùng để mô tả đường bao.

## Mở rộng lưới (P4b, 150 ô)

Thêm escale 4/8/12 × 2 corpus × 5 seed:

- n=150: rule 0,689256 vs yc 0,685497 → **+0,003758**, CI [−0,000531; +0,008070].
- Bắt 25/55 ca âm, accuracy 0,70. Effect giảm khi tăng lưới; **pilot một mình chưa đủ**.

## Việc tiếp theo (P5)

- Corpus4 trace thật mới, prereg K=8 và rule y hệt; nếu CI dưới > 0 thì mới được nâng
  claim lên "pilot-window switching có bằng chứng ngoài mẫu".
- Không đổi K, không đổi dấu, không thêm feature sau khi thấy P4.