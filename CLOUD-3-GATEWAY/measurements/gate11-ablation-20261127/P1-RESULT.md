# P1 — kết quả prospective cho D1 (03/12/2026)

**Prereg:** `P1-PREREG.md` (viết trước khi chạy). Lưới: corpus2/3 × `escale ∈ {6,10}`
× 5 seed = 30 instance. Không phải corpus4 trace mới.

## Kết quả chính

| Chỉ số | Giá trị |
|---|---|
| Số lần D1 decline | **0/30** |
| Ca âm (`yield_coalesce < fair_coalesce`) | **11** |
| Ca âm bị bắt | **0/11** |
| Ca dương bị decline oan | 0/14 |
| `X̃(D1) − X̃(always combined)` | **0,000000**, CI [+0,000000, +0,000000] |
| `X̃(D1) − X̃(always semantic)` | +0,001659 |
| `X̃(always combined) − X̃(fair_queue)` | **+0,076166** |
| Oracle switch (max fc,yc) − always combined | +0,017342 (2,58 %) |

## Diễn giải

**Tiêu chí 1 FAIL**: D1 không cải thiện gì so với always-combined trên ô mới, vì
không có instance nào thoả `s_T == 0 AND node_dropped > 0`. 11 ca âm mới nằm ở
`rate2000-int100` (−0,0936), `rate1500-int40` (−0,0413), `rate400-int150` (−0,0057),
với `s_T` 0,066–0,259 và drops lớn — không có dấu hiệu `s_T == 0`.

Điều này xác nhận D1 chỉ là **guard cho đường bao tổng** (khi nào dùng thuật toán
của ta thay vì `fair_queue`), không phải bộ chọn cho việc thêm yield weights.

## Phần đường bao tổng vẫn đúng

Trên cùng 30 instance: `quota_yield_coalesce − fair_queue`
**min +0,0000, mean +0,0762, max +0,2185, 25/30 dương, 5 hoà, 0 âm**.
Vì vậy D1 enable tất cả là lựa chọn đúng ở mức tổng; không có ca nào đáng decline.

## Kết luận

- Prospective cho **fine switching** (semantic → +yield): **FAIL**, gain 0.
- Prospective cho **coarse switching** (baseline → thuật toán của ta): đúng trên lưới
  này (0 ca âm), gain +0,0762 so với `fair_queue`; nhưng đây là do thuật toán của ta
  trội sẵn, không phải do switch thông minh.
- Không sửa ngưỡng D1 sau khi thấy P1. Muốn fine switching phải đăng ký P2 với
  feature khác (ví dụ yield-pilot), chưa chạy.