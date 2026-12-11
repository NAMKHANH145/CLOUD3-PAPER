# Paper — IEEE journal draft (20 pages)

Nguồn LaTeX IEEEtran cho bản thảo journal (mục tiêu IEEE IoT-J, fallback IEEE Access).

- `CLOUD-3-CPU.tex` / `CLOUD-3-CPU.pdf` — nguồn bài và PDF đã biên dịch (20 trang).
- `ccloud3.bib` — 42 mục, tất cả đều được trích dẫn; DOI các mục chính đã đối chiếu
  Crossref (xem `../docs/README.md`, mục Kiểm chứng trích dẫn).
- `figures/*.pdf` — hình do `make_figures.py` sinh từ số đo đóng băng (10 hình trong bài).
- `make_figures.py` + `reproduce.sh` — build lại toàn bộ: sinh hình + bibtex + pdflatex.

```bash
cd paper && ./reproduce.sh   # → PDF 20 trang
```

Hiện trạng: 20 trang, 10 hình, 21 bảng, 42 tài liệu tham khảo, 0 overfull,
0 undefined. Ràng buộc trình bày: chỉ dùng `\textbf` và chữ thường; không
dùng in nghiêng, code hay tên file trong thân bài.

- `REPRO-MANIFEST.md` — bản kê tái lập từng bảng/số.
- `ALGORITHM-SPEC.md` — đặc tả thuật toán (mô hình, estimator, pseudocode,
  baseline); được `validation/batsim` và `validation/hil/CALIBRATION.md` tham chiếu.

Bằng chứng đóng băng tại commit `4fcf644`; các commit sau chỉ đổi prose/hình/
tài liệu tham khảo và thêm caveat hậu khoá — không đổi số liệu hay policy của
các claim đã khoá, không đổi seed/tập tải, không thêm citation chưa verify.
Mọi kết quả âm nằm trong Limitations. `measurements/` chỉ còn input cho
`make_figures.py` + trace corpus (archive đầy đủ tại `4fcf644` trong Git history).

Verify (Go 1.27.4): `go build/vet/test ./...` xanh ở `CLOUD-3-GATEWAY/src`;
`paper/reproduce.sh` -> PDF 20 trang, 0 overfull, không undefined.

## Submission

- Zenodo (chỉ account holder làm được): `git archive --format=zip --prefix=cloud3-evidence/ -o paper/cloud3-evidence-$(date +%F).zip HEAD`
  từ thư mục gốc repo; metadata phải khớp tác giả/ORCID trong manuscript, CC-BY-4.0
  (data/text) + MIT (code). DOI chưa có — xem việc còn mở ở `../docs/README.md`.
- Overleaf bundle: tự zip `CLOUD-3-CPU.tex`, `ccloud3.bib`, `figures/*.pdf` khi cần
  (bản đóng gói cũ trong `remote-upload/` đã gỡ).
- Cover letter, response-to-reviewers, finite-sample bound (+`bound_synth.py`) và
  supplement plan là bản nháp/ghi chú exploratory đã gỡ khỏi worktree — còn trong
  Git history (trạng thái trước commit dọn `paper/` này); khôi phục và cập nhật
  claim cho khớp bản hiện tại trước khi dùng lại (bản cũ còn nhắc balance/headroom
  như điều kiện quyết định, đã bị Gate 1 hạ xuống diagnostic).
