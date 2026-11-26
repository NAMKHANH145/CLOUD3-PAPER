# Đăng ký gate 12: ngoại suy trên toàn bộ 11 trace ESP32 thật — 27/11/2026

Viết **trước** khi chạy bất kỳ lượt trace nào. Không tune policy/seed/trace sau khi đo.

## Động lực

Gate 1 chỉ dùng 2 trace; Gate 5/10/11 dùng nhiễu tham số quanh 4 workload tổng hợp.
Repos có 11 trace đo thật từ 3 board (5 + 3 + 3). Đây là phép **ngoại suy thật**,
không phải nhiễu ±25% tổng hợp.

## Cấu hình khoá

- 4 nhánh y hệt Gate 11: `fair_queue`, `fair_coalesce` (semantic-only),
  `quota_yield` (backlog-only), `quota_yield_coalesce` (both).
- `-mode trace` (không dùng `trace2`; tránh hệ số `escale` từng tune trên corpus 1),
  `-nodes 8`, `-seed 7`, `-wmin 0.02`.
- Toàn bộ 11 trace:
  - corpus 1: `-split calibration` (3 trace) + `-split holdout` (2 trace).
  - corpus 2: `-split holdout2` (3 trace).
  - corpus 3: `-split holdout3` (3 trace).
- Mỗi trace chạy đúng một lần; **báo riêng từng trace**, không gộp mất.

## Tiêu chí (đăng ký trước)

1. **T1** — `quota_yield_coalesce` thắng `fair_queue` ở **≥ 9/11** trace.
2. **T2** — `quota_yield` (backlog-only) thắng `fair_queue` ở **≥ 9/11** trace.
3. **T3** — `fair_coalesce` thắng `fair_queue` ở **≥ 9/11** trace.
4. **T4** — báo `both ≥ max(semantic-only, backlog-only)` theo mean trên 11 trace
   **và** số trace `both` là policy tốt nhất. Không kỳ vọng chắc thắng từng trace.

## Báo cáo bắt buộc

- Bảng 11 dòng × 4 policy (X̃ tuyệt đối và Δ so với `fair_queue`).
- Mọi trace thua, `node_dropped`, `COALESCED`, `violations` — giữ nguyên.
- Nếu T1/T2/T3 trượt: ghi nguyên nhân theo trace (ví dụ T bất khả thi do tải
  vượt khả năng), **không** đổi trace hay tham số để đảo.

## Quyết định

- Đủ → được claim cả hai có ngoại suy trên dữ liệu phần cứng thật (trace-driven).
- Thiếu → báo số thật; limitations ghi rõ trace nào thua và tại sao.
