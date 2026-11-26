# Kết quả gate holdout — chạy 1 lần sau khi đăng ký 1a50c96

Lệnh: `C3_TRACE_DIR=<thư mục này> go test ./cmd/eval -run TestTraceHoldoutGate -count=1`
`WMin = 0.02` (đã khoá), `nodes=8`, seed list `{7,11,13,17,19}`.
Lưu ý: các workload trace không có burst/outage ngẫu nhiên nên **5 seed cho kết quả giống hệt**;
đây là giới hạn của thiết kế trace, không phải 5 lần lặp độc lập.

| Holdout trace | `fair_queue` | `fair_coalesce` | `quota_gap` | `quota_gap_coalesce` | drops (both / fq) |
|---|---:|---:|---:|---:|---:|
| baseline (rate 1000, interval 100) | 0,3911 | 0,4461 (+5,50 pp) | 0,4394 (+4,83 pp) | 0,4648 (+7,37 pp) | 146053 / 116726 (**xấu hơn**) |
| rate1000-int250 (uplink chậm, tải nặng) | 0,3667 | 0,4306 (+6,39 pp) | 0,3500 (**−1,67 pp**) | 0,3611 (**−0,56 pp**) | 87320 / 87320 |

## Đánh giá theo tiêu chí đã đăng ký

- **H1 semantic-aware: PASS** — `fair_coalesce > fair_queue + 0,02` trên cả 2 trace.
- **H2 backlog-aware: FAIL** — `quota_gap` thua `fair_queue` 1,67 pp trên `rate1000-int250`.
- **H3 kết hợp: FAIL** — `quota_gap_coalesce` thua `fair_queue` 0,56 pp và thua cả
  `fair_coalesce` 6,95 pp trên `rate1000-int250`; trên `baseline` thắng nhưng vi phạm
  tiêu chí 4 (drops 146053 > 116726).
- `COALESCED > 0` và `violations = 0`: PASS.

## Quyết định

**Không được viết claim "backlog-aware + semantic-aware đều vượt trội"** trên corpus này.
Chỉ được viết claim **semantic-aware** (đã có §9.29 + H1 holdout). Phần backlog-aware
phải ghi là **phụ thuộc chế độ**: thắng trên 3 trace calibration và 1 holdout, thua trên
holdout uplink chậm/tải nặng. Giữ nguyên trong limitations.

Không chỉnh policy, `WMin`, seed hay ngưỡng sau khi thấy kết quả holdout. Nếu muốn thử
cơ chế backlog-aware cải tiến, phải **capture corpus holdout mới** (điều kiện khác, chưa từng
chạy policy), đăng ký gate mới, rồi mới đánh giá — không được dùng lại tập này.
