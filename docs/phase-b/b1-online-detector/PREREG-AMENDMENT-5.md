# B1-R3 PREREG — AMENDMENT 5 (trial length p=4; written before the p=4 run)

**Ngày:** 2026-12-03. Viết sau khi B1-R2 FAIL nhưng **trước** khi chạy `-p 4`.
Đây là **B1-R3**, không phải B1; B1 và B1-R2 giữ nguyên kết quả.

## Vì sao đổi p (lý do thiết kế, không phải để chỉnh cho đạt)

B1-R2 đọc quyết định ngay khi probe 2 epoch vừa kết thúc (cuối epoch 11). Nhưng cơ chế
yield có `AckDelay = 1` và coalescing, nên hiệu ứng lên `s_E` **chưa settle** trong 2 epoch:
trên 3 trace thua, `Δs_E` của 2 epoch đầu vẫn dương (+0,052…+0,055) rồi mới đảo dấu khi
cơ chế chạy tiếp. Prereg gốc đã có cửa sổ `k=2` sau probe; R2 bỏ cửa sổ đó nên đo sai thời điểm.

R3 chạy đúng cấu trúc thời gian gốc nhưng kéo trial đến hết thời gian settle:

- before `[8,9]`, trial `[10..13]` (`p = 4`), quyết định cuối epoch 13, áp dụng từ 14.
- Độ trễ 4 epoch kể từ lúc bắt đầu trial (vượt '2–3 epoch' của prereg gốc — ghi rõ là
  thiết kế mới, không sửa prereg cũ).
- Quy tắc, tín hiệu, `τ_late = 0,10`, policy thử, tập, seed: **giữ nguyên R2**.
- Trial cost 4 epoch được tính vào `X̃(gated)`; nếu decline, quay lại fair từ epoch 14.

## Tiêu chí MET (giữ nguyên R2)

1. T1: 3/3 âm bị decline, ≥ 7/8 dương được enable (≥10/11), và accuracy > 8/11 và > 3/11.
2. T2 ≥ 31/32 enabled; T3 ≥ 15/16 enabled.
3. Không instance nào `X̃(gated) < X̃(fair) − 0,005`; trung bình `X̃(gated) − X̃(fair) > 0`.

Ngược lại: **B1-R3 FAIL**, không sửa tiếp trong cùng ngày; dừng và ghi nhận.

## Giới hạn

M1 simulator; không thay `3/11, 2/32, 7/16`; nếu MET chỉ ghi 'B1-R3 MET (M1 sim)'.