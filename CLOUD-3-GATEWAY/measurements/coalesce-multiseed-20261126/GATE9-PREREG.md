# Đăng ký gate 9: CI thật từ ensemble workload ngẫu nhiên — 26/11/2026

Viết **trước** khi chạy `-mode jitter`.

## Vấn đề

`-mode coalesce` với 20 seed cho `X̃` giống hệt vì simulator xác định theo workload.
Không được gọi đó là 20 lần lặp độc lập. Chế độ `jitter` dùng seed để rút ngẫu nhiên
tốc độ và egress volume trong ±20% quanh 4 workload đã đăng ký → mỗi seed là một
**workload instance khác nhau**.

## Cấu hình khoá

- `-mode jitter`, seed list **1..20**, mỗi seed một lần.
- Policy: `fair_coalesce` (semantic), `quota_gapdrop` (backlog),
  `quota_gapdrop_coalesce` (kết hợp); baseline `fair_queue` cùng seed/cấu hình.
- Thống kê: ΔX̃ = X̃(policy) − X̃(fair_queue) trên 20 seed, cho **mỗi** workload;
  CI 95% t-based (n=20, t≈2.09).

## Tiêu chí

1. Với mỗi 4 workload, CI dưới của ΔX̃ > 0 cho `fair_coalesce`.
2. Với mỗi 4 workload, CI dưới của ΔX̃ > 0 cho `quota_gapdrop`.
3. Với mỗi 4 workload, CI dưới của ΔX̃ > 0 cho `quota_gapdrop_coalesce`.
4. `violations=0`, `COALESCED>0`, drops không xấu hơn `fair_queue` (trung bình).

## Quyết định

- Đủ → được báo **CI thật** cho cả hai đóng góp trong miền workload ngẫu nhiên
  ±20% quanh bộ đã đăng ký; thay thế hoàn toàn tuyên bố "20 seed giống hệt".
- Thiếu → báo CI âm/thấp thật, không đổi seed list hay độ jitter.
