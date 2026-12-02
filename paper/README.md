# Paper — IEEE journal draft (15 pages)

Nguồn LaTeX định dạng IEEEtran cho bản thảo journal Q1/Q2 (mục tiêu IEEE Access hoặc IEEE Sensors Journal).

- `CLOUD-3-CPU.tex` — nguồn bài, 15 trang.
- `CLOUD-3-CPU.pdf` — PDF đã biên dịch.
- `ccloud3.bib` — 40 mục, tất cả đều được trích dẫn; 37 DOI verify qua Crossref, 3 mục dùng URL/ISBN.
- `figures/f1-...f12-*.pdf` — 12 hình, style thống nhất, bảng màu Okabe-Ito, bỏ spines trên/phải.
- `make_figures.py` — sinh lại hình từ các CSV đo đã đóng băng.
- `reproduce.sh` — 1 lệnh: sinh hình + bibtex + 3 lần pdflatex.
- `REVIEW-ROUND1.md` — báo cáo review 5 góc nhìn + editorial decision + roadmap đã áp dụng.

Ràng buộc trình bày: chỉ dùng `\textbf` và chữ thường; không dùng in nghiêng, code, hay tên file trong thân bài.

```bash
cd paper
./reproduce.sh   # → PDF 15 trang
```

Bằng chứng đóng băng tại commit `4fcf644`. Các commit sau chỉ đổi prose, hình, tài liệu tham khảo và đưa paper vào repo; không đổi số liệu hay policy. Mọi kết quả âm được giữ trong Limitations.

## Phase A verification

- `paper/./reproduce.sh` -> PDF 15 trang; 12 hình trong bài; 19 bảng; 40/40 refs; không undefined citation/reference; không `!` lỗi trong log.
- PROPOSAL.md ↔ `CLOUD-3-CPU.tex`: không thêm claim/số; không đổi số đo/policy/seed/tập tải; không trích §15.3; không thêm citation chưa verify; kết quả âm giữ nguyên.
- Go module `CLOUD-3-GATEWAY/src`: `go build ./...`, `go vet ./...`, `go test ./...` xanh với Go 1.27.2; không đụng `measurements/`.
