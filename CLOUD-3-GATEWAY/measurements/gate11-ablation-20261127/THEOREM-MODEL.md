# Nhánh theorem: mô hình fluid hai tầng và điều kiện switching

> **03/12/2026 — đã thay bằng chứng minh đầy đủ ở `THEOREM-PROOF.md`.**
> Chỗ này giữ làm bản nháp lịch sử. Hai điểm phải sửa khi đọc:
> (i) `ρ = u/w` chỉ là density khi mục tiêu là tổng utility; với `X̃` density là `1/(wλ)`;
> (ii) C1 `ρ_T` cao nhất là điều kiện cho **T-priority**, không phải cho qmatch.
> `THEOREM-PROOF.md` là bản có thể trích dẫn.

## 1. Định vị trong literature

- **Deadline scheduling as restless bandits** (Yu, Xu, Tong, arXiv:1610.00399): CMDP, Whittle index,
  gap-to-optimality → tiền lệ cho index policy có bảo đảm.
- **When Switching Algorithms Helps** (Antipov & Doerr, arXiv:2604.07473): chỉ ra thiếu guideline
  lý thuyết cho việc *khi nào* switch; ta có thể đóng góp đúng khoảng trống này cho scheduler.
- **Utility accrual / overload scheduling** (ZS-QRAM, TECS 2014): utility-based overload, nhưng
  không có tầng egress và không có điều kiện switch.
- **Fluid leadtime control** (Maglaras & Van Mieghem, EJOR 2005): fluid model biến leadtime thành
  ràng buộc hàng đợi — đúng công cụ cho deadline + egress.

Khoảng trống: chưa có mô hình **CPU + egress + deadline** cho việc chọn giữa fair và utility-aware,
và chưa có điều kiện đủ cho switching có lợi trong setting này.

## 2. Mô hình fluid

Lớp `c ∈ {T,E,Q}`. Arrival rate `λ_c` mẫu/epoch; mỗi mẫu cần `w_c` core·epoch CPU và
`u_c` utility; T cần thêm `b` byte egress. CPU capacity `C`, egress `B` byte/epoch,
deadline `D_c`.

Biến quyết định: `s_c` core·epoch/epoch cấp cho lớp c, `Σ s_c ≤ C`.
Completion rate:

```
y_c = min( s_c / w_c , λ_c ,  cap_c )
cap_T = B / b,   cap_E = cap_Q = ∞
```

Mục tiêu fluid:

```
X = (1/3) Σ u_c · y_c / (λ_c u_c) = (1/3) Σ y_c / λ_c
```

(chuẩn hoá `u_c`; dạng tổng quát giữ `u_c`).

## 3. Mệnh đề 1 (giá trị biên có cap egress)

Với `q_T > 0`, đạo hàm phải của utility T theo CPU là:

```
∂(u_T y_T)/∂s_T = u_T / w_T   nếu  s_T / w_T < min(λ_T, B/b)
                = 0           nếu  s_T / w_T ≥ B/b
```

Tức là CPU vượt cap egress không tạo thêm utility. Đây là lý do cùng một `ρ_T` cao vẫn có thể
cho ΔX ≤ 0 khi egress là nút cổ chai.

## 4. Định lý (fluid-limit)

**Giả thiết:**
- A1: fluid scaling `λ^N = Nλ`, `C^N = NC`, `B^N = NB`, horizon dài;
- A2: arrival deterministic (không burst), `q_T(0)` hữu hạn;
- A3: deadline không ràng buộc hoặc `q_T·b ≤ B·D_T` (egress thoát kịp backlog trong deadline);
- A4: yield weights `∝ y_k / V_k^off` hội tụ về `ρ_k = u_k / w_k` khi backlog đầy.

**Kết luận:**

```
lim_{N→∞} X̃_yield = X*_fluid  ≥  lim X̃_fair = X_fair
```

Đẳng thức xảy ra khi (i) `ρ_T` không phải lớn nhất, hoặc (ii) ràng buộc `s_T/w_T ≤ B/b` bind
và việc dồn CPU cho T lấy mất utility của lớp có `ρ` cao hơn.

**Chứng minh (phác):**
1. `X*_fluid` là nghiệm LP `max Σ u_c y_c` với ràng buộc `y_c ≤ λ_c`, `y_T ≤ B/b`, `Σ w_c y_c ≤ C`.
2. Mọi policy khả thi bị chặn trên bởi LP; greedy theo `u_c/w_c` đạt LP.
3. Yield với weight hội tụ về `ρ_c` là greedy; fair là chia đều CPU, là một điểm khả thi nhưng
   không tối ưu khi thứ tự `ρ` nghiêm ngặt.
4. Fluid limit của X̃ là hàm liên tục của tỉ lệ phục vụ, nên hội tụ.

## 5. Hệ quả (điều kiện switching)

Chuyển sang yield có lợi khi **cả ba**:

```
(C1) ρ_T > max(ρ_E, ρ_Q)
(C2) q_T · b ≤ B · D_T        (egress thoát kịp trong deadline)
(C3) s_T / w_T ≤ B / b         (CPU không vượt cap egress)
```

Khi (C2) hoặc (C3) sai, CPU thêm cho T có giá trị biên 0 → giữ fair.

## 6. Giải thích các thất bại thực nghiệm

- `ρ` criterion thất bại vì `ρ` đo từ `OfferedUtility/Work` không phải `u/w` chuẩn hoá và
  không kiểm (C2)/(C3).
- Coupled `U<1` thất bại vì `U<1` chỉ là (C3) ở mức trung bình, chưa kiểm backlog deadline (C2)
  và chưa kiểm thứ tự `ρ`.
- P1/P2/P3 thất bại vì feature học không encode (C2)/(C3).

Đây là cách đọc tích cực: các thất bại **không bác bỏ** mô hình; chúng chỉ ra ba biến còn thiếu.

## 7. Chương trình mô phỏng để kiểm định định lý

1. **Synthetic fluid LP**: quét `(U=B/(λ_T b), D, burstiness)`, so LP optimum với fair/yield;
   vẽ phase diagram, kiểm biên (C2)/(C3).
2. **Discrete-event finite-sample**: cùng grid, đo khoảng cách finite-sample với fluid limit;
   xác định khi nào định lý xấp xỉ đúng.
3. **Trace validation**: chỉ sau khi (1)-(2) cho biên rõ; dùng corpus2/3 + original holdout.

## 8. Cấu trúc paper nếu nhánh này đứng

- §3 model + Proposition 1.
- §4 Theorem + proof sketch + Corollary (C1)-(C3).
- §5 synthetic phase diagram (dự đoán) + trace experiments (kiểm chứng một phần).
- §6 guard corner như finite-sample fallback.

Đóng góp: **điều kiện đủ cho switching có lợi**, không phải predictor học.