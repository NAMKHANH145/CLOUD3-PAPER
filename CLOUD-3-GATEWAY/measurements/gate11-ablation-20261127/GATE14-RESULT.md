# Gate 14 — cận trên yếu / headroom (27/11/2026)

Chạy sau `GATE14-PREREG.md` (23:33:55), chỉ đọc CSV đã có, không sửa policy.
Cận trên = `max(X̃)` trên **mọi policy trong CSV** của cùng instance, trừ đi
`X̃(quota_yield_coalesce)`. Đây là **best-of-policies per instance**, không phải
hindsight oracle — không được gọi là tối ưu.

| Tập | n | mean Δ vs `fair_queue` | cận trên U | Δ/U | policy đạt max hay gặp |
|---|---:|---:|---:|---:|---|
| `ci36/` (in-sample) | 36 | +0,2020 | +0,0141 | 14,29 | `quota_yield_coalesce` 27/36 |
| Gate 10 holdout em=1 | 16 | +0,0862 | +0,0266 | **3,24** | `fixed_priority` 5, `fair_coalesce` 4, `quota_coalesce` 4 |
| Gate 11 holdout | 32 | +0,1376 | +0,0306 | **4,50** | `fixed_priority` 10, `quota_yield_coalesce` 9, `quota_yield` 4 |

## Đọc kết quả

- Trên holdout (nơi con số thật là +1,71 pp so với semantic-only), phần cải tiến
  `quota_yield_coalesce` so với `fair_queue` chiếm ~3,2–4,5 lần khoảng cách tới policy
  tốt nhất trong tập đã thử — tức là **đã dùng phần lớn headroom của tập policy này**,
  không phải "chỉ 1%".
- Tuy nhiên cận trên này là yếu: nó chỉ biết tới các policy đã chạy, không phải
  giới hạn lý thuyết của bài toán. Không được kết luận "gần tối ưu".
- Trên 5/16 instance Gate 10, `fixed_priority` (baseline cũ) vẫn đứng đầu — nhắc lại
  rằng không có dominance strict. Giữ nguyên.

Không dùng U để tune policy/seed/ngưỡng (`O3`).
