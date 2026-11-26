# Đăng ký gate 13: độ nhạy của metric với H và tỉ lệ U — 27/11/2026

Viết **trước** khi chạy. Mục tiêu: kiểm tra kết luận có đảo dấu khi đổi horizon `H`
và trọng số utility `U_T:U_E:U_Q` — không chọn cấu hình đẹp.

## Cấu hình khoá

- 4 nhánh y hệt Gate 11, `-mode coalesce`, `-seed 7`, 8 node.
- Lưới **đã chọn trước**: 8 instance đại diện = 4 workload đăng ký × 2 cấu hình
  tham số (`rm=1, em=1` và `rm=1.25, em=2`).
- Hoán vị (3×3 = 9 cấu hình metric, áp dụng cho **cùng 8 instance**):
  - `H ∈ {0.5×, 1×, 2×}` của giá trị mặc định 40 → {20, 40, 80}.
  - `U_T:U_E:U_Q ∈ {1:1:1, 2:1:1, 1:2:1}` (giữ `U_T=1` mặc định; đổi `UHistory`/
    `UQuery` theo tỉ lệ; `UQuery=400` ở mức 1:1:1).

## Tiêu chí (đăng ký trước)

1. **S1** — dấu của `Δ(yield−fair_queue)`, `Δ(semantic−fair_queue)` và
   `Δ(both−fair_queue)` **không đảo** ở bất kỳ 9 cấu hình metric × 8 instance nào.
2. **S2** — báo min/max độ lớn của mỗi Δ trên 9 cấu hình; nếu có dấu âm ở một ô,
   liệt kê rõ ô đó, không loại bỏ.
3. **S3** — `violations = 0` mọi ô.

## Quyết định

- Đủ → được viết "kết luận không phụ thuộc vào lựa chọn H và tỉ lệ U trong miền đã quét".
- Thiếu → ghi số ô đảo dấu và limitations; **không** chọn lại trọng số để làm đẹp.
