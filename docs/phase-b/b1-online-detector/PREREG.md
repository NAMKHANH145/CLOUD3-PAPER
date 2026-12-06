# B1 PREREG — Online detector bật/nhường

**Tách artifact `phase-b/b1-online-detector/`; không sửa Phase A.** Không counter tĩnh đơn giản như Gate15. Không chọn cửa sổ/ngưỡng sau khi thấy kết quả.

## Tín hiệu quan sát (trước khi đo)

Đo ĐỔI tỉ lệ hoàn thành dữ liệu đã lưu khi tăng cấp phát có kiểm soát:
- `before`: trung bình `s_E`, `pending_E`, `committed_E`, `late_Q` trong `k=2` chu kỳ trước probe.
- Probe: tăng `f_E` thêm `δ = +0.05 core` trong `p = 2` chu kỳ, lấy từ lớp có phần dư, không cắt sàn/thời hạn; rồi trả lại. Nếu không có budget dư, không probe.
- `after`: trung bình `s_E`, `pending_E`, `committed_E`, `late_Q` trong `k=2` chu kỳ sau probe.
- `Δs_E = s_E(after) - s_E(before)`, `Δpending_E = pending_E(after) - pending_E(before)`, `Δcommitted_E`, `Δlate_Q`.

## Quyết định (rule 1-2 tham số)

Bật cơ chế lợi nhuận thực tế nếu `Δs_E ≥ τ` và `Δpending_E < 0` và `Δlate_Q ≤ τ_late`. Nhường/chia đều nếu `Δs_E ≤ 0` hoặc `Δlate_Q > τ_late`. Không thêm tham số sau khi đo.
- `τ = 0,01` (đăng ký mới, không lấy từ Phase A).
- `τ_late = 0,10` (đăng ký mới).

## Tiêu chí thắng (trên 3 tập; không tune)

Cùng đầu vào, cùng seed, cùng tập tải. So với bộ phân loại hiện tại (`s_E<0,5 & drops>0`, hiện FAIL `3/11`, `2/32`, `7/16`) và với "luôn chia đều" trên `X̃`. Phải vượt `3/11`, `2/32`, `7/16`, không tăng cảnh báo sai, độ trễ ≤ `2-3` chu kỳ, không sửa seed/ngưỡng sau khi thấy kết quả. Rule 1-2 tham số hoặc `leave-one-trace-out`.
- `T1` 11 bản ghi thật (không tune).
- `T2` 32 cấu hình kiểm tra độc lập (không chọn thông số trên tập này).
- `T3` 16 trường hợp quy mô lớn (nếu dùng bản đăng ký mới sạch B4, ghi riêng; không sửa `rm=8/n` retroactive).

## Kết quả âm giữ

Không có kết quả mới trong phiên này; **Gate15 FAIL `3/11`, `2/32`, `7/16` giữ**. Nếu B1 trượt, claim Phase A hiện tại đứng; không nâng đường bao từ mô tả sang tiên đoán.
