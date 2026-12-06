# Detector D1 cho đường bao — ứng viên, chưa prospective (03/12/2026)

Tài liệu này tách rõ **kết quả hồi cứu** và **prereg cho lần kiểm tra tương lai**.
Không thay `ENVELOPE.md` hay `GATE15-RESULT.md`; Gate 15 vẫn FAIL.

## 1. Quy tắc D1 (đóng băng)

Chạy policy nền `fair_coalesce` (semantic-only) trong cửa sổ probe, đo:

- `s_T` = tỉ lệ job T hoàn thành đúng hạn trong cửa sổ;
- `node_dropped` = số mẫu firmware báo rơi tại node trong cửa sổ.

Quyết định:

```
decline (giữ semantic-only)  iff  s_T == 0  AND  node_dropped > 0
enable  (thêm yield weights)  otherwise
```

Không có tham số tự do, không ngưỡng tune. `s_T == 0` nghĩa là lớp T không có
một job nào kịp hạn; cộng với mẫu rơi tại node, nút thắt nằm ở phía node/uplink,
nên cấp thêm CPU cho T/E không thu hồi được utility.

## 2. Vì sao không dùng `s_E` (quy tắc Gate 15)

Gate 15 dùng `s_E < 0,5 AND node_dropped > 0`. Trên cùng 111 instance:

| Quy tắc | TP | FP | FN | TN | Accuracy |
|---|---:|---:|---:|---:|---:|
| Gate 15 (`s_E`) | 3 | **71** | 0 | 37 | 0,360 |
| **D1 (`s_T`)** | **3** | **0** | **0** | **108** | **1,000** |

`s_E` gần 0,29 trên cả trace thua lẫn nhiều trace thắng, nên nó không phân biệt.
`s_T == 0` chỉ xảy ra ở 27 instance; trong đó 24 instance có `node_dropped == 0`
(an toàn, D1 vẫn enable), 3 instance có rơi tại node và đều là 3 ca thua.

## 3. Hồi cứu

### 3.1 Gate 10/11/12, seed 7 — 111 instance

- TP = 3, FP = 0, FN = 0, TN = 108; accuracy 1,000.
- Tổng lỗ tránh được: `0,04445` X̃; không bỏ mất lãi nào.
- 3 ca âm: `holdout2_trace2-rate1000-int500` (−0,0194),
  `holdout2_trace2-rate2000-int100` (−0,0056), `holdout_trace-rate1000-int250` (−0,0194).
- Script: `envelope-detect.py` (chỉ đọc CSV, không chạy simulator).

### 3.2 Gate 2/3 tái dựng — 30 instance × 5 seed

| Tập | TP | FP | FN | TN | Accuracy |
|---|---:|---:|---:|---:|---:|
| Gate 2 (corpus 2) | 10 | 0 | 0 | 5 | 15/15 |
| Gate 3 (corpus 3) | 0 | 0 | 0 | 15 | 15/15 |

Corpus 2 có 10 ca `yield_coalesce` âm (cùng 3 profile trace, 5 seed); D1 bắt đủ.
Corpus 3 toàn dương; D1 enable đủ.

## 4. Giới hạn — phải đọc trước khi trích

- Đây là **hồi cứu trên dữ liệu đã thấy**, không phải kiểm tra prospective.
- Chỉ có **3 profile trace âm**, tất cả từ corpus 2 và trace `rate1000-int250`.
  Không có ca âm nào trong Gate 10/11/12 numeric-em, nên độ phủ negative rất mỏng.
- `s_T == 0 AND node_dropped > 0` chưa từng xuất hiện như một ca **dương** trong
  dữ liệu quan sát; điều đó không bảo đảm nó không xảy ra.
- Chưa có corpus 4 độc lập. Không được gọi D1 là 'predictive' hay 'validated'.
- **P1 (03/12) đã FAIL prospective**: trên 30 ô `escale 6/10`, D1 decline 0 lần, bỏ 11 ca
  âm; gain so với always-combined = 0. Xem `P1-PREREG.md` / `P1-RESULT.md`.
- **P3 (03/12) FAIL**: pilot đạo hàm `quota_yield − quota` không chuyển sang coalesce;
  rule 0,6012 < ours 0,6036, bỏ 9 ca âm. Xem `P3-RESULT.md`.

## 5. Prereg cho lần kiểm tra prospective (chưa chạy)

- Corpus 4 mới, chưa dùng cho bất kỳ gate nào; tối thiểu 3 trace, trong đó **≥1 trace
  được dự đoán âm** bởi đặc điểm uplink (ví dụ `rate1000-int250` tương tự).
- 5 seed cố định 7/11/13/17/19; quy tắc D1 giữ nguyên, không sửa ngưỡng.
- So sánh với always-enable và always-decline trên cùng instance.
- MET nếu: recall trên ca âm ≥ 2/3; **không** decline oan ca dương nào; accuracy
  cao hơn always-enable; báo CI paired của `X̃(D1) − X̃(always-enable)`.
- Nếu corpus 4 không có ca âm, kết quả là **inconclusive**, không phải PASS.