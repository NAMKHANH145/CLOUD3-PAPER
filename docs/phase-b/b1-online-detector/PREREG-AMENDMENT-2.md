# B1 PREREG — AMENDMENT 2 (scale-valid S1 family, written before running S1)

**Ngày:** 2026-12-03. **Viết trước** khi chạy `-set S1` lần đầu.

## Vì sao cần amendment này

`PREREG.md` đăng ký `δ = +0,05 core` và `τ = 0,01` cho một gateway 4 core.
Ba tập T1/T2/T3 của Phase A chạy `CCpu = 0,03` (mô hình thu nhỏ: `P_opt ≈ 0,024`,
xem `epoch-probe/runs/*-instances.csv`), nên `δ` **lớn hơn toàn bộ ngân sách CPU**
và probe không thể chạy: `probes_run = 0` trên cả 59 instance. Đó là lỗi miền đăng ký,
không phải kết quả của giả thuyết. Kết quả `decline` toàn bộ vì vậy **không** được dùng
để kết luận detector đúng/sai, và **không** thay `3/11`, `2/32`, `7/16`.

`S1` là một họ instance **mới**, tổng hợp, ở đúng thang 4 core, để kiểm tra cơ chế
probe theo đúng `δ`, `τ`, `p`, `k` đã đăng ký. S1 **không phải** T1/T2/T3, **không**
phải bằng chứng phần cứng/field, **không** dùng để tính lại các con số `x/11`, `x/32`,
`x/16`, và không nâng claim đường bao.

## S1 — cấu hình cố định

- `seed = 7`, `nodes = 8`, `CCpu = 4.0`, `RCmd = 0.16`, `CCtl = 0.01` ⇒ `P_opt = 3.83`.
  `δ = 0,05` là 1,3 % `P_opt` — cùng bậc với probe trên Jetson.
- `RatePerNode ∈ {30000, 45000, 60000, 80000}` mẫu/epoch/node (tải T từ ~0,78× đến ~2,1× `P_opt`).
- `EbytesPerEpoch ∈ {2 MiB, 64 MiB}` (2 MiB: E vừa phải; 64 MiB: E vượt uplink 2 MiB/s ⇒ uplink-bound).
- `BurstNodes = 0`, `BNode = 20000`, `WMin = 0.02`, `ELatestFrac = 0.5`, `QueryEvery = 12`,
  `Horizon = 40`, `Drain = 6` (mặc định), `BSample = 100`.
- 8 instance: `s1_r{rate}_e{2|64}`.

## Giữ nguyên

`δ = +0,05 core`, `p = 2`, `k = 2`, `t0 = 10`, `τ = 0,01`, `τ_late = 0,10`, quy tắc quyết định,
định nghĩa tín hiệu, cách chọn lớp nguồn, và định nghĩa độ trễ của `PREREG-AMENDMENT-1.md`.
Không thêm tham số, không chỉnh sau khi thấy số.

## Tiêu chí pilot (đăng ký trước)

1. `accuracy = số instance dự đoán đúng dấu Δ / 8`, với Δ như Amendment 1.
2. Báo `enabled`, `false_pos`, `false_neg`, và `X̃(gated) − X̃(fair)`, `X̃(gated) − X̃(yield)`.
3. **Pilot đạt** nếu `accuracy ≥ 7/8` **và** `X̃(gated) ≥ X̃(fair) − 0,01` trên ít nhất 7/8
   instance. Ngược lại ghi **PILOT FAIL**.
4. Dù đạt hay trượt: không dùng S1 để thay T1/T2/T3, không đổi `τ`, `δ`, không suy ra
   hành vi trên phần cứng thật.

## Điều kiện dừng

Nếu S1 cũng cho `probes_run = 0` hoặc toàn `decline`, ghi nhận và dừng: cơ chế probe
không khả thi trong simulator ở thang đã chọn; B1 vẫn NOT MET và cần `gatewayingest`
trên Jetson với broker/backend sẵn sàng.