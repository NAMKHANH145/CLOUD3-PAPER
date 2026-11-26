# Đăng ký gate 15: tiên đoán đường bao vận hành bằng counter — 27/11/2026

Viết **trước** khi tính toán; chỉ đọc CSV đã có, không chạy simulator mới.

## Câu hỏi

Có thể phân loại trước (không biết `X̃` của policy đề xuất) một instance là
**uplink-bound** hay **CPU-bound** bằng counter của `fair_queue`, rồi tiên đoán dấu của
`Δ = X̃(quota_yield_coalesce) − X̃(fair_queue)` không?

## Bộ phân loại khoá (không tune sau khi thấy dấu)

Từ hàng `fair_queue` của cùng instance:

- **uplink-bound** nếu `s_E < 0,5` **và** `node_dropped > 0`.
  (E không cam kết được dù được chia CPU, và có mẫu rơi tại node.)
- **CPU-bound** nếu không thỏa điều kiện trên.

Tiên đoán: `Δ < 0` ở uplink-bound; `Δ > 0` ở CPU-bound. `Δ = 0` tính là hoà, không khớp.

## Tập đánh giá

- `gate12-*.csv`: 11 trace thật (tập chính, nơi có kết quả âm).
- `gate11-*.csv`: 32 instance holdout.
- `gate10-n{1200,1600,2400,3200}-e1.csv`: 16 instance.

Báo riêng từng tập: số instance đúng dự đoán / tổng, và bảng phân loại.

## Tiêu chí

- **P1** — trên Gate 12, độ khớp **≥ 9/11 (≈82 %)**.
- **P2** — trên hợp Gate 11 + Gate 10, độ khớp **≥ 90 %**.
- **P3** — mọi instance phân loại sai được liệt kê kèm counter; không loại bỏ.

## Quyết định

- Đủ → được viết "đường bao vận hành **tiên đoán được** từ counter đo tại chỗ",
  không chỉ là mô tả sau.
- Thiếu → báo độ khớp thật; đường bao vẫn là khung diễn giải nhưng **không** được gọi
  là tiên đoán được. Không đổi ngưỡng `s_E < 0,5` sau khi thấy kết quả.
