# Gate 3 — kết quả TÁI DỰNG (03/12/2026)

**Nhãn: tái dựng, không phải kết quả gốc.** Không thay `GATE3-RESULT.md`.
Lấp khoảng trống định lượng trong `../GATE-ARTIFACT-GAPS.md` theo đúng
`GATE3-PREREG.md`.

- Source: `CLOUD-3-GATEWAY/src` @ `ac9f97d`.
- Lệnh: `c3eval -mode trace2 -split holdout3 -trace-dir <corpus3> -escale 8 -seed {7,11,13,17,19}`
- Artifact: `GATE3-RECONSTRUCTED-seed{7,11,13,17,19}.csv`.
- Cấu hình: như prereg (`escale=8`, `WMin=0,02`, `nodes=8`, `CCpu=0,03`,
  `ELatestFrac=0,5`, `QueryEvery=12`).

## Tiêu chí đã đăng ký

| Tiêu chí | Kết quả | Ghi chú |
|---|---|---|
| H1 semantic | **10/15 FAIL** | `rate800-int300`: +0,0167 < 0,02 ở cả 5 seed |
| H2 backlog-aware | **5/15 FAIL** | `quota_gapdrop` âm tới −0,0749 |
| H3 kết hợp | **5/15 FAIL** | chỉ `rate800-int300` đạt cả ba điều kiện |
| node_dropped | **15/15 PASS** | `gdc ≤ fair_queue` mọi instance |
| violations | **0** | 6 policy đăng ký × 15 instance |
| COALESCED > 0 | **không kiểm được** | CSV `eval` không có cột COALESCED |

## Trung bình 5 seed theo trace

| Trace | fair_queue | fair_coalesce | quota_gapdrop | quota_gapdrop_coalesce | gdc − fair |
|---|---|---|---|---|---|
| rate1500-int40 | 0,3887 | 0,4753 | 0,3884 | 0,4414 | **+0,0527** |
| rate400-int150 | 0,5446 | 0,7529 | 0,5837 | 0,7314 | **+0,1868** |
| rate800-int300 | 0,7300 | 0,7467 | 0,6551 | 0,8481 | **+0,1181** |

## Kết luận

Gate 3 **FAIL** theo tiêu chí đã đăng ký. Đáng chú ý: `quota_gapdrop_coalesce` dương
trên cả 3 trace (+0,053…+0,187), nhưng H2 và H3 vẫn trượt vì `quota_gapdrop` thuần
thua `fair_queue` ở trace `rate800-int300`; H1 cũng trượt ở trace đó vì lợi ích
coalescing chỉ +0,0167. Đây là biên của cơ chế backlog-aware thuần, không phải của
bản kết hợp. Không nâng claim; giữ nguyên kết luận âm.