# B1 PREREG — AMENDMENT 3 (source selection, written before the S1 realloc run)

**Ngày:** 2026-12-03. **Viết sau khi thấy `probes_run = 0` nhưng trước khi chạy
`-set S1 -source realloc` lần đầu.** Không đổi `δ`, `p`, `k`, `t0`, `τ`, `τ_late`,
tín hiệu, quy tắc quyết định, hay tập S1.

## Vấn đề phát hiện được (không phải kết quả giả thuyết)

Định nghĩa nguồn budget ở Amendment 1 là **quota chưa dùng của epoch trước**
(`surplus_k = F_k − work_k/T_epoch`). Đo trên 67 instance (T1 11, T2 32, T3 16, S1 8)
cho `probes_run = 0` **tất cả**. Lý do: trong chế độ tranh chấp CPU — chế độ duy nhất
cần detector — mọi lớp dùng gần hết quota, nên không lớp nào có `≥ 0,05 core` nhàn rỗi.
Probe 'chỉ lấy phần dư' vì vậy **không bao giờ chạy được đúng lúc cần**. Đây là lỗi
định nghĩa của prereg, không phải bằng chứng detector sai.

## Sửa duy nhất: nguồn budget là tái cấp phát có biên

Thay vì chờ quota nhàn rỗi, lấy `δ` từ lớp đang giữ quota lớn nhất, theo thứ tự cố định:

1. Nếu `F_T ≥ δ`: lấy từ T (`src = T`).
2. Ngược lại nếu `F_Q ≥ δ`: lấy từ Q (`src = Q`).
3. Ngược lại: không probe.

`F_k = dec.Quota[k]` (core). Không lấy từ C (reservation bảo vệ), không sửa `TotalCap`,
không sửa `X/Enqueue/ServeQ`, không hạ quota dưới 0. `Δlate_Q` vẫn là cổng chặn: nếu
lấy từ Q làm Q trễ quá `τ_late`, quyết định là `decline`.

## Phạm vi chạy

- Chỉ **S1** (Amendment 2). T1/T2/T3 vẫn bất khả thi vì `δ = 0,05 > P_opt ≈ 0,024`;
  không chạy lại để tránh trình bày một kết quả `decline` vô nghĩa như bằng chứng.
- Tiêu chí pilot giữ nguyên Amendment 2 mục 3. Nếu S1 vẫn `probes_run = 0` hoặc toàn
  `decline`, ghi PILOT FAIL và dừng; không thêm amendment sửa tiếp.
- Kết quả S1 **không** thay `3/11`, `2/32`, `7/16`, không dùng cho claim đường bao,
  không phải hardware/field evidence.
## Đính chính sau khi chạy (2026-12-03)

Phần 'Đo trên 67 instance ... `probes_run = 0` tất cả' ở trên là **sai**: đúng là
`0/59` trên T1/T2/T3, nhưng S1 **có** probe chạy (`2/2` epoch, cả khi nguồn là `surplus`
lẫn `realloc`), vì T không dùng hết quota ở S1. Vì vậy lý do thay `surplus → realloc`
không đứng vững; thay đổi này không làm đổi kết quả S1 (vẫn `enable = 0/8`).
Nguyên nhân `decline` thật sự trên S1 là `Δpending_E > 0` (xem `RESULT.md`, D2), không
phải thiếu nguồn budget. Giữ nguyên `realloc` trong `run.sh` để tái lập, nhưng không
dùng nó làm bằng chứng cho bất kỳ kết luận nào.