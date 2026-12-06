# CAP50-RESULT — kiểm tra quota 50% trên trace (03/12/2026)

## Thiết kế

Đã thêm `TCap` vào `Quota`: sau `AllocateCPU`, cap lớp T ở `TCap·P_opt` (không phá floor),
phần dư chia E/Q. Policies mới: `quota_cap40/50/60_yield_coalesce`; cờ `-yc-policy`.

**Đây là kiểm tra exploratory, không phải prereg**: một ô corpus3 đã được xem trước khi chạy grid.

Grid: 3 corpus × g ∈ {0.5, 1, 1.5} × DT ∈ {4, 8, 16}; 72 dòng, 8 trace.

## Kết quả

| corpus | g=0.5 | g=1.0 | g=1.5 |
|---|---:|---:|---:|
| corpus2 | −0,0165 | +0,0006 | −0,0193 |
| corpus3 | −0,0224 | **+0,0425** | **+0,0483** |
| original | −0,0384 | −0,0201 | +0,0078 |

- Overall: **−0,00010**; cluster CI [−0,0176; +0,0181].
- Chỉ corpus3 dương mạnh; corpus2 gần 0 ở g=1 rồi âm ở g=1,5; original âm ở g=1.

## Kết luận

**FAIL — không transfer từ synthetic sang trace.** Quota 50% + cổng egress không đủ để
tạo hiệu ứng nhất quán; dấu phụ thuộc corpus và mức egress.

Không tuning tiếp quota 40/60 để tìm ô đẹp; đó sẽ là overfit trên 8 trace.
Điều này xác nhận lại: **guard corner vẫn là quy tắc duy nhất đứng trên trace.**

Cập nhật feasibility: mức C (thuật toán mới xác nhận trace) coi như **không đạt** trong dữ liệu hiện có.