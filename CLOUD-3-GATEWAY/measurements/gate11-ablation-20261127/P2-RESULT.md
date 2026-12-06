# P2 — kết quả thuật toán xoay (03/12/2026)

**Prereg:** `P2-PREREG.md`. Chia train gate10+gate11 (100), test gate12+P1 (23).

## P2 — portfolio 4 hành động: FAIL

Cây CART depth 2 học được: `completed <= 229` → `quota_yield_coalesce`; ngược lại
`s_E <= 0,5625` → `fixed_priority`, else `fair_coalesce`.

| Tập test (23 trace) | Mean X̃ |
|---|---:|
| P2 switch | 0,6036 |
| always ours (`quota_yield_coalesce`) | 0,6036 |
| always `fair_coalesce` | 0,5765 |
| always `fixed_priority` | 0,4377 |
| oracle 4 hành động | 0,6275 |

- `P2 − ours = +0,00000`, CI [0, 0] → **primary FAIL**, dù P2 hơn `fixed_priority`.
- Accuracy chọn đúng hành động tối ưu: **0,435**; bỏ 13 ca, trong đó có ca oracle hơn
  ours tới +0,111 (`holdout2-rate1000-int500`: ours 0,347, `quota_hybrid_drop_coalesce` 0,458).
- Kết luận: feature probe hiện tại không đủ để chọn portfolio; không sửa cây sau khi thấy test.

## S1 — thuật toán xoay tối thiểu (guard)

```
chạy probe fair_coalesce, đo s_T và node_dropped
nếu s_T == 0 AND node_dropped > 0:  dùng fair_coalesce   # thoát khỏi thuật toán của ta
ngược lại:                          dùng quota_yield_coalesce
```

| Tập | S1 | always ours | Gain | Guard kích hoạt |
|---|---:|---:|---:|---:|
| 123 instance (gate10/11/12 + P1) | 0,53489 | 0,5330 | **+0,00192** CI [+0,00000,+0,00440] | 3 |
| 111 historical | 0,51913 | 0,51704 | +0,00209 | 3 |
| P1 (30 ô mới) | 0,67103 | 0,67103 | 0,00000 | 0 |

- Fallback phải là `fair_coalesce`; nếu fallback `fixed_priority` thì S1 **−0,00045** (tệ hơn
  luôn dùng ours), vì trên 3 ca guard `fixed_priority` ≈ 0,333 thấp hơn `fair_coalesce` 0,431.
- Toàn bộ lợi ích là **bảo hiểm**: 3 ca âm lịch sử, tổng 0,0444 X̃; prospective P1 không có ca nào.

## Hiệu quả khi xoay sang thuật toán của ta

Trên P1 (30 ô trace mới):

| Chọn | Mean X̃ | So với ours |
|---|---:|---:|
| ours | 0,6036 | — |
| `fair_coalesce` | 0,5765 | −0,0271 |
| `fixed_priority` | 0,4377 | −0,1659 |

Tức xoay sang ours thắng baseline lớn, nhưng phần lớn là do ours trội sẵn; bộ xoay
thông minh chỉ đóng góp **+0,19 pp** (bảo hiểm), không phải +16,6 pp.

## Kết luận

- **Khi nào xoay sang ours:** gần như luôn luôn, trừ chế độ `s_T == 0 & node_dropped > 0`
  (T chết hẳn + mẫu rơi tại node) thì ở lại `fair_coalesce`.
- **Hiệu quả tăng:** +0,00192 X̃ trung bình so với luôn-ours (CI không âm); +0,0762 so với
  `fair_queue` trên P1; portfolio 4 hành động không thêm gì (P2 FAIL).
- Không được gọi S1 là predictive cho fine-switch; P1 đã FAIL phần đó.