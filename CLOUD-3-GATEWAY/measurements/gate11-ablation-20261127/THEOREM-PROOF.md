# THEOREM-PROOF — fluid-limit envelope (03/12/2026)

Trạng thái: **định lý fluid-limit được chứng minh đầy đủ**; phần finite-sample chỉ là
hệ quả quan sát, không có bound. Tài liệu này thay thế phần “chứng minh phác” trong
`THEOREM-MODEL.md`.

## 1. Phạm vi

Chứng minh dưới đây là cho **fluid limit** `N → ∞`, không phải cho trace hữu hạn.
Đây là điều kiện cần để paper không overclaim: định lý nói đường bao lý tưởng; trace
kiểm tra xem finite-sample lệch bao xa.

## 2. Ký hiệu và giả thiết

Lớp `c ∈ {T,E,Q}`. Mỗi epoch:

- `λ_c`: arrival rate (mẫu/epoch), hữu hạn, dương.
- `w_c`: CPU work/mẫu (core·epoch).
- `u_c`: utility/mẫu.
- `C`: CPU capacity (core·epoch/epoch).
- `B`: egress capacity (byte/epoch); `b`: byte/mẫu của T.
- `cap_T = B/b`; `cap_E = cap_Q = ∞`.
- `s_c ≥ 0`: CPU cấp cho lớp c; `Σ s_c ≤ C`.
- `y_c = min(s_c/w_c, λ_c, cap_c)`: completion rate.

Metric của paper là trung bình tỉ lệ utility:

```
X̃ = (1/3) Σ_c (u_c y_c)/(u_c λ_c) = (1/3) Σ_c y_c/λ_c.
```

Vì `u_c` triệt tiêu, bài toán tương đương cực đại `Σ α_c y_c` với `α_c = 1/λ_c`.
Với mục tiêu tổng utility (không chuẩn hoá), đặt `α_c = u_c`.
Định nghĩa **density**:

```
δ_c = α_c / w_c.
```

Với `X̃`, `δ_c = 1/(w_c λ_c)`: lớp có ít work trên mỗi đơn vị “phần trăm phục vụ”
thì density cao. Đây là chỗ dễ nhầm với `u_c/w_c`; chỉ trùng khi `λ_c` bằng nhau.

**Giả thiết fluid:**

- **A1 (scaling):** `λ^N = Nλ`, `C^N = NC`, `B^N = NB`; horizon `N` epoch.
- **A2 (deterministic):** arrival đều, không burst; backlog ban đầu hữu hạn.
- **A3 (deadline):** `q_T · b ≤ B · D_T`; egress thoát kịp backlog trong deadline.
- **A4 (weights):** policy yield có trọng số hội tụ về `δ_c` khi backlog đầy.
- **A5 (đủ tải):** các lớp được phục vụ đến `λ_c` hoặc cap trước khi CPU cạn, trừ khi
  nói rõ.

## 3. Bài toán LP

```
(P)  max  Σ_c α_c y_c
     s.t. 0 ≤ y_c ≤ λ_c,   y_T ≤ B/b,   Σ_c w_c y_c ≤ C.
```

Gọi `X*` là giá trị tối ưu. Mọi policy khả thi sinh ra `y` thuộc miền của (P), nên
`X(π) ≤ X*`.

### Bổ đề 1 (greedy theo density là tối ưu)

Sắp các lớp theo `δ_(1) ≥ δ_(2) ≥ δ_(3)`. Nghiệm greedy: duyệt theo thứ tự, đặt
`y_c = min(λ_c, cap_c, CPU_còn_lại / w_c)`. Khi đó `Σ α_c y_c = X*`.

**Chứng minh.** Lấy một nghiệm tối ưu `y`. Giả sử tồn tại `c` đứng trước `d`
(`δ_c > δ_d`) với `y_c < min(λ_c, cap_c)` và `y_d > 0`. Chuyển một lượng CPU nhỏ
`ε > 0` từ `d` sang `c`:

```
y_c' = y_c + ε / w_c,   y_d' = y_d − ε / w_d.
```

Với `ε` đủ nhỏ, các ràng buộc box vẫn thoả. Thay đổi mục tiêu:

```
Δ = α_c (ε/w_c) − α_d (ε/w_d) = ε (δ_c − δ_d) > 0,
```

mâu thuẫn với tính tối ưu. Lặp lại phép đổi chỗ đến khi không còn cặp như vậy;
nghiệm thu được là greedy. Nếu `δ` bằng nhau, mọi cách chia trong nhóm đó cho cùng
giá trị, nên greedy vẫn đạt `X*`. ∎

### Bổ đề 2 (fair là khả thi)

Policy fair chia `s_c = C/3`. Khi đó

```
y_c^f = min(C/(3 w_c), λ_c, cap_c)
```

thoả mọi ràng buộc của (P). Do đó `X_fair ≤ X*`.

## 4. Định lý 1 (fluid envelope)

**Định lý.** Dưới A1–A4, policy greedy theo `δ` đạt `X*`; mọi policy có phân bổ
CPU hội tụ về greedy cũng đạt `lim X_N = X*`. Vì fair khả thi,

```
X* ≥ X_fair.
```

Đẳng thức xảy ra **khi và chỉ khi** phân bổ fair là một nghiệm tối ưu của (P).

**Chứng minh.** Bổ đề 1 cho `X*`; Bổ đề 2 cho cận dưới. Nếu fair tối ưu thì
`X_fair = X*`; nếu không, tồn tại cặp `δ_c > δ_d` với fair cấp CPU cho `d` trong khi
`c` chưa đạt cap, và phép đổi chỗ ở Bổ đề 1 làm tăng mục tiêu, nên `X_fair < X*`.
Tính liên tục của `X` theo `y` và A4 cho hội tụ. ∎

**Hệ quả equality (đủ, không cần):**

- E1: mọi `δ_c` bằng nhau và fair không vượt cap/λ nào;
- E2: fair đã trùng một nghiệm greedy (ví dụ mọi lớp đạt `λ_c` hoặc cap).

Không được phát biểu “cap egress bind thì equality”: nếu T bị cap và fair cấp thừa
cho T, greedy nghiêm ngặt tốt hơn.

## 5. Mệnh đề 1 (giá trị biên)

Với `g_c(s) = α_c min(s/w_c, λ_c, cap_c)`,

```
∂g_c/∂s = α_c/w_c   nếu s/w_c < min(λ_c, cap_c),
        = 0        nếu s/w_c ≥ min(λ_c, cap_c).
```

Với T, ngưỡng là `min(λ_T, B/b)`. CPU vượt ngưỡng này không tạo completion.
Đây là cơ chế của C3 và của qmatch.

## 6. Hệ quả 1 (T-priority)

Giả sử:

- **P1:** `δ_T > max(δ_E, δ_Q)`;
- **P2:** `q_T b ≤ B D_T` (C2);
- **P3:** `s_T/w_T ≤ B/b` (C3);
- **P0:** tại fair, `s_T^f/w_T < min(λ_T, B/b)` và có lớp `d` với `δ_d < δ_T`, `s_d^f > 0`.

Khi đó chuyển CPU từ `d` sang T làm tăng `X`; yield đạt `X*` và `X_yield > X_fair`.

**Chứng minh.** P0 cho phép chọn `ε` nhỏ; P1 cho `δ_T − δ_d > 0`; P2 bảo đảm
completion T không bị trễ deadline; P3 bảo đảm không vượt cap egress. Áp dụng phép
đổi chỗ của Bổ đề 1. ∎

**Lưu ý quan trọng:** với `X̃`, `δ_T = 1/(w_T λ_T)`. Nếu `λ_T` lớn, T thường có
density **thấp**, không cao. Vì vậy C1 cũ (`ρ_T = u_T/w_T` cao nhất) **không** suy ra
P1 cho metric `X̃`; paper phải dùng đúng density `1/(wλ)`, hoặc nói rõ đang xét
mục tiêu tổng utility.

## 7. Mệnh đề 2 (qmatch — pacing theo egress)

LP ở §3 không có hàng đợi egress, nên nó không thấy một cơ chế quan trọng:
nếu policy đẩy T vào egress nhanh hơn `B/b`, backlog `q_T` tăng, delay xấp xỉ
`q_T b/B`, và các mẫu T đến muộn có thể trễ deadline dù tổng số completion bằng nhau.

Giả sử:

- **QP1:** `q_T(0) b ≤ B D_T` (C2 ban đầu);
- **QP2:** fair cấp cho T nhiều hơn `B/b` (over-production), tức `s_T^f > w_T B/b`;
- **QP3:** fair không có cơ chế chặn queue, nên phần over-production tạo backlog thêm.

Đặt `s_T^q = w_T min(λ_T, B/b)`. Khi đó:

1. **Pacing:** qmatch không tạo thêm backlog egress; completion T trong deadline
   không giảm so với fair, và có thể tăng vì bớt trễ.
2. **Reallocation:** CPU lấy từ phần over-production chuyển cho E/Q; nếu E/Q còn
   headroom, completion E/Q tăng. Nếu thêm `δ_T ≤ min(δ_E,δ_Q)` (điều kiện density),
   việc chuyển này còn tăng `X`.

**Chứng minh (phác).** Phần trên `B/b` không thể hoàn thành thêm (Mệnh đề 1) nhưng
vẫn vào queue, làm tăng delay; cắt nó không mất completion, chỉ giảm backlog.
QP1 bảo đảm backlog còn lại vẫn thoát trong `D_T`. Phần CPU dư chuyển cho E/Q;
nếu E/Q chưa bão hoà, completion tăng. Điều kiện density chỉ cần cho bước reallocation,
không cần cho bước pacing. ∎

**Trường hợp bổ sung (fair dưới cap T, E/Q bão hoà).** Nếu
`s_T^f < w_T min(λ_T, B/b)` và `s_E^f/w_E ≥ λ_E`, `s_Q^f/w_Q ≥ λ_Q`, thì tăng T lên cap
lấy CPU từ phần E/Q đã vượt `λ` (marginal value 0) và tăng completion T; `X` tăng.
Đây là trường hợp `U=0,75…1,0` trong synthetic: fair cấp T dưới cap nhưng E/Q đã bão hoà,
nên qmatch vừa tăng T vừa không mất E/Q.

**Điều kiện đảo:** nếu fair đã đúng cap và E/Q cũng bão hoà, qmatch không cải thiện.
Nếu fair dưới cap **và** E/Q cũng chưa bão hoà, qmatch tăng T (density thấp) bằng CPU
lấy từ E/Q (density cao), nên có thể giảm `X`. Đây là lý do qmatch không phải policy
vạn năng: nó chỉ tốt khi một phía đã dư và phía kia còn thiếu.

**Liên hệ synthetic:** tại `U<1`, fair cấp T `C/3=1,333` trong khi `B/b=1`; qmatch cắt
về 1, giảm backlog egress và trễ deadline. Đây là lợi ích **pacing**, không phải LP
thuần. Tại `U≥1`, `B/b≥2`, fair không over-produce; qmatch tăng T vì E/Q đã bão hoà,
và lợi ích là reallocation. Hai cơ chế khác nhau, cùng một công thức.

## 8. Finite-sample

Định nghĩa gap `G_N = X* − X̃_N`. Không có bound trong tài liệu này. Các nguồn gap:

1. A2: burst làm `q_T` vượt `B D_T` dù trung bình thoả C2.
2. A3: deadline hữu hạn, egress queue/ack trễ.
3. A4: trọng số yield ước lượng từ backlog hữu hạn, chưa hội tụ về `δ`.
4. A1: horizon ngắn, transient đầu kỳ.

Không được gọi `G_N = O(1/√N)` khi chưa chứng minh. Trong paper, `G_N` là **quan sát**,
không phải định lý.

## 9. Cái gì trace bác bỏ, cái gì không

- Trace bác bỏ: một policy cụ thể (q50/qmatch/T-priority) thắng trên 8 trace.
- Trace **không** bác bỏ Theorem 1: các trace vi phạm A2/A3/A4 (burst, deadline,
  weight chưa hội tụ).
- Trace bác bỏ việc dùng `ρ_T = u_T/w_T` làm C1 cho `X̃`; phải dùng `1/(w_T λ_T)`.

## 10. Việc còn lại

1. Kiểm tra numeric: LP optimum vs greedy trên grid synthetic (đã có).
2. Viết proof vào §3–§4 của paper, kèm bảng ký hiệu.
3. Không thêm giả thiết nào để “cứu” trace; ghi rõ giới hạn fluid.

## Phụ lục A — kiểm tra số với synthetic

Tham số `synth_coupled.py`: `C=4`, `λ=(2,1,1)`, `w=1`, `α=(1/2,1,1)`,
`B=U·λ_T·b`. LP greedy cho:

| U | `cap_T` | `y*` | `X*` LP | fair (sim) | qmatch (sim) |
|---:|---:|---|---:|---:|---:|
| 0,50 | 1,0 | (1; 1; 1) | 0,8333 | 0,6661 | **0,8318** |
| 0,75 | 1,5 | (1,5; 1; 1) | 0,9167 | 0,7093 | **0,8617** |
| 1,00 | 2,0 | (2; 1; 1) | 1,0000 | 0,9073 | **0,9448** |
| 1,25 | 2,0 | (2; 1; 1) | 1,0000 | 0,9149 | **0,9448** |

qmatch bám LP sát hơn fair ở mọi U; khoảng cách còn lại là finite-sample
(deadline, burst, egress queue), không phải sai số của định lý.
