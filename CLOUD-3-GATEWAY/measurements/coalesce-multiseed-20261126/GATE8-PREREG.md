# Đăng ký gate 8: dominance trung bình ở quy mô ≥1500 node — 26/11/2026

Viết **trước** khi chạy policy `quota_regime...` trên tập holdout này.

## Calibration (đã dùng, không dùng làm holdout)

- 8/64/256 node (`rate-mult = 8/nodes`) và 1000 node (`rate-mult ∈ {0.006,0.008,0.01}`),
  seed 7, `ebytes-mult=1`. Quét backlog thresholds `{0.0008,0.00095,0.0011}`,
  drop threshold `{0.70,0.73,0.75}`.
- Trên 1000 node, policy `quota_regime00095_d73_coalesce` có **mean ΔX̃ = +0,0776**,
  cao hơn `fair_coalesce` (+0,0645), `quota_gapdrop_floor50_coalesce` (+0,0576)
  và `quota_gapdrop_coalesce` (+0,0431); thắng `fair_queue` ở 8/8 workload.
  **Khoá cấu hình này**; không đổi threshold sau khi chạy holdout.

## Holdout (chưa từng chạy policy này)

- `nodes ∈ {1500, 2000}`, `rate-mult = 8/nodes` (giữ tổng tải như 8×150),
  `ebytes-mult ∈ {0.5, 2}`, seed 7 → 2 × 2 × 4 = **16 instance mới**.
- Đối chiếu: `fair_queue`, `fair_coalesce`, `quota_gapdrop_coalesce`,
  `quota_gapdrop_floor50_coalesce`.

## Tiêu chí

1. Policy khoá thắng `fair_queue` ở **16/16** instance.
2. Mean ΔX̃ của policy khoá **lớn hơn** mean của `fair_coalesce` và của
   `quota_gapdrop_coalesce`, với khoảng tin cậy 95% (t-based, n=16) của
   `(policy − fair_coalesce)` có cận dưới > 0.
3. `node_dropped` trung bình không xấu hơn `fair_queue`; `COALESCED>0`; `violations=0`.

## Quyết định

- Đủ → được **xoá ranh giới quy mô** ở mức trung bình: cả hai cơ chế, khi điều phối
  theo chế độ quan sát được, vượt đối chứng ở mọi quy mô đã đo (8–2000 node logic).
- Thiếu → báo mean/CI thật; không chỉnh threshold.
