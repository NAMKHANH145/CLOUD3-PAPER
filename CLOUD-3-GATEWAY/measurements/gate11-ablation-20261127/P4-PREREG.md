# P4 — pilot-window trên chính arm coalesced (prereg, 03/12/2026)

## Câu hỏi

Cửa sổ đầu K=8/40 epoch của `fair_coalesce` và `quota_yield_coalesce` có dự đoán được
việc chọn policy nào cho cả run không? Đây là biến thể đúng của P3: pilot đo trên chính
workload coalesced, không mượn `quota`.

## Quy tắc (đóng băng trước khi chạy)

- Chạy prefix K=8 epoch cho cả hai arm, tính `X̃` trên cohort đến trước K.
- Chọn `quota_yield_coalesce` iff `X̃_pilot(yc) > X̃_pilot(fc)`; ngược lại `fair_coalesce`.
- Không tham số, không fit, không đổi K sau khi thấy kết quả.

## Đánh giá

- Trace corpus3 (gate12, 11 trace thật), seed 7; lặp corpus2 nếu có.
- Primary: mean `X̃(rule) − X̃(always fair_coalesce)` > 0.
- Secondary: `rule − always yc`; recall trên các ca `true_delta < 0`.
- Nếu fail: ghi negative, không hạ K hay đổi dấu.