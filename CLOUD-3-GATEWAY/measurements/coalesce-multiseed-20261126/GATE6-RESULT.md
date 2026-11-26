# Gate 6 — kết quả (sau GATE6-PREREG, commit 283c47f)

Holdout 1000 node logic, `rate-mult ∈ {0.006,0.008,0.01}`, `ebytes-mult=1`, 4 workload.
Policy floor `FloorRatio=0.5` được khoá trên calibration 8/64/256 node.

| Cấu hình | `burst`: fc / gd / floor | near_budget | outage | overload | Số instance floor thắng cả fc lẫn gd |
|---|---|---|---|---|---:|
| r=0.006 | +0,0250 / −0,0121 / **+0,0549** | floor = gd < fc | floor > fc, gd | floor < fc | 2/4 |
| r=0.008 | +0,0676 / −0,0261 / **+0,0567** | floor = gd < fc | floor > fc, gd | floor < fc | 1/4 |
| r=0.01 | +0,0676 / −0,0261 / +0,0567 | floor = gd < fc | floor > fc, gd | floor < fc | 1/4 |

## Đánh giá

- **H1 semantic: PASS** — `fair_coalesce` thắng `fair_queue` ở 12/12 instance.
- **H2 backlog+floor vs baseline: PASS** — floor thắng `fair_queue` ở 12/12
  (riêng burst đã đảo từ âm sang dương: −0,0014 → +0,0567 ở r=0,008).
- **H3 floor dominance: FAIL** — floor không vượt `fair_coalesce` ở 8/12 instance;
  trên burst r=0,008 floor +0,0567 vẫn thua semantic +0,0676.
- Drops tốt hơn `fair_queue` ở mọi instance; `COALESCED>0`, `violations=0`.

## Quyết định

**Không mở rộng claim dominance của backlog-aware sang 1000 node.** Kết quả đúng là:
tại quy mô lớn, semantics-aware vẫn là cơ chế dẫn đầu; backlog+floor **loại bỏ được
tác hại âm** của backlog-aware thuần trên burst nhưng **chưa vượt** semantic-only.
Trong paper giữ nguyên scoped claim §9.32 (8 node CPU-limited) và ghi rõ ranh giới
quy mô này. Không chỉnh floor/seed sau khi đã chạy holdout; muốn thử tiếp cần corpus mới.
