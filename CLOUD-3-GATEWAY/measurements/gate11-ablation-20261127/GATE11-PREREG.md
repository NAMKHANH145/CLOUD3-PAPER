# Đăng ký gate 11: tách đóng góp backlog-only khỏi semantic-only — 27/11/2026

Viết **trước** khi chạy bất kỳ lượt nào của gate này. Không đổi policy/seed/lưới sau khi đo.

## Vấn đề cần trả lời

Gate 5/10 báo số của `quota_yield_coalesce` (yield + LATEST coalesce). Trong toàn repo
chưa có policy `YieldWeights` **không** `CoalesceLatest`, nên chưa tách được bao nhiêu
phần của +20,20 pp đến từ phân bổ và bao nhiêu từ ngữ nghĩa. Ngoài ra `Quota.Name()`
trước đây gọi nhầm policy đó là `fair_queue` — đã sửa trong cùng đợt này.

## Policy khoá (4 nhánh, cùng `NoLease+NoFloors`)

| Nhánh | Policy | Vai trò |
|---|---|---|
| baseline | `fair_queue` | đối chứng |
| semantic-only | `fair_coalesce` | đóng góp A |
| backlog-only | `quota_yield` | đóng góp B (`YieldWeights`, **không** coalesce) |
| both | `quota_yield_coalesce` | A+B |

## Holdout (chưa từng chạy bộ 4 nhánh này cùng lúc)

- Khối 8 node (ô tham số **mới**, khác lưới calibration `{0,75,1,1,25}×{0,5,1,2}`):
  `nodes=8`, `rate-mult ∈ {0,85, 1,15}`, `ebytes-mult ∈ {0,75, 1,5}` → 2×2×4 = **16 instance**.
- Khối quy mô: `nodes ∈ {1000, 1600}`, `rate-mult ∈ {0,006, 0,01}`, `ebytes-mult=1`
  → 2×2×4 = **16 instance**. (1000/1600 đã xuất hiện ở gate khác, nhưng tổ hợp
  `rm` và bộ 4 nhánh này thì chưa; nhãn **holdout cho bộ policy này**, không phải
  mốc node mới.)
- Seed 7 cố định; `-mode coalesce`; 4 workload đăng ký. Tổng **32 instance**.

## Tiêu chí (đăng ký trước)

1. **A1** — `both` thắng `fair_queue` ở **≥ 30/32** instance.
2. **A2** — mean ΔX̃ của `both` **≥ max** mean của `semantic-only` và `backlog-only`,
   ở **cả hai khối** (8 node và 1000/1600 node).
3. **A3** — báo phần tách `Δboth − (Δsem + Δback)` kèm CI 95% ghép cặp; **không**
   giả định cộng tuyệt đối (hai cơ chế có thể chồng lấn), không tune để làm phần tách đẹp.
4. **A4** — `backlog-only` thắng `fair_queue` ở **≥ 28/32** instance.

## Báo cáo bắt buộc

- Bảng 32 dòng với 4 policy; mean/min/max, CI 95% t-based trên Δ so với `fair_queue`.
- `COALESCED` của `backlog-only` phải bằng **0** (kiểm tra bằng `TestYieldAblationGate`).
- Mọi instance thua, mọi violations, `node_dropped` — giữ nguyên, không loại bỏ.
- `em` thấp (`0,5`) **không** đưa vào gate này; giữ nguyên là limitation đã có CI từ Gate 10.

## Quyết định

- Đủ 1–4 → được claim: **mỗi đóng góp có hiệu ứng riêng đo được**, và phần kết hợp
  không kém hơn từng phần; kèm phần tách A3.
- Thiếu → báo đúng tiêu chí trượt, không chỉnh cơ chế/seed/lưới. Gate 11 thất bại
  được ghi như hồ sơ trung thực, không xoá.
