# MATCH-RESULT — quota theo định lý (03/12/2026)

## Cơ chế

Thay vì quota cứng 50%, cấp T đúng lượng CPU khớp cap egress:

```
U = B / (λ_T · b)
limit_T = min(1, U) · demand_T        (sau floor, trước chia E/Q)
```

Đây là hệ quả trực tiếp của Proposition 1: CPU vượt cap egress có giá trị biên 0.
Thêm `TMatchK` để thử safety factor `min(1, K·U)` cho burst.

## Synthetic

| U | fair | q50 | qmatch |
|---:|---:|---:|---:|
| 0,50 | 0,6661 | 0,6361 | **0,8318** |
| 0,75 | 0,7093 | 0,6438 | **0,8617** |
| 1,00 | 0,9073 | 0,9448 | 0,9448 |
| ≥1,25 | ~0,925 | ~0,960 | ~0,960 |

- U<1: **+0,16…+0,17** so fair; q50 chỉ −0,02…−0,07.
- U≥1: bằng q50.
- Burst: cùng dạng, +0,15…+0,18 ở U<1.

Đây là xác nhận mạnh nhất của mô hình: quota đúng theo egress cap, không phải 50%.

## Trace

- Overall: **+0,00133**, cluster CI [−0,01245; +0,01492].
- corpus2: −0,00398; corpus3: **+0,01197**; original: −0,00665.
- Theo g: 0,5 → −0,00154; 1,0 → **+0,00528**; 1,5 → +0,00025.
- `TMatchK` 1,5 và 2,0 cho kết quả **giống hệt** k=1 → cap không phải nút cổ chai còn lại.

## Kết luận

**FAIL trên trace, PASS trên synthetic.** Không phải quota sai; mà finite-sample egress backlog
và burst (C2) chưa được mô hình hoá. Tăng quota không đổi kết quả là bằng chứng cap không bind.

Không tuning tiếp. Guard corner vẫn là quy tắc duy nhất đứng trên trace.

Paper: dùng qmatch làm **hình synthetic của định lý**; trace chỉ envelope + guard.