# Đăng ký gate 5: độ bền trước nhiễu tham số — 26/11/2026

Viết **trước** khi chạy quét. Không đổi ngưỡng sau khi có kết quả.

## Lý do

20 seed cho `X̃` giống hệt: simulator xác định theo workload, seed không tạo ra biến thiên.
Vì thế không được báo "CI qua 20 seed" như thể đó là 20 lần lặp độc lập. Thay vào đó
đánh giá **độ bền trước nhiễu tham số**: quét tải và dung lượng egress quanh 4 workload đã đăng ký.

## Cấu hình khoá

- `-mode coalesce`, seed 7 (cố định; seed không ảnh hưởng số liệu).
- `rate-mult ∈ {0.75, 1.0, 1.25}`, `ebytes-mult ∈ {0.5, 1.0, 2.0}` → 9 cấu hình
  × 4 workload = **36 instance**. Mỗi instance so với `fair_queue` cùng cấu hình.
- Policy: `fair_coalesce` (semantic), `quota_gapdrop` (backlog),
  `quota_gapdrop_coalesce` (cả hai). Baseline mạnh: `edf`, `backpressure`, `batchit`,
  `quota_gap`, `quota_gap_coalesce`.

## Tiêu chí

1. **H1** semantic: `X̃ > fair_queue` ở **≥ 33/36** instance, mean delta > 0,02.
2. **H2** backlog-aware: `X̃ > fair_queue` ở **≥ 33/36** instance, mean delta > 0,02.
3. **H3** kết hợp: `X̃ > fair_queue` ở **≥ 33/36** instance, mean delta lớn hơn
   mean delta của H1 và H2.
4. `node_dropped` trung bình không xấu hơn `fair_queue`.
5. `violations = 0`; `COALESCED > 0` với policy có coalesce.

## Quyết định

- Đủ → được claim cả hai trong miền CPU-limited đã đăng ký, kèm nhãn
  "độ bền trên 36 instance nhiễu tham số; seed không tạo biến thiên;
  overload dẫn tới rơi mẫu tại node nằm ngoài miền claim".
- Thiếu → báo đúng số instance thắng, không claim tiêu chí đó.
