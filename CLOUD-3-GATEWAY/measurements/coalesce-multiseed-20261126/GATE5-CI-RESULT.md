# CI trên 36 instance nhiễu tham số — 26/11/2026

> **Nhãn phạm vi (bổ sung sau review):** đây là **calibration / in-sample** cho
> `quota_yield_coalesce`, không phải holdout độc lập. Lưới `rate-mult × ebytes-mult`
> này đã dùng để phát triển cơ chế yield (xem `GATE10-PREREG.md`, mục Calibration).
> Bằng chứng **holdout độc lập** cho yield nằm ở Gate 10 (`GATE10-RESULT.md`,
> n=1200/1600 và replication n=1000); không được trích file này như xác nhận ngoài mẫu.
> CI ở đây vẫn là CI thật theo nghĩa đơn vị lấy mẫu là cấu hình, không phải seed giả.

Thay cho tuyên bố cũ "20 seed cho X̃ giống hệt". Mỗi instance ở đây là một **cấu hình
khác nhau** (`rate-mult ∈ {0.75,1,1.25}` × `ebytes-mult ∈ {0.5,1,2}` × 4 workload đăng ký,
8 node) — 36 workload instance độc lập về tham số, không phải lặp lại một trace xác định.
CI 95% t-based, n=36 (t=2,030), trên ΔX̃ so với `fair_queue` cùng instance.

Artifact: `ci36/n8-rm{0.75,1,1.25}-em{0.5,1,2}.csv`.

| Policy | n | mean ΔX̃ vs `fair_queue` | CI 95% | Thắng |
|---|---:|---:|---|---:|
| `fair_coalesce` (semantic) | 36 | +0,0964 | [+0,0687, +0,1241] | 36/36 |
| `quota_gapdrop_coalesce` (backlog cũ) | 36 | +0,1525 | [+0,1241, +0,1808] | 36/36 |
| `quota_gapdrop_floor50_coalesce` | 36 | +0,1598 | [+0,1341, +0,1855] | 36/36 |
| **`quota_yield_coalesce` (backlog mới)** | 36 | **+0,2020** | **[+0,1800, +0,2240]** | **36/36** |

Paired `quota_yield_coalesce − fair_coalesce`: mean **+0,1056**, CI 95%
**[+0,0808, +0,1305]**, thắng 33/36.

## Đọc kết quả

- Cả hai đóng góp đều có CI 95% thật với **cận dưới > 0** trên 36 instance nhiễu tham số:
  semantic +9,64 pp; backlog-aware mới +20,20 pp; kết hợp là cùng policy này
  (`YieldWeights` đã bao gồm `CoalesceLatest`).
- Backlog-aware mới vượt semantic-only **+10,56 pp** với CI dưới +8,08 pp.
- 3 instance thua semantic-only đều là `em=0,5` (egress sát ngưỡng khả thi), đúng với
  ranh giới ghi ở `GATE10-RESULT.md`; không giấu.
- Số `fair_coalesce` +9,64 pp trùng khớp Gate 5 cũ: đây là **cùng một lưới đã đăng ký**,
  không đổi tham số. Đây là lý do lưới này là calibration, không phải holdout cho yield.

## Ghi chú phương pháp

Đơn vị lấy mẫu là **cấu hình tham số**, không phải seed. Simulator xác định theo workload
nên 20 seed trên cùng một workload cho cùng X̃; dùng chúng làm CI là sai. Ở đây mỗi trong
36 cấu hình tạo một quỹ đạo khác nhau, nên khoảng tin cậy mô tả bất định do tham số
workload, đúng như phạm vi claim.
