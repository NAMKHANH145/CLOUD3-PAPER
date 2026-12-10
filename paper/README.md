# Paper — IEEE journal draft (19 pages)

Nguồn LaTeX định dạng IEEEtran cho bản thảo journal (mục tiêu IEEE IoT-J, fallback IEEE Access).

- `CLOUD-3-CPU.tex` — nguồn bài, 19 trang (title/abstract: operating envelope).
- `CLOUD-3-CPU.pdf` — PDF đã biên dịch.
- `ccloud3.bib` — 40 mục, tất cả đều được trích dẫn; DOI đã đối chiếu Crossref cho các mục chính (xem `../docs/CITATION-VERIFICATION.md`).
- `figures/f1-...f14-*.pdf` — 10 hình trong bài, style thống nhất, bảng màu Okabe-Ito, bỏ spines trên/phải.
- `make_figures.py` — sinh lại hình từ các CSV đo đã đóng băng.
- `reproduce.sh` — 1 lệnh: sinh hình + bibtex + 3 lần pdflatex.
- `ALGORITHM-SPEC.md` — mô hình, estimator, pseudocode, đăng ký tham số, kiểm thử nhất quán, baseline.
- `COVER-LETTER.md` — thư gửi toà soạn (IoT-J), nêu novelty và các kết quả âm đã công bố.
- `REPRO-MANIFEST.md` — bản kê tái lập; `SUPPLEMENT-PLAN.md`, `FINITE-SAMPLE-BOUND.md` — ghi chú bổ trợ.
- Tình trạng hiện tại và việc còn lại: `../docs/CURRENT-STATUS.md`. Mục lục toàn repo: `../docs/00-INDEX.md`.

Hiện trạng: 19 trang, 10 hình, 19 bảng, 40 tài liệu tham khảo, 0 overfull, 0 undefined.
Ràng buộc trình bày: chỉ dùng `\textbf` và chữ thường; không dùng in nghiêng, code, hay tên file trong thân bài.

```bash
cd paper
./reproduce.sh   # → PDF 19 trang
```

Bằng chứng đóng băng tại commit `4fcf644`. Các commit sau đổi prose, hình, tài liệu tham khảo và thêm caveat post-lock; không đổi số liệu hay policy của các claim đã khóa. Mọi kết quả âm được giữ trong Limitations.

## Phase A verification

- `paper/./reproduce.sh` -> PDF 16 trang; 10 hình trong bài; 19 bảng; 40/40 refs; không undefined citation/reference; 0 overfull hbox; không `!` lỗi trong log.
- `CLOUD-3-CPU.tex`: không đổi claim khóa hay số đo đã khóa; các bổ sung hậu khóa (theorem, phase diagram, max-weight baseline, P5–P7 scope) được ghi rõ là analytical/exploratory; không đổi policy/seed/tập tải; không thêm citation chưa verify; kết quả âm giữ nguyên. (Proposal gốc `archive/superseded/PROPOSAL.md` đã gỡ khỏi worktree, còn trong Git history.)
- Go module `CLOUD-3-GATEWAY/src`: `go build ./...`, `go vet ./...`, `go test ./...` xanh với Go 1.27.4. `measurements/` chỉ còn input cho `make_figures.py` + trace corpus (archive đầy đủ tại `4fcf644` trong Git history); `make_figures.py` chạy trọn với phần giữ lại.

## Sửa sau audit (12/2026)

- Table XII/XIII trong paper được sinh lại từ lưới đã đăng ký (24 cell trace2 và 11 trace thật);
  số cũ không tái lập được từ code đóng băng. Không đổi claim đã khóa.
- Gate 9 được gán đúng arm (`fair_coalesce`, `quota_gapdrop`, `quota_gapdrop_coalesce`).
- qmatch không còn được quảng bá trong abstract/intro/kết luận; FAIL trên trace được báo.
- Việc còn mở: `../docs/CURRENT-STATUS.md` mục "Still open".
