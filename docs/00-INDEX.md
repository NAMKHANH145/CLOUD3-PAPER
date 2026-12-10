# Docs — bản đồ ngắn

Thuật toán nộp duy nhất: **realised-yield weights + weighted max-min**
(`quota_yield`, terminal-ACK accounting). Mọi biến thể khác đã thử đều bị
bác bỏ và chỉ còn một bản ghi: [`PATH-B/REJECTED-VARIANTS.md`](PATH-B/REJECTED-VARIANTS.md).

## Đọc theo nhu cầu

| Cần | Đọc |
|---|---|
| Trạng thái + claim hiện tại | [`CURRENT-STATUS.md`](CURRENT-STATUS.md) |
| Test nào giữ/chạy lại/không chạy lại | [`CANONICAL-TESTS.md`](CANONICAL-TESTS.md) |
| Chạy đường truyền laptop → gateway → backend | [`../README.md`](../README.md) mục "Đường truyền chuẩn trên laptop" |
| Kết quả đo lại trên laptop (yield vs fair) | [`PATH-B/LAPTOP-PATH-RESULT.md`](PATH-B/LAPTOP-PATH-RESULT.md) |
| Manuscript + map bằng chứng đóng băng | [`../paper/CLOUD-3-CPU.tex`](../paper/CLOUD-3-CPU.tex), [`../paper/REPRO-MANIFEST.md`](../paper/REPRO-MANIFEST.md) |

## Bằng chứng của bản tốt nhất (giữ nguyên, không sửa số)

- Đóng băng `4fcf644`: `validation/hil/CALIBRATION.md`, `validation/batsim/RESULT.md`,
  `validation/**/data/*.jsonl`. `CLOUD-3-GATEWAY/measurements/` đã thu gọn
  còn đúng input vẽ hình (`make_figures.py`), trace corpus cho `eval -trace-dir`
  và `GATE-ARTIFACT-GAPS.md`; toàn bộ Phase-A archive còn trong Git history
  tại `4fcf644` (không chạy lại, không sửa số).
- Path B: `PATH-B/*-PREREG.md` (đăng ký trước) cặp với `*-RESULT.md` (kết quả sau) —
  B6 blind, H1 hardware, E-dominant, spool/floors, Q1 baselines, B2/B2-ACK
  (bác bỏ selector), paper-stack/E9. Kết quả âm giữ nguyên.
- Ghi chú gốc: `BLIND-TEST-PREREG.md`, `E8-RESULT.md`, `E9-TOPOLOGY.md`,
  `R1-GRID.md`, `CITATION-VERIFICATION.md`.

## Đã gỡ khỏi worktree (vẫn khôi phục được từ Git)

- `phase-b/` cũ (trùng với PATH-B), `archive/` (reviews/superseded), `bench/cfcm`.
- Code + dữ liệu các probe đã bác bỏ: MPC, LSBS, chain/ack-clock/bulk-ordering,
  các weight variant (in-flight/marginal/lag/admission/costnorm), selector `ρ>3`.
  Tóm tắt kết quả: `PATH-B/REJECTED-VARIANTS.md` + `PATH-B/REJECTED-SELECTOR.md`.

## Luật

1. Số liệu lấy từ mục "Bằng chứng", không lấy từ README/SLIDE.
2. Preregistration không sửa hậu nghiệm; đổi thì thêm amendment mới.
3. Không chạy lại B6/E8/frozen `4fcf644` dưới cùng tên.
