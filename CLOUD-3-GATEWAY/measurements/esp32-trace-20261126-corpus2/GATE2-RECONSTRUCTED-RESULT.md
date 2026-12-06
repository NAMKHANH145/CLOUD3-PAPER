# Gate 2 — kết quả TÁI DỰNG (03/12/2026)

**Nhãn: tái dựng, không phải kết quả gốc.** Không thay `GATE2-RESULT.md`.
Artifact gốc vẫn là: không có CSV policy. Đây là lần chạy lại theo đúng
`GATE2-PREREG.md` trên source hiện tại, để lấp khoảng trống định lượng đã ghi trong
`../GATE-ARTIFACT-GAPS.md`.

- Source: `CLOUD-3-GATEWAY/src` @ `ac9f97d`.
- Lệnh: `c3eval -mode trace -split holdout2 -trace-dir <corpus2> -seed {7,11,13,17,19}`
- Artifact: `GATE2-RECONSTRUCTED-seed{7,11,13,17,19}.csv` (42 policy × 3 trace × 5 seed).
- Cấu hình: `nodes=8`, `CCpu=0.03`, `RCmd=0.005`, `CCtl=0.001`, `ELatestFrac=0.5`,
  `Ebytes=2 MiB/epoch`, `QueryEvery=12`, `WMin=0.02`, như prereg.

## Tiêu chí đã đăng ký

| Tiêu chí | Kết quả | Ghi chú |
|---|---|---|
| H1 semantic | **15/15 PASS** | `fair_coalesce − fair_queue` ∈ [+0,055; +0,064] |
| H2 backlog-aware | **0/15 FAIL** | `quota_gapdrop` âm ở 2/3 trace |
| H3 kết hợp | **5/15 FAIL** | chỉ trace `rate1000-int25` đạt cả ba điều kiện |
| node_dropped | **15/15 PASS** | `gdc ≤ fair_queue` mọi instance |
| violations | **0** | 6 policy đăng ký × 15 instance |
| COALESCED > 0 | **không kiểm được** | CSV `eval` không có cột COALESCED |

## Trung bình 5 seed theo trace

| Trace | fair_queue | fair_coalesce | quota_gapdrop | quota_gapdrop_coalesce | gdc − fair |
|---|---|---|---|---|---|
| rate1000-int25 | 0,3777 | 0,4327 | 0,3817 | 0,4338 | **+0,0561** |
| rate1000-int500 | 0,3667 | 0,4306 | 0,3500 | 0,3889 | **+0,0222** |
| rate2000-int100 | 0,3667 | 0,4306 | 0,3500 | 0,3889 | **+0,0222** |

## Kết luận

Gate 2 **FAIL** theo tiêu chí đã đăng ký, đúng hướng kết quả âm đã ghi trong prose:
backlog-aware thuần (`quota_gapdrop`) thua `fair_queue` trên trace nặng; bản kết hợp
vẫn dương nhưng không đạt cả ba điều kiện H3 trên 2/3 trace. Không dùng artifact này
để nâng claim nào; nó chỉ thay thế khoảng trống 'không có số' bằng số tái dựng có nhãn.