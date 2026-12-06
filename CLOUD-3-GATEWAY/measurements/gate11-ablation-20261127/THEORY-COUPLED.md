# Mô hình ghép CPU–egress–deadline (bản phát triển, 03/12/2026)

## 1. Mô hình

Hai tầng: CPU cấp `x_c` core·s cho lớp c; egress có dung lượng `B` byte/epoch.
Lớp T sinh `b` byte/mẫu, tốc độ đến `λ_T` mẫu/epoch, nên tải egress:

```
U = λ_T · b / B
```

Mẫu T chỉ được tính utility nếu được CPU phục vụ **và** egress đẩy xong trước deadline `D`.
Gọi `π_T` là xác suất điều đó. Giá trị biên của CPU cho T:

```
ρ_T^salv = (U_T / c_T) · π_T
```

với `c_T` là core·s/mẫu. Xấp xỉ biến thiên:

```
ΔX̃ ≈ (1/3)[ ρ_T^salv·Δx_T − ρ_E·Δx_E − ρ_Q·Δx_Q ]
```

## 2. Mệnh đề (dạng coupled)

- Nếu `U < 1` và backlog egress `q_T·b < B·D`, thì `π_T ≈ 1`: tăng CPU cho T tăng completion,
  nên xoay sang yield có thể dương.
- Nếu `U ≥ 1` và `q_T` lớn, `π_T ≈ B·D/(λ_T·b·D + q_T·b)` không phụ thuộc `x_T`;
  `∂π_T/∂x_T ≈ 0`, CPU thêm cho T không tăng utility nhưng lấy CPU của E/Q,
  nên `ΔX̃ ≤ 0`.

Đây là điều kiện **có thể đo**: cần biết `U`, không cần học từ feature.

## 3. Thí nghiệm có kiểm soát (egress sweep)

Cố định `escale=6`, corpus2/3 holdout, seed 7 (seed không đổi kết quả — xem §4),
nhân dung lượng egress `g ∈ {0.25, 0.5, 0.75, 1, 1.5, 2}`:

| g (egress) | Δ = yc−fc | positive |
|---:|---:|---:|
| 0,25 | −0,00278 | 1/6 |
| 0,50 | −0,00427 | 3/6 |
| 0,75 | −0,01286 | 2/6 |
| 1,00 | +0,00086 | 1/6 |
| 1,50 | +0,02313 | 3/6 |
| 2,00 | +0,02272 | 3/6 |

Quy tắc `yc nếu g ≥ 1`: **0,739069**, so với always-yc 0,735751 và always-fc 0,731285
(+0,0033 / +0,0078). Xu hướng đúng với mệnh đề: egress chật → yield âm; egress rộng → dương.

## 4. Hiệu chỉnh phương pháp: pseudo-replication

Lưới 150 dòng chỉ có **30 cụm độc lập** `(instance, escale)`; 5 seed cho kết quả giống hệt
trong từng cụm (đã kiểm: `within-cluster identical = True`). Vì vậy CI theo 150 dòng là
quá hẹp. Cluster bootstrap 30 cụm cho pilot:

```
mean +0,003758, CI [−0,005571, +0,013821]
```

→ pilot **không significant**; không được dùng CI cũ.

## 5. Trạng thái và việc tiếp

- Đã có mệnh đề coupled và thí nghiệm kiểm soát đầu tiên ủng hộ nó.
- n=6/level còn nhỏ; cần lặp độc lập (trace mới hoặc egress level × deadline) trước khi claim.
- Bước tiếp: quét thêm deadline `D` và `B` trên cùng trace, dựng phase diagram (U, D) →
  vùng xoay có lãi; prereg ngưỡng `U<1` trước khi chạy xác nhận.
- Nếu tái lập: đây là định lý + criterion cho TNSM/ToN; nếu không: giữ guard.