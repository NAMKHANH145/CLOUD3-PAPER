# P2 — thuật toán xoay portfolio, kiểm tra chuyển synthetic → trace (03/12/2026)

**Viết trước khi chạy.** Câu hỏi: dùng probe `fair_coalesce` (s_T,s_E,s_Q,node_dropped,
completed,pending,rate) để chọn 1 trong 4 hành động `{fixed_priority, quota_yield_coalesce,
fair_coalesce, quota_hybrid_drop_coalesce}` có tăng `X̃` so với luôn dùng thuật toán của ta
trên workload trace chưa thấy không?

## Dữ liệu và chia

- Train: toàn bộ gate10 + gate11 (100 instance, synthetic).
- Test: gate12 + P1 (23 instance, trace). Không dùng test để chọn cây.
- Nhãn: hành động có `X̃` cao nhất trong 4 (hoà → thứ tự cố định như trên).

## Mô hình (đóng băng)

- CART phân loại, depth ≤ 2, min_samples_leaf = 5, tiêu chí Gini.
- Feature: `s_T, s_E, s_Q, node_dropped, completed, pending, rate` từ arm `fair_coalesce`.
- Không tune sau khi thấy test. Không dùng `X̃` của hành động nào làm feature.

## Endpoint

1. Primary: `mean X̃(P2) − mean X̃(always quota_yield_coalesce)` trên test > 0,
   CI paired bootstrap 10k không chứa 0.
2. Secondary: P2 ≥ max(always fixed_priority, always fair_coalesce) trên test.
3. Báo: accuracy chọn hành động tối ưu, oracle gap, confusion.

## Diễn giải

- Nếu primary không đạt: P2 FAIL; portfolio switch không có bằng chứng.
- Nếu đạt nhưng chỉ hơn nhờ fixed_priority: ghi rõ, không gọi là 'thuật toán của ta'.
- Không sửa split/model sau khi thấy kết quả.