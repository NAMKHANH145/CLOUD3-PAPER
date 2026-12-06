# Đường bao có điều kiện đủ — phác thảo và kiểm tra (03/12/2026)

## 1. Mô hình

`X̃ = (s_T+s_E+s_Q)/3`, `s_c = utility_c / V_c^off`. CPU tổng `C` cố định mỗi epoch;
dịch vụ lớp `c` là `x_c` core·s; utility tuyến tính theo mẫu đã phục vụ đến `V_c^off`.

Giả thiết:
- A1: `s_c = min(1, x_c / W_c)` với `W_c` là công cần để phục vụ hết cohort lớp c.
- A2: không có mất mát ngoài CPU (hoặc mất mát là ngoại sinh, không đổi theo `x_c`).
- A3: `W_c`, `V_c^off` cố định trong một epoch.

## 2. Mệnh đề (điều kiện đủ, dạng đơn giản)

Với A1–A3, đạo hàm phải của `X̃` theo CPU cấp cho lớp c là:

```
∂X̃/∂x_c = ρ_c / 3   nếu s_c < 1 và còn backlog,
         = 0          nếu s_c = 1 hoặc backlog = 0,
ρ_c = V_c^off / W_c   (utility trên mỗi core·s)
```

Do `X̃` là tổng các hàm lõm piecewise-linear, phân bổ tối ưu là greedy theo `ρ_c`.
Yield weights `w_k = y_k / V_k^off` là xấp xỉ của `ρ_k`; vì vậy:

**Hệ quả (điều kiện xoay):** chuyển CPU sang T có lợi khi và chỉ khi
`ρ_T^salv > max(ρ_E, ρ_Q)` và T còn backlog cứu được; khi `s_T = 0` do mẫu đã mất tại node,
`ρ_T^salv = 0`, nên xoay sang T không cải thiện `X̃`.

Đây chính là cơ chế của `DropAwareGaps`: guard corner là trường hợp riêng
`ρ_T^salv = 0`.

## 3. Kiểm tra thực nghiệm (xấp xỉ mật độ bằng nhau)

Chưa có `W_c` per-class trong CSV, nên kiểm tra xấp xỉ `ρ_c ≈ 1/W_c` (utility/mẫu bằng
nhau), tức dự đoán theo thứ hạng `s_c`: xoay nếu `s_T < min(s_E, s_Q)`.

Trên **171 instance** (gate10/11/12 + P1, `fair_coalesce` làm probe):

| Rule | mean X̃ | accuracy | bắt ca âm |
|---|---:|---:|---:|
| always ours | **0,574310** | 0,556 | 0/76 |
| D1 guard | 0,575691 | 0,573 | 3/76 |
| `s_T < min(s_E,s_Q)` | 0,559643 | 0,620 | 32/76 |

→ Xấp xỉ “T bị phục vụ tệ nhất” **thua always-ours**. Mệnh đề chưa bị bác bỏ (vì
`ρ_c` chưa được đo), nhưng **proxy thứ hạng `s_c` bị bác bỏ**. Cần `W_c` thật.

## 4. Việc cần làm để biến thành định lý có bằng chứng

1. Thêm `Work` per-class vào `Result.PerClass` (instrumentation nhỏ trong `summarize`).
2. Chạy lại 171 instance, kiểm tra rule `ρ_T^salv > max(ρ_E,ρ_Q)` với `ρ` thật.
3. Nếu đúng: viết proposition + corollary + kiểm trace; đó là đóng góp lý thuyết cho
   TNSM/ToN.
4. Nếu sai: giữ guard corner, ghi rõ mệnh đề chỉ đúng dưới A1–A3 và mất hiệu lực khi
   utility phi tuyến.

## 5. Kết luận tạm

- Đã có phát biểu điều kiện đủ rõ ràng, kiểm chứng được.
- Proxy đơn giản không đủ; chưa được claim định lý.
- Bước tiếp theo là instrumentation `W_c`, không phải thêm hardware.
## 6. Đã đo `W_c` và kiểm lại (03/12, lưới 150)

Đã điền `Work` per-class trong `Result.PerClass`; chạy lại lưới pilot2 150 ô
(escale 4/6/8/10/12 × corpus2/3 × seed 7/11/13/17/19).

| Rule | mean X̃ | accuracy |
|---|---:|---:|
| always `quota_yield_coalesce` | **0,685497** | 0,433 |
| always `fair_coalesce` | 0,676113 | 0,567 |
| `ρ_T > max(ρ_E,ρ_Q)` | 0,666660 | 0,367 |

→ **Điều kiện `ρ` cũng bị bác bỏ** trên dữ liệu thật: nó chọn yc ở 45/85 ca âm và kéo
mean xuống dưới cả hai baseline.

## 7. Vì sao mệnh đề A1–A3 không đủ

- `ρ_T` tính từ `OfferedUtility/Work` bị thổi phồng vì T chỉ tốn rất ít core·s/mẫu;
- mô hình bỏ qua **egress/uplink backpressure**: CPU rảnh cho T nhưng kết quả vẫn kẹt ở
  uplink hoặc trễ deadline, nên `X̃` không tăng;
- deadline làm utility không còn tuyến tính theo mẫu đã phục vụ.

Muốn có định lý, phải mô hình hoá thêm hàng đợi egress và ràng buộc deadline — không
phải chỉnh ngưỡng. Với dữ liệu hiện tại, **guard corner vẫn là tiêu chí duy nhất đứng**.