# Gate 5 — kết quả (chạy sau GATE5-PREREG, commit 6a92935)

20 seed cho `X̃` **giống hệt** (simulator xác định theo workload), nên không báo CI giả.
Thay vào đó chạy 36 instance nhiễu tham số: `rate-mult ∈ {0.75,1,1.25}` ×
`ebytes-mult ∈ {0.5,1,2}` × 4 workload đã đăng ký; mỗi instance so với `fair_queue` cùng cấu hình.

| Policy | Thắng / 36 | mean ΔX̃ | min ΔX̃ | max ΔX̃ | Δdrops TB |
|---|---:|---:|---:|---:|---:|
| `fair_coalesce` (semantic) | **36/36** | +0,0964 | +0,0050 | +0,2348 | 0 |
| `quota_gapdrop` (backlog) | **36/36** | +0,0628 | +0,0083 | +0,1142 | −11719 |
| `quota_gapdrop_coalesce` (cả hai) | **36/36** | +0,1525 | +0,0398 | +0,3962 | −13445 |
| `quota_gap_coalesce` (biến thể cũ) | 36/36 | +0,1584 | +0,0578 | +0,3962 | −15263 |
| `quota_gap` | 36/36 | +0,0717 | +0,0277 | +0,1211 | −13773 |
| `edf` / `backpressure` / `batchit` | 15/36 | −0,0112 | −0,0792 | +0,0477 | −2257 |

## Đánh giá tiêu chí

- **H1 semantic: PASS** (36/36, mean +9,64 pp > 2 pp).
- **H2 backlog-aware: PASS** (36/36, mean +6,28 pp > 2 pp, drops tốt hơn).
- **H3 kết hợp: PASS** (36/36, mean +15,25 pp > H1 và H2; drops tốt hơn).
- Drops, `COALESCED`, `violations`: PASS.

## Kết luận được phép viết

Trong **miền CPU-limited đã đăng ký**, cả hai cơ chế đều vượt `fair_queue` trên
mọi instance nhiễu tham số; kết hợp cho mức cải thiện lớn hơn từng cơ chế đơn lẻ.
Phải kèm các giới hạn đã có bằng chứng:
- seed không tạo biến thiên trong simulator hiện tại → không được gọi là 20 lần lặp độc lập;
- trên trace ESP32 có overload với mẫu rơi tại node (corpus 1–3), backlog-aware thua
  trong một số chế độ; đây là ranh giới của claim, không phải kết quả loại bỏ;
- chưa có M5 trên ≥3 ESP32 thật; 8 node là replay logic;
- `quota_gap_coalesce` có mean cao hơn nhẹ `quota_gapdrop_coalesce` (+15,84 so với +15,25 pp)
  → báo cả hai, không chọn lọc.

## Ranh giới quy mô (1000 node logic)

Chạy `-nodes 1000 -rate-mult 0.008 -ebytes-mult 1` giữ tổng tải tương đương 8 node.
`fair_coalesce` thắng cả 4 workload (+4,5 đến +8,6 pp); `quota_gapdrop` thua 2,61 pp
trên `burst`, và `quota_gapdrop_coalesce` thua 0,14 pp trên `burst`. Vì vậy **không
được claim backlog-aware ở quy mô 1000 node**; claim trong §9.32 chỉ áp dụng cho
miền 8 node đã đăng ký. Artifact: `coalesce-1000nodes.csv`.
