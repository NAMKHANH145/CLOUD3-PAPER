# P3 — điều chỉnh bằng feature đạo hàm (pilot 2 arm) — FAIL (03/12/2026)

## Điều chỉnh đã thử

Thay feature mức bằng **feature đạo hàm** lấy từ pilot 2 arm có sẵn trong CSV:

```
pilot_delta = X̃(quota_yield) − X̃(quota)      # phản ứng biên của yield weights
enable yield_coalesce iff pilot_delta > 0      # quy tắc 0 tham số, không fit
```

Train/kiểm: gate11 (32), test gate12 + P1 (23). Gate10 không có `quota_yield` trong
aggregate nên không dùng được cho pilot này.

## Kết quả

| Tập | n | Rule | always fair_coalesce | always ours |
|---|---:|---:|---:|---:|
| gate11 (train) | 32 | enable 32/32, bỏ 4 ca âm | — | — |
| trace test | 23 | **0,6012** | 0,5765 | **0,6036** |

- `rule − ours = −0,0024` → **FAIL**; rule bỏ **9 ca âm**, trong đó **6 ca hại vật chất** (< −0,01).
- Tương quan pilot–true rất yếu: mean pilot +0,374, mean true +0,075; các ca âm có pilot
  +0,14…+0,35 (đều dương).

## Vì sao điều chỉnh này cũng fail

Đạo hàm đo trên `quota` **không chuyển được** sang bối cảnh `coalesce`: coalescing đổi
phân bố backlog, nên `∂X̃/∂yield` ở hai bối cảnh khác nhau. Đây là **interaction**, không
phải nhiễu. Muốn đo đúng phải pilot trên chính workload coalesced, tức cần telemetry
theo epoch — CSV aggregate hiện tại không có.

## Kết luận điều chỉnh

- Feature đạo hàm từ 2 arm rời: **không cứu được** fine-switch.
- Cái giữ được vẫn là S1: guard corner `s_T==0 & node_dropped>0`, fallback `fair_coalesce`.
- Muốn P3' phải có instrumented run ghi `s_T`, queue, CPU theo từng epoch trên chính
  arm coalesced; đó là thí nghiệm mới, không phải đọc lại CSV.