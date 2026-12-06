# Synthetic validation của mô hình coupled (03/12/2026)

Simulator: `synth_coupled.py` — 3 lớp, CPU capacity C=4, egress B=U·λ_T·b,
λ=(2,1,1), w=(1,1,1), u=(1.2,1.0,1.0), deadline D, H=300, 5 seed.
Đây là **mô hình tối giản để kiểm cơ chế**, không phải trace CLOUD-3.

## Kết quả

| U | D=4 | D=8 | D=16 |
|---:|---:|---:|---:|
| 0,50 | −0,0625 | −0,0311 | −0,0191 |
| 0,75 | −0,0979 | −0,0461 | −0,0196 |
| 1,00 | −0,1305 | −0,0389 | **+0,0155** |
| 1,25 | +0,0035 | +0,0335 | +0,0426 |
| 1,50 | +0,0065 | +0,0330 | +0,0419 |
| 2,00 | +0,0061 | +0,0327 | +0,0417 |

`Δ = X_yield − X_fair`.

## Đọc kết quả

1. **C3 được xác nhận:** với `U ≤ 0,75`, yield luôn âm; CPU vượt cap egress không tạo utility.
2. **C2 được xác nhận:** tại `U=1`, dấu phụ thuộc deadline — D=4 âm mạnh (−0,1305),
   D=16 dương (+0,0155). Egress đủ nhanh nhưng backlog chưa thoát kịp deadline thì yield vẫn hại.
3. **Vùng dương:** `U ≥ 1,25` cho Δ dương ở mọi D, lớn nhất +0,0426 tại D=16.
4. Biên chuyển nằm quanh `U≈1` và dịch theo D, đúng dạng mệnh đề.

## Liên hệ với trace

- Trace cho thấy `g=1` vẫn âm ở corpus gốc: mô hình giải thích do backlog/burstiness làm
  điều kiện C2 (`q_T·b ≤ B·D`) không thoả, dù `U=1`.
- Vì vậy `U<1` là điều kiện **cần**, không đủ; cần thêm C2 và C1.

## Hạn chế

- Mô hình tối giản, yield policy là weighted backlog, không phải `YieldWeights` của CLOUD-3.
- Chưa có burstiness, heterogeneous work, hay nhiều node.
- Đây là kiểm chứng cơ chế, không phải bằng chứng trace; không dùng để nâng claim trace.

## Việc tiếp

- Thêm burstiness và `w_c` khác nhau để xem biên C2 lệch bao nhiêu.
- Chạy cùng grid với `quota_yield_coalesce` thật trong schedsim (synthetic config), so sánh.
- Nếu khớp: dùng hình này làm Hình phase diagram của paper, kèm trace là validation một phần.
## 5. Burstiness làm biên dịch lên

T arrivals on/off 5 epoch (trung bình giữ nguyên):

| U | D=4 | D=8 | D=16 |
|---:|---:|---:|---:|
| 0,75 | −0,1450 | −0,0315 | −0,0143 |
| 1,00 | −0,0509 | −0,0685 | −0,0029 |
| 1,25 | +0,0236 | +0,0337 | +0,0405 |
| 1,50 | +0,0311 | +0,0332 | +0,0381 |

Với burst, `U=1` vẫn âm ngay cả D=16; vùng dương bắt đầu từ `U=1,25`. Đúng C2:
backlog đỉnh `q_T·b` vượt `B·D`, nên CPU thêm cho T không kịp thành completion.

## 6. C1 và vai trò của quota

- **Weighted yield** (chia CPU theo `backlog·u`): luôn cải thiện fair trong test,
  `+0,0259…+0,0447`; càng lợi khi `u_T` thấp, vì nó bớt CPU cho T — đây là reallocation
  theo density, không phải ưu tiên T.
- **Strict T-priority**: `X` sụp còn 0,4931 so với fair 0,9257, bất kể `u_T`.
  Starvation của E/Q; đây là lý do `quota_yield` phải có quota, không phải priority tuyệt đối.

→ C1 (`ρ_T` cao nhất) là điều kiện cho policy **thiên vị T**; policy weighted tổng quát
  chỉ cần đúng thứ tự density. Paper phải nói rõ đang xét policy nào.

## 7. Ứng viên thuật toán: quota 50% + cổng egress

Thay vì priority tuyệt đối, cấp T **đúng 50% CPU** khi backlog, phần còn lại chia E/Q.

Không burst:

| U | fair | q50 | q50−fair |
|---:|---:|---:|---:|
| 0,75 | 0,7093/0,7053/0,7172 | 0,6438/0,6700/0,7015 | −0,065…−0,016 |
| 1,00 | 0,9073/0,9160/0,9239 | 0,9448/0,9634/0,9701 | **+0,037…+0,046** |
| ≥1,25 | ~0,925 | ~0,960 | **+0,035…+0,043** |

Burst:

| U | fair | q50 | q50−fair |
|---:|---:|---:|---:|
| 0,75 | 0,7862/0,6942/0,7134 | 0,6696/0,6763/0,7070 | −0,117…−0,006 |
| 1,00 | 0,8900/0,9250/0,9286 | 0,9307/0,9678/0,9785 | **+0,041…+0,050** |
| ≥1,25 | ~0,93 | ~0,97 | **+0,035…+0,043** |

**Gated q50** (q50 nếu `U ≥ 1`, fair nếu `U < 1`):

- không burst: **0,8703** vs fair 0,8449 → **+0,0254**;
- burst: **0,8735** vs fair 0,8499 → **+0,0236**.

Quota 70% sụp (0,51–0,71) do E/Q starvation → quota phải ~50%, không phải càng cao càng tốt.

Đây là ứng viên cho `quota_yield_coalesce`: quota 50% + điều kiện egress, không phải priority.
