# Paper — IEEE journal draft (15 pages)

Nguồn LaTeX định dạng `IEEEtran` cho bản thảo journal Q1/Q2 (target A).

- `CLOUD-3-CPU.tex` — nguồn bài, 15 trang.
- `CLOUD-3-CPU.pdf` — PDF đã biên dịch.
- `ccloud3.bib` — 28 mục; 25 DOI đã verify qua Crossref, 3 mục dùng URL/ISBN.
- `figures/f1-...f12-*.pdf` — 12 hình xuất từ CSV đóng băng.
- `make_figures.py` — sinh lại toàn bộ hình từ artifact trong `../CLOUD-3-GATEWAY/measurements/`.
- `reproduce.sh` — 1 lệnh: sinh hình + bibtex + 3 lần pdflatex.

Bằng chứng đóng băng tại commit `4fcf644`. Các commit sau chỉ đổi prose/đưa paper vào repo, không đổi số liệu hay policy.

```bash
cd paper
./reproduce.sh   # → CLOUD-3-CPU.pdf, 15 pages
```

Không trích `ARCHITECTURE-PAPER.md` §15.3. Mọi kết quả âm được giữ trong Limitations.
