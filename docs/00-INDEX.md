# Docs index — đọc từ đây trước

Mục lục duy nhất của repo. Muốn biết trạng thái hiện tại: đọc mục 1. Muốn lấy số: vào mục 2, không lấy số từ README/SLIDE.

## 1. Hiện tại / canonical

| Cần gì | Đọc file |
|---|---|
| Bản đồ repo + lệnh chạy | `../README.md` |
| Slide báo cáo thầy (bản ngắn) | `../SLIDE.md` |
| Manuscript | `../paper/CLOUD-3-CPU.tex` |
| Build paper | `../paper/README.md`, `../paper/reproduce.sh` |
| Map bằng chứng đóng băng `4fcf644` | `../paper/REPRO-MANIFEST.md` |
| Envelope audit (Gate 1) | `PATH-B/B5-ENVELOPE-AUDIT.md` |
| Selector bị bác bỏ | `PATH-B/REJECTED-SELECTOR.md`, `PATH-B/B2-RESULT.md`, `PATH-B/B2ACK-RESULT.md` |
| Proposition phát biểu lại | `PATH-B/PROPOSAL-ENVELOPE-PROPOSITION.md` |
| Q quota + floors chưa wired ở binary đo cũ | `PATH-B/GATE5-Q-AND-FLOORS.md` |
| B6 blind đã đăng ký trước | `PATH-B/B6-BLIND-PREREG.md` |
| Sharded ingest (Route 1) | `PATH-B/ROUTE1-DESIGN.md`, `PATH-B-STATUS.md` |

B6 đang chạy lúc lập index này: dữ liệu ghi ở `../validation/hil/data/b6-blind.jsonl` — **không đụng, không phân tích khi chưa đủ 160 runs**.

## 2. Evidence records — không xoá, không sửa số

- Phase A đóng băng `4fcf644`: `../CLOUD-3-GATEWAY/measurements/` (chỉ đọc), `../validation/hil/CALIBRATION.md`, `../validation/batsim/RESULT.md`, `../validation/**/data/*.jsonl`.
- Ghi chú bằng chứng ở gốc `docs/` (giữ nguyên vị trí vì script/tex còn tham chiếu): `BLIND-TEST-PREREG.md`, `E8-RESULT.md`, `E9-TOPOLOGY.md`, `R1-GRID.md`, `CITATION-VERIFICATION.md`.
- Path B: `PATH-B/*` — mỗi `*-PREREG.md` là đăng ký trước khi đo, `*-RESULT.md` là kết quả sau. Không retune ngưỡng/`ρ0`/seed sau holdout.
- Phase B: `phase-b/*` — prereg/result theo từng chủ đề B1–B5, kèm `phase-b/README.md`, `phase-b/STATUS.md`.
- Mọi kết quả âm được giữ nguyên để xác định ranh giới claim.

## 3. Submission pack — `../paper/`

| File | Vai trò |
|---|---|
| `CLOUD-3-CPU.tex` / `.pdf` | Manuscript + bản đã biên dịch |
| `ALGORITHM-SPEC.md` | Đặc tả thuật toán |
| `REPRO-MANIFEST.md` | Map tái lập từng bảng/số |
| `COVER-LETTER.md` | Thư gửi toà soạn (cần cập nhật số stale sau B6) |
| `RESPONSE-TO-REVIEWERS.md` | Trả lời reviewer |
| `FINITE-SAMPLE-BOUND.md`, `SUPPLEMENT-PLAN.md` | Ghi chú bổ trợ |
| `ZENODO.md` | Recipe công bố artifact (DOI chưa có) |
| `make_figures.py`, `ccloud3.bib`, `figures/` | Sinh hình + trích dẫn |

## 4. Trạng thái hiện tại — đọc hai file này trước mọi thứ cũ

- `CURRENT-STATUS.md` — trang trạng thái duy nhất (thay PLAN + REVIEW-BACKLOG): claim, bằng chứng, việc còn mở.
- `CANONICAL-TESTS.md` — toàn bộ bài kiểm thử chuẩn theo 2 câu hỏi, kèm phán quyết giữ nguyên / chạy lại / không chạy lại.

## 5. Planning, reviews & theory drafts — hồ sơ cũ đã archive

- Kế hoạch cũ: `archive/superseded/PLAN.md`, `archive/superseded/PLAN-E.md`
- Review/backlog cũ: `archive/reviews/` (PEER-REVIEW-Q1-1/2, GAP-REVIEW-R3, SELF-REVIEW, REVIEW-READY, REVIEW-BACKLOG)
- Bản nháp lý thuyết: `archive/superseded/THEORY-BOUND.md`, `archive/superseded/PIPELINE-BOUNDARY.md`

Nhóm này để truy vết quyết định, không phải nguồn số liệu hay trạng thái hiện hành; mâu thuẫn với mục 1–4 thì lấy mục 1–4.

## 6. Superseded / historical — không trích làm bằng chứng

- `archive/superseded/ARCHITECTURE-PAPER.md` — prose thiết kế cũ; **không trích §15.3**.
- `archive/superseded/PROPOSAL.md` — proposal gốc 15 trang, đã superseded 2026-12-09.
- `archive/superseded/DIRECTION-DELTA.md` — đối chiếu hướng cũ/mới.

## 7. Generated / data — không sửa tay

- Build artifacts: `../paper/*.aux|*.bbl|*.blg|*.log` (PDF sinh lại bằng `reproduce.sh`).
- Sinh bởi script: `../validation/batsim/gen/*.json`, `phase-b/**/runs*/**`, log chạy đo.
- Dữ liệu thô: `../validation/**/data/*.jsonl` — chỉ đọc qua script phân tích tương ứng.

## Quy tắc dùng tài liệu

1. Trạng thái hiện tại → mục 1. Số liệu → mục 2. Đừng lấy số từ slide/README.
2. Preregistration không bao giờ bị sửa hậu nghiệm; muốn đổi phải có amendment file mới.
3. File trong mục 4–6 chỉ để truy vết; khi mâu thuẫn với mục 1–2, lấy mục 1–2.
4. Cần thêm tài liệu mới: đặt vào đúng mục trên, rồi thêm một dòng vào index này.
