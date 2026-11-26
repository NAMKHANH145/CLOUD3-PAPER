# Đăng ký gate 4: xác nhận đa seed trên workload đã đăng ký — 26/11/2026

Viết **trước** khi chạy 20 seed. Không đổi seed list, ngưỡng hay policy sau khi có kết quả.

## Phạm vi

Đây là **M1 evaluation** (mô phỏng trên workload đã đăng ký §9.29/§9.31), không phải M5.
Trace ESP32 (corpus 1–3) đã chỉ ra ranh giới overload: mẫu rơi tại node làm gap của T
không cứu được bằng CPU. Vì thế claim được phép đưa ra phải gắn với **miền CPU-limited
đã đăng ký**, và phải ghi rõ ranh giới đó vào limitations.

## Cấu hình khoá

- Lệnh: `-mode coalesce` (4 workload `near_budget`, `burst`, `outage`, `sustained_overload`).
- Seed list cố định: **1..20** (mỗi seed một lần, không loại bỏ).
- Baseline: `fair_queue`. Các policy đối chiếu: `edf`, `backpressure`, `batchit`,
  `quota_gap`, `quota_gap_coalesce`; đề xuất: `fair_coalesce`, `quota_gapdrop`,
  `quota_gapdrop_coalesce`.
- Thống kê: `mean ± 1.96·SE` của `X̃` trên 20 seed; so với `fair_queue` **cùng seed**.

## Tiêu chí

1. **H1 semantic**: `mean(X̃(fair_coalesce) − X̃(fair_queue)) > 0` với CI dưới > 0,
   trên **cả 4 workload**.
2. **H2 backlog-aware**: `mean(X̃(quota_gapdrop) − X̃(fair_queue)) > 0` với CI dưới > 0
   trên **cả 4 workload**.
3. **H3 kết hợp**: `mean(X̃(quota_gapdrop_coalesce) − X̃(fair_queue)) > 0` với CI dưới > 0
   trên cả 4 workload, và mean lớn hơn mean của `fair_coalesce` và `quota_gapdrop`.
4. `node_dropped` của các policy đề xuất không lớn hơn `fair_queue` (trung bình).
5. `violations = 0` mọi trường hợp; `COALESCED > 0` với policy có coalesce.

## Quyết định

- 1–5 đúng → được claim **cả backlog-aware và semantic-aware** trong miền CPU-limited
  đã đăng ký, kèm CI và nhãn limitations overload.
- Sai tiêu chí nào → không claim tiêu chí đó, báo số thật.
