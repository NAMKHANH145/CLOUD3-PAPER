# Đường bao vận hành của backlog-aware — dữ liệu và phân loại (27/11/2026)

Không chạy simulator mới. Chỉ đọc CSV đã có. Đây là khung **mô tả**, không phải tiên đoán
(Gate 15 thử tiên đoán bằng counter và thất bại — xem `GATE15-RESULT.md`).

## Ba chế độ (đặt tên từ dữ liệu)

| Chế độ | Dấu hiệu đo tại chỗ | Kết quả đo được |
|---|---|---|
| CPU-bound, mẫu rơi còn cứu được | tăng cấp phát cho T/E làm `X̃` tăng | Gate 11 8-node backlog-only **+16,94 pp**; HIL `ccpu=0,008` ~+55 % batch (số cuối trong `GATE-M5MECH-RESULT.md`) |
| Uplink-bound | `s_T` thấp **và** `s_E` không tăng dù được cấp CPU | Gate 12: −1,9 / −1,9 / −0,6 pp trên `rate1000-int250`, `rate1000-int500`, `rate2000-int100` |
| T vắng / tải rất cao | không có job T hoặc `s_T≈1` | n≥2400, `rm=1`: hoà, không claim thắng |

Cơ chế: khi nút thắt không phải CPU, lấy CPU từ lớp đó không thu hồi utility, đồng thời
làm lớp còn headroom bị đói. Đây là dạng đo được của giả định `DropAwareGaps`
(gap × phần cứu được) từ §6.4 — nối cơ chế cũ với kết quả mới.

## Confusion matrix của phép tiên đoán (Gate 15 — FAIL)

Bộ khoá: `s_E(fair_queue)<0,5 và node_dropped>0` → dự đoán uplink-bound (dấu âm).

| Tập | Dự đoán đúng | Tổng |
|---|---:|---:|
| Gate 12 (trace thật) | 3 | 11 |
| Gate 11 | 2 | 32 |
| Gate 10 | 7 | 16 |

`ngưỡng không đổi sau khi thấy số`. Kết luận: cần counter khác (ví dụ **độ tăng của `s_E`
khi tăng cấp phát**) và gate mới đăng ký trước mới được gọi là predictive.

**Cập nhật 03/12:** ứng viên D1 dùng `s_T == 0 AND node_dropped > 0` tách đúng 3/3 ca âm
và 0/108 ca dương trên 111 instance hồi cứu; Gate 15 vẫn FAIL. Chưa prospective — xem
`ENVELOPE-DETECTOR.md` mục 4–5.

## Dữ liệu cho hình envelope

`envelope-figure.csv` — 59 dòng, cột:
`source, instance, em_or_trace, delta_semantic, delta_backlog, delta_both`.

- Trục x: `em_or_trace` (dung lượng uplink tương đối; `trace` = profile đo thật).
- Trục y: ba đường Δ so với `fair_queue`.
- Tô vùng `delta_backlog < 0` — đó là biên uplink-bound.

Nguồn: Gate 11 (32), Gate 10 (16), Gate 12 (11). Không có số mới.

## Hai điều cấm khi viết

- Cộng `+7,2 + 16,9 = +19,6`: interaction = **−4,56 pp** (8 node) / **−4,90 pp**
  (1000/1600), 14/16 âm.
- "both thắng ở quy mô lớn": ở 1000/1600 `both − backlog = +0,35 pp`,
  CI [−0,75,+1,44], 7/16 → không có ý nghĩa.
## 5. Mức claim chốt (03/12/2026)

- Đường bao: **mô tả + biên cơ chế** (`DropAwareGaps`), không phải bộ tiên đoán.
- Guard D1 (`s_T==0 & node_dropped>0`): hồi cứu 3/3 ca âm, 0/108 dương oan; S1 guard
  **+0,00192 X̃**, n=123, p=0,041, CI [+0,00000,+0,00440] — bảo hiểm đuôi, không phải
  tăng trung bình.
- P1 FAIL (0/11 ca âm, gain 0), P2 FAIL (+0,0000, accuracy 0,435), P3 FAIL (0,6012 < 0,6036):
  fine-switch và portfolio switch **không có bằng chứng**.
- 3 board: data path 24/24, không có per-policy `X̃`; chỉ `pub_us` 2209/4590/4207 µs.
- Chi tiết: `P1-RESULT.md`, `P2-RESULT.md`, `P3-RESULT.md`, `CALIBRATION-GAP.md`.
- P4 pilot 8 epoch: n=6 `+0,0255`; mở rộng n=150 còn `+0,0038`, CI [−0,0005;0,0081] →
  chưa đủ; lý thuyết ở `THEORY-ENVELOPE.md`, cần đo `W_c` per-class.
