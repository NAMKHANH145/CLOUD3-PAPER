# COUPLED-PREREG — xác nhận tiêu chí egress/deadline (03/12/2026)

## Giả thuyết

`H1`: Trong mô hình hai tầng, chuyển sang `quota_yield_coalesce` chỉ có lợi khi egress có
headroom (`U < 1`) và deadline T đủ dài để mẫu đã phục vụ kịp thoát.

## Quy tắc đóng băng trước khi chạy

```
switch = (egress_multiplier >= 1.0) AND (DT >= 8 epochs)
```

- `egress_multiplier` là tỉ lệ dung lượng egress so với byte node đo được (g).
- `DT` là deadline telemetry, mặc định 8 epoch.
- Nếu không thoả: dùng `fair_coalesce`.

## Dữ liệu xác nhận

- ~~Split calibration của corpus2/3~~ — không tồn tại trong dữ liệu (đã kiểm trước khi chạy).
- **Sửa trước khi xem kết quả:** dùng corpus gốc `esp32-trace-20261126`, split `holdout`,
  là dữ liệu chưa dùng để phát triển quy tắc coupled.
- Lưới: g ∈ {0.5, 1.0, 1.5} × DT ∈ {4, 8, 16} × toàn bộ trace holdout.
- Seed 7; trace mode xác định nên seed không tạo biến thiên (đã biết).

## Thống kê

- Metric: mean `X̃` của quy tắc, so với always-fc và always-yc.
- Cluster bootstrap theo trace (6 cụm), 10.000 lần.
- Thành công nếu: mean(rule) > mean(always-fc) **và** mean(rule) > mean(always-yc),
  CI 95% của (rule − always-fc) không chứa 0 ở phía âm.
- Không đổi ngưỡng, không đổi split sau khi xem kết quả.

## Điều kiện dừng

- Nếu PASS: ghi nhận là xác nhận prospective đầu tiên cho tiêu chí coupled.
- Nếu FAIL: giữ guard corner; ghi rõ mô hình chưa đủ; không tuning.