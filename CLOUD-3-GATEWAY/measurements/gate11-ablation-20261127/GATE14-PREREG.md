# Đăng ký gate 14: cận trên (headroom) — 27/11/2026

Viết **trước** khi đọc kết quả. Trả lời: +1,71 pp ngoài mẫu là gần hết headroom hay chỉ 1%.

## Cơ chế khoá

Không implement hindsight oracle đầy đủ (quá đắt). Dùng **best-of-policies per
instance** làm cận trên yếu: với mỗi instance trong tập đã đo, lấy
`X̃_max` trên **toàn bộ policy** có trong CSV, rồi so với policy đang claim.

- Tập dữ liệu: `gate10-n{1200,1600,2400,3200}-e1.csv` (16 instance holdout),
  `gate11-*.csv` (32 instance), `ci36/*.csv` (36 instance calibration).
- Cận trên `U = mean(X̃_max − X̃_yield)` tính riêng từng tập. Không dùng để tune.

## Tiêu chí

1. **O1** — báo `U` và tỉ lệ `Δ/U` (độ lớn phần claim so với headroom còn lại)
   cho cả 3 tập, kèm số policy đạt max.
2. **O2** — ghi nhãn **cận trên yếu**, không được gọi là "oracle" hay "tối ưu".
3. **O3** — không được dùng `U` để chỉnh policy, seed hay ngưỡng.

## Quyết định

Chỉ là ngữ cảnh diễn giải: nếu `Δ/U` nhỏ thì nói rõ phần cải tiến còn nhiều
headroom; nếu lớn thì nói gần tới trần của tập policy đã thử. Không tạo claim mới.
