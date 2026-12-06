# B1-R2 PREREG — AMENDMENT 4 (trial-probe detector; written before the trial run)

**Ngày:** 2026-12-03. **Viết trước** khi chạy `-rule trial` trên bất kỳ tập nào.
Đây là **B1-R2**, một detector kế nhiệm; **không phải** B1. B1 giữ nguyên NOT MET.

## Vì sao B1 không thể met bằng cách sửa tham số

`RESULT.md` mục 3: (D1) `δ = 0,05` > `P_opt = 0,024` trên T1/T2/T3 nên probe không tồn tại;
(D2) cổng `Δpending < 0` bất khả thi khi backlog đang tăng; (D3) mốc `3/11, 2/32, 7/16`
thấp hơn luôn-enable (8/11, 32/32, 16/16) nên không đo được kỹ năng. Sửa `τ`/`δ` sau khi
thấy số sẽ là tuning ngược — không làm.

## Thiết kế B1-R2: probe chính cơ chế, không probe một thành phần

Thay vì bơm `δ` core vào E rồi suy ra, **chạy thử chính sách yield trong `p = 2` epoch**
rồi so với 2 epoch trước đó; nếu E không mất thông lượng và Q không trễ thêm thì giữ,
ngược lại quay về fair. Đây là thử nghiệm nhân quả có biên, không dùng counter tĩnh.

- Policy thử: `Quota{YieldWeights, CoalesceLatest, NoLease, NoFloors}` — đúng policy
  `quota_yield_coalesce` của Phase A (không thêm `WorkConserving`).
- `t0 = 10`, `p = 2` (epoch 10–11), `k = 2` (before = 8–9), quyết định đọc cuối epoch 11,
  áp dụng từ epoch 12. Độ trễ = 2 epoch kể từ lúc bắt đầu probe.
- Tín hiệu: `Δs_E = mean(s_E[10:11]) − mean(s_E[8:9])`, `Δcommitted_E` tương tự,
  `Δlate_Q` theo tỉ lệ job Q kết thúc trễ.
- Quyết định: `enable ⟺ Δs_E ≥ 0 && Δcommitted_E ≥ 0 && Δlate_Q ≤ 0,10`.
- Nếu decline: epoch 12 quay lại fair; chi phí 2 epoch thử **được tính** vào `X̃(gated)`.

Không đổi `τ_late = 0,10`, `t0`, `p`, `k`; không thêm tham số; không dùng số của lần chạy
này để sửa quy tắc.

## Tập và tiêu chí (đăng ký trước)

Chạy đúng T1 (11 trace), T2 (32), T3 (16) như `RESULT.md` mục 2.1, cùng seed/config.

**B1-R2 MET** khi đồng thời:

1. T1: cả **3/3** instance âm bị decline, **≥ 7/8** instance dương được enable (≥ 10/11 đúng),
   và accuracy T1 **cao hơn cả** luôn-enable (8/11) lẫn luôn-decline (3/11).
2. T2: **≥ 31/32** enabled (mọi nhãn T2 đều dương).
3. T3: **≥ 15/16** enabled.
4. Không instance nào có `X̃(gated) < X̃(fair) − 0,005`; trung bình `X̃(gated) − X̃(fair) > 0`.

Ngược lại: **B1-R2 FAIL**. Báo kèm luôn-enable, luôn-decline, và `X̃(gated) − X̃(yield)`.

## Giới hạn claim

- Chỉ M1 simulator, không phải hardware/field, không thay `3/11, 2/32, 7/16`.
- Nếu MET: ghi 'B1-R2 MET (M1 sim)', không ghi 'B1 MET', không nâng claim đường bao
  thành dự báo; phần paper vẫn là mô tả cho đến khi có HIL.
- Nếu FAIL: giữ nguyên và ghi rõ; không sửa ngưỡng để chạy lại.