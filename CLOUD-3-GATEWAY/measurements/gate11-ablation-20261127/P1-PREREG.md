# P1 — kiểm tra prospective cho D1 trên ô tham số chưa dùng (03/12/2026)

**Viết trước khi chạy P1.** Đây không phải corpus trace mới; là các ô `escale`
chưa từng được dùng cho D1. Nhãn kết quả phải ghi rõ: prospective trên ô sim,
không phải field/corpus4.

## Câu hỏi

Trên các ô `escale` mới, quy tắc D1 (đóng băng: `decline iff s_T==0 AND node_dropped>0`,
đo trên arm `fair_coalesce`) có chọn đúng khi nào thêm yield weights vào semantic arm
hay không?

## Lưới chạy

- Trace: corpus2 `holdout2` (3 trace) + corpus3 `holdout3` (3 trace).
- `escale ∈ {6, 10}` — chưa dùng ở Gate 2/3 (8) hay Gate 12 (1).
- `nodes=8`, `seed ∈ {7,11,13,17,19}`, cấu hình còn lại như prereg Gate 3.
- Mỗi ô chạy `fair_queue`, `fair_coalesce`, `quota_yield_coalesce`.

## Quy tắc (đóng băng)

```
decline  iff s_T == 0 AND node_dropped > 0   (đo trên fair_coalesce)
enable   otherwise
```

Policy của D1: `fair_coalesce` khi decline, `quota_yield_coalesce` khi enable.

## Endpoint và tiêu chí

1. Primary: trung bình `X̃(D1) − X̃(always combined)` trên toàn bộ ô.
   MET nếu > 0 và CI paired (bootstrap 10k) không chứa 0.
2. Secondary: `X̃(D1) − X̃(always semantic)` > 0.
3. Accuracy của dự đoán `yield_coalesce > fair_coalesce` (bỏ qua tie).
4. Báo riêng: số ca âm bị bắt / tổng ca âm; số ca dương bị decline oan.

## Diễn giải

- Nếu 1–3 đạt: D1 có bằng chứng prospective trên ô sim; vẫn **không** được gọi là
  field validation hay corpus4.
- Nếu primary âm: D1 FAIL prospective; giữ nguyên kết quả, không sửa ngưỡng.
- Nếu không có ca âm: inconclusive, không phải PASS.