# Gate 7 — kết quả (sau GATE7-PREREG, 26/11/2026)

Policy đã khoá: `quota_adapt40_coalesce` (`AdaptiveGap`, `AdaptDropFrac=0.4`,
`CoalesceLatest`, `NoLease`, `NoFloors`). Artifact: `gate7-1000-r{0.006,0.008,0.01}.csv`.
File kết quả này được ghi bổ sung ngày 26/11/2026; số liệu lấy từ CSV đã chạy, không đo lại.

## Kết quả so với `fair_coalesce` (X̃ tuyệt đối)

| rm | near | burst | outage | sustained | mean Δ vs `fair_queue` |
|---:|---:|---:|---:|---:|---:|
| 0,006 | 0,4167 = 0,4167 | 0,4348 > 0,4259 | 0,4662 > 0,4591 | 0,4010 < 0,4113 | adapt +0,0435 / fc +0,0421 |
| 0,008 | 0,4573 < 0,4878 | 0,4648 > 0,4575 | 0,4662 > 0,4591 | 0,4133 < 0,4249 | adapt +0,0592 / fc +0,0662 |
| 0,010 | 0,4573 < 0,4878 | 0,4648 > 0,4575 | 0,4266 > 0,4199 | 0,4402 > 0,4364 | adapt +0,0596 / fc +0,0628 |

So với `fair_coalesce`: **7 thắng, 1 hoà, 4 thua trên 12 instance**.

## Đánh giá tiêu chí đã đăng ký

1. Thắng `fair_queue` 12/12 — **PASS** (mọi instance đều trên `fair_queue`).
2. Thắng `fair_coalesce` 12/12 (phá ranh giới Gate 6) — **FAIL** (7/12).
3. Thắng `quota_gapdrop_coalesce` và `quota_gapdrop_floor50_coalesce` 12/12 — **FAIL**
   (mean adapt +0,0435 < floor50 +0,0513 tại rm=0,006).
4. Drops không xấu hơn `fair_queue`, `COALESCED>0`, `violations=0` — **PASS**.

## Quyết định

Gate 7 **không đạt**. Adaptive gap không phá được ranh giới "1000 node thua semantic-only";
nó chỉ đảo được burst ở một số rm nhưng thua `fair_coalesce` ở near/sustained. Giữ nguyên
kết luận cũ: không claim dominance của gap weights ở 1000 node. Không chỉnh threshold sau
khi đã chạy.

Cơ chế thay thế được đăng ký ở Gate 10 (`quota_yield_coalesce`, §9.33) và đã phá ranh giới
ở mức trung bình; Gate 7 vẫn được giữ như hồ sơ thất bại.
