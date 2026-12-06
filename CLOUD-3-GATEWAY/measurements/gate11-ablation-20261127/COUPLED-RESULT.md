# COUPLED-RESULT — xác nhận prospective (03/12/2026)

## Thiết kế

Đã đăng ký trước trong `COUPLED-PREREG.md`: chuyển sang `quota_yield_coalesce` khi
`egress_multiplier ≥ 1.0` **và** `DT ≥ 8`; ngược lại dùng `fair_coalesce`.

Split calibration của corpus2/3 không tồn tại; đã sửa **trước khi xem kết quả** sang corpus
gốc `esp32-trace-20261126`, split `holdout` (2 trace).

## Kết quả

| | mean X̃ |
|---|---:|
| rule | 0,734058 |
| always fc | **0,738279** |
| always yc | 0,731626 |

- `rule − fc = −0,004221`, cluster CI [−0,019900; +0,011458].
- `rule − yc = +0,002432`.

Chi tiết theo ô:

| g | DT=4 | DT=8 | DT=16 |
|---:|---:|---:|---:|
| 0,5 | 0,0000 | 0,0000 | 0,0000 |
| 1,0 | −0,0268 | −0,0263 | −0,0263 |
| 1,5 | +0,0050 | +0,0073 | +0,0073 |

## Kết luận

**FAIL.** Quy tắc coupled không vượt always-fc trên dữ liệu độc lập. Ở `g=1`, yield làm
`X̃` giảm ~2,6 pp; chỉ `g=1,5` mới dương. Egress headroom là điều kiện **cần**, không đủ.

Không đổi ngưỡng, không chạy lại để tìm ô đẹp. Kết quả này chốt:

- Không có tiêu chí switching tổng quát từ dữ liệu hiện tại.
- Guard corner vẫn là tiêu chí duy nhất đứng (3/3, 0/108 oan).
- Muốn có theorem cho cửa cao: cần mô hình egress/deadline đầy đủ **và** dữ liệu mới
  (hardware hoặc trace độc lập quy mô lớn), không phải tuning trên 2 trace.