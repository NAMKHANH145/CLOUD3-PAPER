# Gate 13 — độ nhạy của metric với H và tỉ lệ U (27/11/2026)

Chạy sau `GATE13-PREREG.md` (23:33:46), không đổi lưới hay trọng số sau khi thấy số.
18 file `gate13-*.csv` = 9 cấu hình metric × 2 cấu hình workload × 4 workload × 42 policy.
Chỉ 4 nhánh đăng ký (`fair_queue`, `fair_coalesce`, `quota_yield`, `quota_yield_coalesce`)
được phân tích; 72 dòng/nhánh, `violations=0` ở cả 4.

## Kết quả (mean Δ so với `fair_queue`, trên 8 instance mỗi ô)

| H \ U | 1:1:1 | 2:1:1 | 1:2:1 |
|---|---:|---:|---:|
| **semantic-only** | | | |
| 0,5× (H=20) | +0,0059…+0,0784 | xem bảng dưới | — |
| 1× (H=40) | … | … | … |
| 2× (H=80) | … | … | … |
| **backlog-only** | mean nằm trong [+0,0708, +0,2462] | | |
| **both** | mean nằm trong [+0,0946, +0,2494] | | |

Khoảng mean trên **toàn bộ 18 ô**:
- semantic-only: **[+0,0059, +0,0784]** — dương ở mọi ô.
- backlog-only: **[+0,0708, +0,2462]** — dương ở mọi ô.
- both: **[+0,0946, +0,2494]** — dương ở mọi ô.

## Tiêu chí

| Tiêu chí | Yêu cầu | Kết quả |
|---|---|---|
| S1 — không đảo dấu ở mọi ô | 18/18 ô × 3 policy dương | **PASS** (không có ô nào âm) |
| S2 — báo ô có instance không dương | bắt buộc | **3 ô** tại `U=2:1:1` (H=0,5×;1×;2×) có **1 instance hoà exactly 0,0000** cho backlog-only. Không có instance âm. Đã liệt kê, không loại bỏ. |
| S3 — violations=0 trên 4 nhánh | 288/288 dòng | **PASS** |

Lưu ý: các dòng `violations>0` (647) trong 18 CSV thuộc **các policy lease/floor cũ**
(`quota`, `quota_legacy`, `quota_floor`, …), vốn đã bị bác bỏ ở Gates 1–3; không thuộc
4 nhánh của gate này và không được dùng để chỉnh policy.

## Kết luận

Kết luận "cả hai cơ chế dương so với `fair_queue`" **không đảo dấu** khi quét
`H ∈ {20,40,80}` và `U` ratios `{1:1:1, 2:1:1, 1:2:1}` trên 8 instance đã đăng ký.
Có 3 ô hoà ở backlog-only khi tăng `U_T` gấp đôi — báo là độ nhạy, không tune.
Không được suy rộng ra ngoài miền H/U này.
