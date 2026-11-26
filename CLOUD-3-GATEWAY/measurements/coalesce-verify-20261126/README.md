# Kiểm tra tái lập sau khi đổi source server/gateway — 26/11/2026

Câu hỏi: đồng bộ backend `develop` + thêm binary `cmd/cloud3` (và các thay đổi chưa commit
trên gateway) có làm đổi kết quả paper không.

Lệnh chạy lại trên source hiện tại:
```
cd src
go run ./cmd/eval -mode coalesce -seed 7 -out measurements/coalesce-verify-20261126/coalesce-seed7-current-source.csv
go test ./cmd/eval -run 'TestFairCoalesceGate|TestQuotaGapCoalesceGate' -count=1
```

Kết quả so với artifact gốc `measurements/coalesce-20261124.csv`:
- 88 dòng cũ khớp **0 field khác** (mọi cột, mọi workload/policy/seed/rate).
- Chỉ thêm 4 dòng của policy mới `quota_gap_coalesce` (thay đổi chưa commit, §9.31 exploratory 25/11).
- `TestFairCoalesceGate`: PASS; `TestQuotaGapCoalesceGate`: PASS.

Kết luận: win strict của `fair_coalesce` (+7,22 / +8,02 / +8,61 / +7,50 pp `X̃` trên
near_budget / burst / outage / sustained_overload) **không bị ảnh hưởng**, vì simulator mô
hình hoá backend bằng tham số cố định, không gọi server thật.

Số liệu E2E 26/11 (800/2320 sample, 79 ACK) là plumbing M2, **có thể đổi** khi đổi đường
ACK/coalesce của gateway hoặc backend thật; không dùng làm evaluation và không trích vào paper.
