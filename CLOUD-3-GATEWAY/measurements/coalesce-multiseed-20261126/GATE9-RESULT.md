# Gate 9 — CI thật từ 20 workload instance (sau GATE9-PREREG, commit 750f246)

`-mode jitter` dùng seed để rút tốc độ và egress volume trong ±20% quanh 4 workload
đã đăng ký. Mỗi seed là một workload **instance khác nhau** (kiểm tra: 80 workload
độc nhất thay vì 4), nên CI ở đây là CI thật chứ không phải lặp lại một trace xác định.

| Policy | Workload | n | mean ΔX̃ | 95% CI |
|---|---|---:|---:|---|
| `fair_coalesce` | near_budget | 20 | +0,0687 | [+0,0608, +0,0767] |
| `fair_coalesce` | burst | 20 | +0,0671 | [+0,0591, +0,0752] |
| `fair_coalesce` | outage | 20 | +0,0871 | [+0,0807, +0,0935] |
| `fair_coalesce` | sustained | 20 | +0,0765 | [+0,0715, +0,0816] |
| `quota_gapdrop` | near_budget | 20 | +0,0690 | [+0,0625, +0,0755] |
| `quota_gapdrop` | burst | 20 | +0,0327 | [+0,0296, +0,0357] |
| `quota_gapdrop` | outage | 20 | +0,1123 | [+0,1102, +0,1144] |
| `quota_gapdrop` | sustained | 20 | +0,0545 | [+0,0514, +0,0576] |
| `quota_gapdrop_coalesce` | near_budget | 20 | +0,1540 | [+0,1395, +0,1685] |
| `quota_gapdrop_coalesce` | burst | 20 | +0,1022 | [+0,0851, +0,1193] |
| `quota_gapdrop_coalesce` | outage | 20 | +0,1802 | [+0,1698, +0,1905] |
| `quota_gapdrop_coalesce` | sustained | 20 | +0,1028 | [+0,0952, +0,1103] |

## Đánh giá

Cả 12 CI đều có **cận dưới > 0** → H1/H2/H3 PASS. Đây là CI thật cho cả hai
đóng góp và sự kết hợp trong miền ±20% quanh workload đã đăng ký. Không còn
dùng tuyên bố "20 seed giống hệt"; tuyên bố cũ chỉ là đặc tính của chế độ
`-mode coalesce` xác định, đã được thay bằng ensemble ngẫu nhiên này.

Artifact: `jitter-seed1.csv` … `jitter-seed20.csv`.
