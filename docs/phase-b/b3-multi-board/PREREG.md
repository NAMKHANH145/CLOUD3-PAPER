# B3 PREREG — Nhiều board vật lý, Node/Gateway rõ vai trò

**Tách artifact `phase-b/b3-multi-board/`; không sửa Phase A.** Không coi mô phỏng `1000-3200` là đã có phần cứng. Không sửa `measurements/`, không nâng claim Phase A.

## Vai trò

- `Node` = ESP32 cảm biến (ESP32-S3, ESP32-CAM, ESP32D, hoặc ESP32 thêm); Node phát `telemetry_batch`/`latest`.
- `Gateway` = board chạy Go/SQLite, ví dụ Jetson (nơi đo `c_f/c_m`); Gateway là nơi lập lịch CPU, ghi sổ bền, chuyển tiếp.
- `Backend` = máy chủ nhận xác nhận `committed`; tách riêng.

## Đăng ký trước khi đo

Đăng ký số board Node, số board Gateway, số nút logic, mức tải, thời lượng, tiêu chí thắng, cách xử lý trường hợp thoái hóa, cách xử lý brownout/queue, seed, tập tải. Hiện Phase A chỉ 3 board Node + Gateway; `1000-3200` chỉ mô phỏng hiệu chuẩn. Không đổi ngưỡng cho đẹp. Không claim field eval. Kết quả âm giữ.
