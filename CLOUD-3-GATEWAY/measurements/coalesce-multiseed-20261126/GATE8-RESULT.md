# Gate 8 — kết quả (sau GATE8-PREREG, commit 983f8dc)

Holdout mới: `nodes ∈ {1500,2000}`, `rate-mult = 8/nodes`, `ebytes-mult ∈ {0.5,2}`,
16 workload instance; policy `quota_regime00095_d73_coalesce` đã khoá trên calibration 8–1000 node.

| Policy | Thắng `fair_queue` | mean ΔX̃ | min ΔX̃ |
|---|---:|---:|---:|
| `fair_coalesce` | 16/16 | **+0,1132** | +0,0056 |
| `quota_gapdrop_floor50_coalesce` | 15/16 | +0,0771 | +0,0056 |
| `quota_regime00095_d73_coalesce` | 15/16 | +0,1009 | −0,0001 |
| `quota_gapdrop_coalesce` | 14/16 | +0,0701 | −0,0408 |

Paired `regime − fair_coalesce`: mean **−0,0124**, 95% CI **[−0,0276, +0,0029]** (n=16).

## Quyết định

**Không xoá ranh giới quy mô.** Ở 1500–2000 node, semantics-aware vẫn dẫn đầu;
mọi biến thể có thành phần backlog-aware đều thua trung bình. Kết quả này cùng
chiều với Gate 6/7. Đây là bằng chứng thật, không được giấu bỏ hay tune ngược.

Kết luận được phép viết: **semantic-aware vượt trội ở mọi quy mô đã đo (8–2000 node)**;
**backlog-aware vượt trội trong miền CPU-limited 8 node đã đăng ký (Gate 5, 36/36)**
và có tác hại âm ở overload/quy mô lớn — ranh giới đó là một phần của đóng góp,
không phải lỗi đo. Không chỉnh threshold hay seed sau khi chạy holdout.
