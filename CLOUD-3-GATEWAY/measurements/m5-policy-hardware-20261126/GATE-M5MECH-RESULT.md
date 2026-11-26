# Gate HIL cơ chế — kết quả cuối (sau `GATE-M5MECH-PREREG.md`, 27/11/2026)

Sweep hoàn tất **18/18 lượt hợp lệ** (3 policy × 2 mức `-ccpu` × 3 vòng, 60 s/lượt).
Artifact: `results-m5mech.csv`, `epoch-mech-*.csv`, `stdout/stderr-mech-*.log`, `run-m5mech.log`.
Các artifact vô hiệu nằm trong `void-m5mech-fsync-flag/` (cờ bool chặn parse),
`void-m5mech-snapshot/` (counter Q lệch thời điểm) — **không dùng vào tiêu chí nào**.
Ba đính chính tương ứng nằm trong prereg.

## 1. Kiểm tra định thức metric

18/18 dòng: `xtilde_gw == mean(s_T,s_E,s_Q)` (0 sai), `invalid=0`, `bad_batches=0`,
đủ 3 sensor, `s_Q = q_answered/(q_answered+q_late)`. `TestHILSnapshotInvariants` PASS.

## 2. Kết quả theo cấu hình

`rows` = Δ dòng TimescaleDB (nguồn độc lập), `xtilde_gw` = metric chính.

| Cấu hình | Policy | `xtilde_gw` | `s_T` | `s_E` | `s_Q` | `rows` | late% |
|---|---|---:|---:|---:|---:|---:|---:|
| L (0,016) | fair | 0,8341 | 0,7703 | 0,7704 | 0,9617 | 13.867 | 3,83 |
| L | backlog (xấp xỉ tỷ lệ cầu) | **0,9515** | 0,9503 | 0,9503 | 0,9538 | 13.027 | 4,62 |
| L | yield (realised-yield) | 0,7675 | 0,7680 | 0,7679 | 0,7667 | **19.787** | **23,33** |
| H (0,008) | fair | 0,5418 | 0,3127 | 0,3127 | 1,0000 | 9.547 | 0,00 |
| H | backlog | **0,7903** | 0,6854 | 0,6854 | 1,0000 | **22.613** | 0,00 |
| H | yield | 0,6445 | 0,4667 | 0,4667 | 1,0000 | 14.480 | 0,00 |

Ghép cặp theo vòng:
- H, `yield − fair`: +0,0118 / +0,2052 / +0,0910 → mean **+0,1027**, thắng **3/3**.
- H, `backlog − fair`: +0,2387 / +0,2544 / +0,2523 → mean **+0,2485**, thắng **3/3**.
- L, `yield − fair`: −0,0403 / −0,2674 / +0,1078 → mean **−0,0666**, thắng **1/3**.
- L, `backlog − fair`: +0,0397 / +0,1617 / +0,1505 → mean **+0,1173**, thắng **3/3**.

## 3. Tiêu chí đã đăng ký

| Tiêu chí | Yêu cầu | Kết quả |
|---|---|---|
| M1 — `yield ≥ fair` **và** `yield ≥ backlog` ở L và H | cả 2 cấu hình | **FAIL** — `yield` thua `backlog` ở cả L (0,7675 < 0,9515) và H (0,6445 < 0,7903) |
| M2 — `yield − fair > 0` và `yield − backlog > 0` ở ≥2/3 vòng | mỗi cấu hình | **Một phần** — thắng `fair` 3/3 ở H, 1/3 ở L; thua `backlog` ở cả hai |
| M3 — late ≤ 10% mọi lượt `yield` | 6/6 lượt | **FAIL** — L có late 23,33% (1 lượt 7/10); H đạt 0% |
| M4 — `rows(yield) ≥ 0,9 × rows(fair)` | cả 2 cấu hình | **PASS** — L 19.787 ≥ 12.480; H 14.480 ≥ 8.592 |

## 4. Đọc kết quả trung thực

- Ở **CPU khan** (`ccpu=0,008`), `yield` thắng `fair` ở **3/3 vòng**, mean +0,1027 và không có query trễ —
  đây là bằng chứng phần cứng ủng hộ đóng góp 2 trong đúng miền đã tiên đoán.
- Ở **tải danh nghĩa** (`ccpu=0,016`), `yield` commit **nhiều mẫu nhất** (19.787 so với 13.867 của `fair`)
  nhưng `xtilde_gw` thấp nhất vì 23,33% truy vấn trễ hạn → `s_Q` sụt. Đây là đánh đổi có thật giữa
  thống lượng T/E và độ đúng hạn của Q; không được chọn lượt đẹp để che đi.
- Nhánh `backlog` là **xấp xỉ tỷ lệ cầu**, không phải realised-yield §9.33, nhưng lại có `xtilde_gw` cao nhất
  ở cả hai cấu hình. HIL vì thế **không xác nhận quy tắc realised-yield là tốt nhất trên phần cứng**;
  nó xác nhận quy tắc này vượt `fair` khi CPU khan.
- T/E là ba board thật; Q là tải tổng hợp tại gateway (đọc SQLite có deadline). Không flash firmware.
- Semantic **không** kiểm được trên HIL: firmware phát HISTORY, `coalesce` ở đây là mất dữ liệu.

## 5. Kết luận được phép viết

HIL bổ sung bằng chứng cho **đường bao vận hành** của đóng góp 2: khi CPU là nút thắt, phân bổ theo
lợi nhuận vượt chia đều (3/3 vòng, +0,1027); khi không khan, quy tắc này đánh đổi độ đúng hạn của Q
và thua xấp xỉ tỷ lệ cầu. **Không** được viết "HIL chứng minh realised-yield thắng", "HIL kiểm semantic",
hay "M5 là field evaluation". Mọi kết quả âm ở trên được giữ nguyên.
