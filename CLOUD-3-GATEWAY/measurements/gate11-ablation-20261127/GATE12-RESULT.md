# Gate 12 — ngoại suy trên 11 trace ESP32 thật (27/11/2026)

Chạy sau `GATE12-PREREG.md` (23:33:38). 4 nhánh ablation, `-mode trace`, 8 node,
seed 7. 11 trace từ 3 corpus (5+3+3); mỗi trace 42 policy, báo riêng từng trace.

| Trace | semantic | backlog-only | both |
|---|---:|---:|---:|
| calibration/rate100-int100 | +0,0391 | +0,1060 | +0,1197 |
| calibration/rate200-int50 | +0,0508 | +0,2283 | +0,2479 |
| calibration/rate500-int100 | +0,0722 | +0,1632 | +0,1826 |
| holdout/baseline-txt | +0,0550 | +0,0952 | +0,0927 |
| holdout/rate1000-int250 | +0,0639 | **−0,0250** | **−0,0194** |
| holdout2/rate1000-int25 | +0,0550 | +0,0404 | +0,0409 |
| holdout2/rate1000-int500 | +0,0639 | **−0,0333** | **−0,0194** |
| holdout2/rate2000-int100 | +0,0639 | **−0,0250** | **−0,0056** |
| holdout3/rate1500-int40 | +0,0550 | +0,0506 | +0,0494 |
| holdout3/rate400-int150 | +0,0508 | +0,2221 | +0,2221 |
| holdout3/rate800-int300 | +0,0508 | +0,2283 | +0,2479 |

(Δ so với `fair_queue` cùng trace.)

## Tiêu chí

| Tiêu chí | Yêu cầu | Kết quả |
|---|---|---|
| T1 — `both` > `fair_queue` | ≥ 9/11 | **FAIL — 8/11** |
| T2 — backlog-only > `fair_queue` | ≥ 9/11 | **FAIL — 8/11** |
| T3 — semantic-only > `fair_queue` | ≥ 9/11 | **PASS — 11/11** |
| T4 — báo mean và số trace `both` tốt nhất | bắt buộc | mean semantic +0,0564; backlog-only +0,0955; both +0,1053; `both` đứng đầu 5/11 trace |

## Phân tích trung thực

4 trace thua đều là chế độ **uplink chậm / tải nặng** (`rate1000-int250`,
`rate1000-int25`, `rate1000-int500`, `rate2000-int100`): mẫu rơi tại node nên
`y_T` thấp, yield đúng là đổi CPU sang E/Q — nhưng ở 4 trace này E cũng bị uplink
chặn, nên tổng `X̃` giảm nhẹ. semantic-only vẫn dương ở cả 11 trace.

Đây là **kết quả âm có thật**, không phải lỗi đo, không được tune trace hay
 trọng số để đảo. Gate 11 (lưới tổng hợp mới) vẫn là holdout chính cho phép tách
 đóng góp; Gate 12 bổ sung ngoại suy và chỉ ủng hộ đóng góp A trên toàn bộ trace thật.

## Kết luận cho paper

- Semantic-aware: dương trên **11/11 trace thật** — ngoại suy mạnh.
- Backlog-aware (yield): dương **8/11**, thua nhẹ 4 trace uplink chậm → phải ghi
  limitations cạnh `em=0,5`; không claim ngoại suy trace đầy đủ.
- Không đổi policy sau khi thấy kết quả này.
