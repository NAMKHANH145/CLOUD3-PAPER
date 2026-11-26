# Đăng ký gate 10: dominance của backlog-aware ở quy mô lớn — 26/11/2026

Viết **trước** khi chạy policy `quota_yield_coalesce` trên các mốc node chưa từng chạy.

## Cơ chế khoá (không có ngưỡng)

`quota_yield_coalesce` = `Quota{YieldWeights: true, CoalesceLatest: true, NoLease: true, NoFloors: true}`.

Trọng số lớp là **lợi nhuận thực tế trên mỗi core·s**:

```
w_k = y_k / V_k^off ,   y_k = utility đã kiếm được của lớp k / CPU work đã tiêu cho lớp k
```

chia cho `V_k^off` (utility offered luỹ kế) để đổi utility thô thành **phần X̃** mà lớp đó
đóng góp. Lớp nào tiêu CPU mà không biến thành utility cam kết (mẫu rơi tại node, batch
hết hạn, egress bị chặn bởi uplink, query trễ hạn) sẽ có `y_k` thấp và mất CPU; lớp nào
vẫn đổi core·s thành X̃ thì giữ CPU. Trước khi một lớp kiếm được gì, dùng mật độ utility
lý thuyết `U_k/c_k` làm prior nên không có cold-start starvation. Không có ngưỡng, không
có hằng số tune; `WMin` là sàn starvation đã có trong cấu hình đăng ký.

## Calibration đã dùng (không phải holdout)

Cơ chế được phát triển và kiểm trên các mốc **đã dùng trước đó**: 8, 1000, 1500, 2000,
3000 node; `rate-mult` giữ tổng tải như 8 node (`8/nodes`) hoặc `{0.006,0.008,0.01}` tại
1000 node; `ebytes-mult ∈ {0.5,1,2}`. Các kết quả này **không** được dùng làm bằng chứng
holdout; chúng chỉ khoá cơ chế. Đặc biệt, tại `ebytes-mult=0.5` cơ chế thua
`fair_coalesce` trên burst (xem limitations), nên `em=0.5` không phải miền claim chính.

## Holdout chính (chưa từng chạy với bất kỳ policy nào)

- `nodes ∈ {1200, 1600, 2400, 3200}`, `rate-mult = 8/nodes`, `ebytes-mult = 1`, seed 7,
  4 workload đăng ký → **16 instance**.
- Đối chiếu: `fair_queue`, `fair_coalesce`, `quota_gapdrop_coalesce`,
  `quota_gapdrop_floor50_coalesce`.
- Đây là các mốc node **chưa từng chạy**; 1000/1500/2000/3000 đã dùng trong calibration.

## Tiêu chí

1. `quota_yield_coalesce` thắng `fair_queue` ở **16/16** instance.
2. `mean ΔX̃(yield − fair_coalesce) > 0` với **CI 95% t-based (n=16) có cận dưới > 0**.
3. Thắng `fair_coalesce` ở **≥ 14/16** instance.
4. `node_dropped` trung bình không xấu hơn `fair_queue`; `violations=0`; `COALESCED>0`.

## Báo cáo bắt buộc (kể cả khi trượt)

- Chạy thêm `ebytes-mult ∈ {0.5, 2}` trên cùng 16 mốc → 32 instance robustness; báo
  mean ΔX̃ và **mọi** instance thua, không loại bỏ.
- Chạy lại replication tại `nodes=1000`, `rate-mult ∈ {0.006,0.008,0.01}`, `em=1`
  (12 instance) — nhãn **replication**, không phải holdout, vì 1000 node đã dùng.

## Quyết định

- Đủ 1–4 → được claim: **backlog-aware (realised-yield) vượt semantic-only ở quy mô
  1000–3200 node với egress mức đăng ký (em=1)**, phá ranh giới Gate 6. Mọi thua ở
  `em∈{0.5,2}` phải ghi vào limitations, không giấu.
- Thiếu → báo số thật; không chỉnh cơ chế, seed, hay mốc node sau khi đã chạy holdout.
