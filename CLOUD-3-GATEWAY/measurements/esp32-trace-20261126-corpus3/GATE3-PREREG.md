# Đăng ký gate 3 trước khi chạy holdout — 26/11/2026

Viết **trước** khi chạy policy bất kỳ trên corpus 3. Không sửa sau khi có kết quả.

## Cấu hình khoá (tuned chỉ trên corpus 1 calibration)

- Corpus: thư mục này, 3 trace **mới, chưa từng chạy policy**: `rate1500-int40`,
  `rate400-int150`, `rate800-int300` (beta 100/40/80; tốc độ suy ra 777/194/211 mẫu/s/node).
- Chế độ `-mode trace2`: E traffic suy từ traffic node thật thay vì 2 MiB/epoch cố định.
  Hệ số `escale = 8` (gồm đóng gói lại + metadata ACK) được chọn bằng quét
  `{0.25, 0.5, 1, 2, 4, 8}` **chỉ trên corpus 1 calibration**; `escale ≤ 4` làm hệ thống
  bão hoà hoặc làm `quota_gapdrop_coalesce` thua `fair_coalesce` ở 1/3 trace, `escale = 8`
  cho miền E-dominant CPU-limited mà cả hai cơ chế đều có hiệu.
- `WMin = 0.02`, `nodes = 8`, `CCpu = 0.03`, `RCmd = 0.005`, `CCtl = 0.001`,
  `ELatestFrac = 0.5`, `QueryEvery = 12`, `BNode = 4000`, `dt` dùng **p95** của
  khoảng cách TX đo được (giá trị bảo thủ, đã dùng thống nhất từ corpus 1).
- Seed list cố định: **7, 11, 13, 17, 19**, mỗi seed chạy một lần.
- Chính sách:
  - `quota_gapdrop` = backlog-aware, gap nhân tỷ lệ mẫu còn cứu được bằng CPU.
  - `quota_gapdrop_coalesce` = backlog-aware + semantic-aware (LATEST/coalesce), không lease/sàn hạn.
- Baseline: `fair_queue`; trung gian: `fair_coalesce`, `quota_gap`, `quota_gap_coalesce`.

## Tiêu chí (phải đúng trên mọi trace và mọi seed)

1. **H1 semantic**: `X̃(fair_coalesce) ≥ X̃(fair_queue) + 0.02`.
2. **H2 backlog-aware**: `X̃(quota_gapdrop) ≥ X̃(fair_queue) + 0.02`.
3. **H3 kết hợp**: `X̃(quota_gapdrop_coalesce) ≥ X̃(fair_queue) + 0.02`,
   đồng thời `> X̃(fair_coalesce)` và `> X̃(quota_gapdrop)`.
4. `node_dropped(quota_gapdrop_coalesce) ≤ node_dropped(fair_queue)`.
5. `COALESCED > 0` cho policy có `CoalesceLatest`; `violations = 0`.

## Quyết định

- 1–5 đúng → được claim cả **backlog-aware** và **semantic-aware**, kèm nhãn
  "mô phỏng trace-driven, tham số đo trên 1 ESP32 thật, chế độ E-dominant CPU-limited;
  chưa phải M5 đa node phần cứng". Kết quả corpus 1/2 vẫn giữ trong limitations.
- Có tiêu chí sai → không claim tiêu chí đó; không chỉnh `escale`, `WMin`, seed hay ngưỡng
  trên corpus này. Muốn thử tiếp phải lấy corpus 4 mới và đăng ký gate 4.
