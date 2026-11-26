# Đăng ký gate trước khi chạy holdout — 26/11/2026

Ghi **trước** khi chạy bất kỳ đánh giá policy nào trên tập holdout. Không được sửa sau khi thấy kết quả.

## Dữ liệu và cấu hình khoá

- Corpus: `esp32-trace-20261126/esp32-trace-summary.csv`.
- Calibration (đã dùng để kiểm tra độ nhạy `WMin`): `rate100-int100`, `rate200-int50`, `rate500-int100`.
  Kết quả quét `WMin ∈ {0.005, 0.01, 0.02, 0.05, 0.10, 0.20}`: `WMin ≤ 0.05` cho `X̃` giống hệt;
  `WMin ≥ 0.10` làm giảm win. **Chọn `WMin = 0.02`** (mặc định, nằm trong vùng phẳng tối ưu).
- Holdout (chưa từng chạy policy): `trace-baseline-txt.txt`, `trace-rate1000-int250.txt`.
- Cấu hình cố định: `-nodes 8`, CPU-limited `CCpu=0.03`, `RCmd=0.005`, `CCtl=0.001`,
  E-dominant `ELatestFrac=0.5`, `EbytesPerEpoch=2<<20`, `QueryEvery=12`, `BNode=4000`.
- Seed list cố định: **7, 11, 13, 17, 19**. Mỗi seed chạy đúng một lần.
- Baseline đối chiếu: `fair_queue`; biến thể trung gian: `fair_coalesce`, `quota_gap`.
- Chính sách đề xuất: `quota_gap_coalesce` = backlog-aware (`GapWeights`) + semantic-aware (`CoalesceLatest`), không lease/sàn hạn.

## Tiêu chí (tất cả phải đúng trên **mọi** holdout trace và **mọi** seed)

1. **H1 — semantic-aware**: `X̃(fair_coalesce) ≥ X̃(fair_queue) + 0.02`.
2. **H2 — backlog-aware**: `X̃(quota_gap) ≥ X̃(fair_queue) + 0.02`.
3. **H3 — kết hợp**: `X̃(quota_gap_coalesce) ≥ X̃(fair_queue) + 0.02`,
   đồng thời `> X̃(fair_coalesce)` và `> X̃(quota_gap)`.
4. `node_dropped(quota_gap_coalesce) ≤ node_dropped(fair_queue)`.
5. `COALESCED > 0` cho mọi policy có `CoalesceLatest`; không gộp vào `LOST`.
6. `violations = 0` cho mọi policy và mọi trường hợp.

## Quyết định

- Nếu 1–6 đều đúng: được phép viết claim **backlog-aware + semantic-aware** kèm số đo holdout,
  ghi rõ "mô phỏng trace-driven, 1 node thật, chưa phải M5 đa node phần cứng".
- Nếu tiêu chí nào sai: **không viết claim đó**; báo sai và giữ kết quả tiêu cực vào limitations.
- Không được đổi seed, workload, `WMin`, hay ngưỡng sau khi đã chạy holdout.
