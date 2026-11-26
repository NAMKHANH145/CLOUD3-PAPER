# Đăng ký gate 6: sửa ranh giới quy mô 1000 node — 26/11/2026

Viết **trước** khi chạy policy có `GapFloor` trên tập holdout này.

## Calibration (đã dùng, không dùng lại làm holdout)

`nodes ∈ {8,64,256}`, `rate-mult = 8/nodes`, `ebytes-mult = 1`, seed 7.
Quét `FloorRatio ∈ {0.25,0.5,0.75,1.0}`: 0.25 không đổi kết quả;
`≥0.5` cho cùng số và cải thiện burst ở mọi quy mô
(+15,78/+7,38/+7,27 pp so với +10,12/+1,65/+1,66 pp của bản không floor).
**Khoá `FloorRatio = 0.5`** (giá trị nhỏ nhất đạt nền ổn định).

Cơ chế: `w_k = max(gap_k, 0.5·density_k)` trước khi chuẩn hoá; ngăn lớp đã đạt
`s_k≈1` (thường Q) bị tước CPU trong burst, nguyên nhân làm backlog-aware thua
ở 1000 node.

## Holdout (chưa từng chạy policy có floor)

- `nodes = 1000`, `rate-mult ∈ {0.006, 0.008, 0.01}`, `ebytes-mult = 1`, seed 7;
  4 workload đăng ký × 3 cấu hình = **12 instance**.
- Baseline `fair_queue`; đối chiếu `fair_coalesce`, `quota_gapdrop`,
  `quota_gapdrop_coalesce`, `quota_gapdrop_floor50_coalesce`.

## Tiêu chí

1. **H1 semantic**: `X̃(fair_coalesce) > X̃(fair_queue)` trên mọi instance.
2. **H2 backlog+floor**: `X̃(quota_gapdrop_floor50_coalesce) > X̃(fair_queue)` trên mọi instance.
3. **H3**: policy floor thắng `fair_coalesce` và `quota_gapdrop` trên mọi instance,
   riêng workload `burst` phải **đảo được kết quả âm cũ** (−2,61 pp / −0,14 pp).
4. `node_dropped` không xấu hơn `fair_queue`; `COALESCED > 0`; `violations = 0`.

## Quyết định

- Đủ → được mở rộng claim backlog-aware sang quy mô 1000 node logic.
- Thiếu → báo số thật; không chỉnh floor/seed sau khi chạy holdout.
- Hardware M5 (≥3 ESP32 thật) vẫn là mục tiêu riêng, chưa bị thay thế bởi kết quả này.
