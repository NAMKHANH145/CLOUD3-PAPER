# Gate M5 — kết quả cuối (sau `M5-PREREG.md`, 26–27/11/2026)

Sweep 2 hoàn tất **24/24 lượt hợp lệ** (4 policy × 2 cấu hình × 3 vòng, mỗi lượt 60 s).
Artifact: `results.csv`, `epoch-*.csv`, `stdout/stderr-*.log`, `run-m5-resume.log`.
Sweep 1 (49 file) nằm trong `void-sweep1-echo-defect/`, **vô hiệu hoàn toàn**.

## 1. W1 — đường dẫn dữ liệu: PASS

`analyze-m5.py results.csv` → **24/24 dòng thỏa**: `rows == 40 × distinct(message_id)`,
`bad_batches = 0`, đủ 3 sensor `esp32cam-01`/`esp32d-01`/`esp32s3-01`, `invalid = 0`.

Ba phát hiện phụ đã đo được trong quá trình sửa testbed (giữ lại, không xoá):
- Không chạy gateway thì backend **+0 dòng / 20 s** → gateway là đường duy nhất.
- Firmware dùng **một `message_id` cho cả boot** → batch thô bị backend coi là duplicate;
  gateway viết lại id thành `orig[:24] + first_sequence`, không cần flash lại board.
- Gateway egress lên chính topic nó subscribe → nuốt echo, egress lại; đã sửa bằng
  `ownPublished`. `committed` chỉ tăng khi `DELETE` xoá ≥1 dòng (`RowsAffected > 0`).
- Cửa sổ đo chờ 10 s sau khi process thoát để ACK đuôi commit (Đính chính 2); §8 prereg
  còn `CC=0.004` đã sửa thành `0.008` (Đính chính 3) — script luôn dùng `0.008`.

## 2. W2 — backlog-aware (xấp xỉ demand-proportional) vs fair

Metric chính: `committed_samples_backend` = Δ dòng TimescaleDB, nguồn độc lập với counter gateway.

| Cấu hình | Policy | mean | median | min–max | `committed` TB | `cpu/batch` |
|---|---|---:|---:|---:|---:|---:|
| L (0,016) | fair | 28.706,7 | 28.920 | 27.720–29.480 | 588,0 | 0,000462 |
| L | **backlog** | **29.506,7** | 30.000 | 27.840–30.680 | 632,0 | **0,000438** |
| H (0,008) | fair | 14.586,7 | 14.600 | 14.440–14.720 | 285,7 | 0,000611 |
| H | **backlog** | **22.586,7** | 22.600 | 22.560–22.600 | 412,3 | **0,000528** |

Ghép cặp theo vòng (`backlog − fair`):
- L: −1.640 / +1.760 / +2.280 → mean **+800,0**, thắng **2/3**.
- H: +8.000 / +7.840 / +8.160 → mean **+8.000,0**, thắng **3/3**.

**W2 PASS ở cả hai cấu hình** (mean ≥ fair và thắng ≥2/3 vòng). `pending_end` ở H cao
(fair 371,0; backlog 155,7) → tranh chấp 2 lớp được thiết lập như đã khoá.

**Đây là trọng số tỷ lệ cầu đo được, không phải quy tắc realised-yield §9.33.**
Không được trích W2 làm bằng chứng xác nhận đóng góp B trên phần cứng.

## 3. W3 — kiểm tra tính hợp lệ của semantic trên HISTORY

Dự đoán trước: `semantic`/`both` commit **ít mẫu hơn** `fair` vì coalesce HISTORY là mất dữ liệu.

| Cấu hình | Policy | mean mẫu commit | `coalesced` | so với fair |
|---|---|---:|---:|---:|
| L | semantic | 11.973,3 | 1.351 | −16.733,3 (0/3 thắng) |
| L | both | 11.106,7 | 1.533 | −17.600,0 (0/3) |
| H | semantic | 12.053,3 | 1.343 | −2.533,3 (0/3) |
| H | both | 4.360,0 | 2.033 | −10.226,7 (0/3) |

Dự đoán **đúng ở 12/12 lượt** → W3 PASS dưới dạng *kiểm tra hợp lệ*. Kết luận bắt buộc:
**không được dùng nhánh `semantic`/`both` trên telemetry HISTORY làm bằng chứng cho
semantic-aware**. Muốn đo đóng góp đó trên phần cứng cần firmware phát luồng LATEST có
version; chưa làm và không nằm trong M5 này.

## 4. Kết luận được phép viết

- M5 **là xác nhận đường dẫn dữ liệu phần cứng** (3 board → broker → backend → TimescaleDB,
  mỗi batch có id riêng, không mất dòng do trùng khoá) **cộng phép đo tải thật** cho xấp xỉ
  demand-proportional.
- M5 **không phải** field evaluation, **không** so sánh policy 3 lớp, **không** bằng chứng
  cho semantic-aware hay cho realised-yield §9.33.
- Hai đóng góp cốt lõi được chứng minh bằng M1 simulator + CI (Gate 5-CI, Gate 9, Gate 10, Gate 11),
  không phải bằng M5.
