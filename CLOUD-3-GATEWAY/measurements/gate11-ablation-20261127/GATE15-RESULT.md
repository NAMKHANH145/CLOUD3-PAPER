# Gate 15 — tiên đoán đường bao bằng counter (27/11/2026)

Chạy sau `GATE15-PREREG.md`, **không đổi ngưỡng `s_E<0,5 và node_dropped>0`** sau khi thấy số.
Chỉ đọc CSV có sẵn.

Bộ phân loại lấy từ hàng `fair_queue` của cùng instance, tiên đoán dấu của
`Δ = X̃(quota_yield_coalesce) − X̃(fair_queue)`: uplink-bound → âm, CPU-bound → dương.

| Tập | Độ khớp | P1/P2 |
|---|---:|---|
| Gate 12 (11 trace thật) | **3/11 = 27,3 %** | **P1 FAIL** (cần ≥9/11) |
| Gate 11 (32 instance) | **2/32 = 6,2 %** | P2 FAIL |
| Gate 10 (16 instance) | **7/16 = 43,8 %** | P2 FAIL |

Chi tiết (một số ví dụ phân loại sai):
- Gate 12: `rate400-int150` có `s_E=0,075`, `node_dropped=41.493` → bị gán uplink-bound
  nhưng `Δ=+0,2221`; `rate1000-int25` `s_E=0,075`, `273.734` rơi → `Δ=+0,0409`.
- Gate 11: 30/32 instance bị gán uplink-bound nhưng `Δ` dương (+0,0369…+0,2479).

## Kết luận

**Không được viết "đường bao tiên đoán được từ counter"** với bộ này. `s_E(fair_queue)`
xấp xỉ 0,075 ở hầu hết instance nên ngưỡng 0,5 gán nhầm gần như toàn bộ tập vào
uplink-bound. Đây là thất bại thật của phép phân loại đơn giản, không phải lỗi đo.

Cái được giữ lại là **đường bao mô tả** (descriptive), không phải predictive:
- CPU-bound / mẫu còn cứu được → yield có lợi (Gate 11 8 node +16,94 pp; HIL H +55 % batch).
- Uplink-bound → yield thua nhẹ (Gate 12: 3 trace, −1,9/−1,9/−0,6 pp).
- T vắng / tải rất cao → hoà (n≥2400, `rm=1`).

Muốn biến thành tiên đoán cần counter khác (ví dụ tốc độ tăng `s_E` khi tăng cấp phát)
và **gate mới đăng ký trước**; không được chỉnh ngưỡng ở gate này.
