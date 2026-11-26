# Đăng ký gate 2 trước khi chạy holdout — 26/11/2026

Viết **trước** khi chạy bất kỳ policy nào trên corpus 2. Không sửa sau khi có kết quả.

## Động lực (từ phân tích corpus 1, không phải từ kết quả corpus 2)

Trên trace uplink chậm/tải nặng của corpus 1, `NodeDropped` lớn làm `s_T ≈ 0`. Gap weight
`w_T = 1 − s_T = 1` vì thế tiếp tục cấp CPU cho T dù phần thiếu hụt đó **không thể bù bằng CPU**
(mẫu đã rơi tại node). Cơ chế mới `DropAwareGaps` nhân `w_T` với tỷ lệ mẫu còn có thể cứu
được bằng CPU: `1 − NodeDropped/OfferedSamples`.

## Cấu hình khoá

- Corpus: thư mục này (`esp32-trace-summary.csv`), **3 trace mới chưa từng chạy policy**:
  `rate1000-int25`, `rate1000-int500`, `rate2000-int100`.
- Policy đề xuất:
  - `quota_gapdrop` = backlog-aware, gap có hiệu chỉnh theo mẫu không cứu được.
  - `quota_gapdrop_coalesce` = backlog-aware + semantic-aware (LATEST/coalesce), không lease/sàn hạn.
- `WMin = 0.02` (đã khoá từ quét trên corpus 1 calibration), `nodes=8`,
  `CCpu=0.03`, `RCmd=0.005`, `CCtl=0.001`, `ELatestFrac=0.5`,
  `EbytesPerEpoch=2<<20`, `QueryEvery=12`, `BNode=4000`.
- Seed list cố định: **7, 11, 13, 17, 19**, mỗi seed chạy một lần.
- Baseline: `fair_queue`; trung gian: `fair_coalesce`, `quota_gap`, `quota_gap_coalesce`.

## Tiêu chí (phải đúng trên mọi trace và mọi seed)

1. **H1 semantic**: `X̃(fair_coalesce) ≥ X̃(fair_queue) + 0.02`.
2. **H2 backlog-aware (cơ chế mới)**: `X̃(quota_gapdrop) ≥ X̃(fair_queue) + 0.02`.
3. **H3 kết hợp**: `X̃(quota_gapdrop_coalesce) ≥ X̃(fair_queue) + 0.02`,
   đồng thời `> X̃(fair_coalesce)` và `> X̃(quota_gapdrop)`.
4. `node_dropped(quota_gapdrop_coalesce) ≤ node_dropped(fair_queue)`.
5. `COALESCED > 0` với mọi policy có `CoalesceLatest`; không gộp vào `LOST`.
6. `violations = 0` cho mọi policy/trường hợp.

## Quyết định

- 1–6 đúng → được phép claim cả **backlog-aware** và **semantic-aware** (kèm nhãn
  "mô phỏng trace-driven trên tham số đo từ 1 ESP32 thật, chưa phải M5 đa node phần cứng").
- Có tiêu chí sai → không claim tiêu chí đó; ghi vào limitations; **không chỉnh** policy,
  `WMin`, seed hay ngưỡng trên corpus này. Muốn thử tiếp phải lấy corpus 3 mới và đăng ký gate 3.
