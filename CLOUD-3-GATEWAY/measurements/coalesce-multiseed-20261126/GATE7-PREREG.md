# Đăng ký gate 7: adaptive gap để dominance ở 1000 node — 26/11/2026

Viết **trước** khi chạy policy adaptive trên tập 1000 node.

## Calibration (đã chạy, không dùng làm holdout)

`nodes ∈ {8,64,256}`, `rate-mult = 8/nodes`, `ebytes-mult=1`, seed 7.
Quét threshold `{0.2,0.4,0.6,0.8}` của drop fraction: 0.4 cho kết quả tốt nhất
trung bình (thắng `fair_coalesce` và `quota_gapdrop` ở hầu hết workload;
0.2 thắng burst 8-node nhưng thua ở overload; 0.6/0.8 rơi về gap thuần).
**Khoá `AdaptDropFrac = 0.4`.**

Cơ chế: nếu `NodeDropped/OfferedSamples > 0.4`, dùng E/Q-gap weights (T giữ density
prior); ngược lại dùng gapdrop. Kết hợp `CoalesceLatest`, không lease/sàn hạn.

## Holdout (chưa từng chạy policy adaptive)

`nodes=1000`, `rate-mult ∈ {0.006,0.008,0.01}`, `ebytes-mult=1`, seed 7,
4 workload đăng ký → **12 instance**. Đối chiếu `fair_queue`, `fair_coalesce`,
`quota_gapdrop_coalesce`, `quota_gapdrop_floor50_coalesce`.

## Tiêu chí

1. `X̃(quota_adapt40_coalesce) > X̃(fair_queue)` trên 12/12.
2. `> X̃(fair_coalesce)` trên 12/12 (phá ranh giới Gate 6).
3. `> X̃(quota_gapdrop_coalesce)` và `> X̃(quota_gapdrop_floor50_coalesce)` trên 12/12.
4. `node_dropped` không xấu hơn `fair_queue`; `COALESCED>0`; `violations=0`.

## Quyết định

- Đủ → được **xoá ranh giới "1000 node thua semantic-only"** và claim dominance
  của cả hai cơ chế ở mọi quy mô đã đo (8–1000 node logic).
- Thiếu → báo số thật; không chỉnh threshold sau khi chạy holdout.
