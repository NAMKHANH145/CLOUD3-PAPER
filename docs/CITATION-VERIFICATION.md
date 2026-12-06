# Kiểm chứng trích dẫn bằng Crossref — 26/11/2026

Kiểm tra trực tiếp `https://api.crossref.org/works/<DOI>`. Ba mục trong `paper/ccloud3.bib`
đã khớp **tiêu đề, tác giả đầu, năm, trang, venue**:

| Key | DOI | Crossref xác nhận |
|---|---|---|
| `luo2021` | `10.1109/COMST.2021.3106401` | Luo et al., *Resource Scheduling in Edge Computing: A Survey*, IEEE Commun. Surv. Tutor. 23(4), 2131–2165, 2021 |
| `xu2024bouncer` | `10.1145/3626246.3653384` | Xu & Colmenares, *Bouncer: Admission Control with Response Time Objectives...*, SIGMOD/PODS '24 Companion, 400–413 |
| `wang2024batchit` | `10.1109/NOMS59830.2024.10575298` | Wang et al., *BatchIT: Intelligent and Efficient Batching for IoT Workloads at the Edge*, NOMS 2024, 1–7 |

Phát hiện cần sửa metadata trong bib: `wang2024batchit` ghi `pages={1--7}` đúng;
`xu2024bouncer` đúng 400--413; `luo2021` đúng 2131--2165. Không có sai lệch.

**Chưa kiểm chứng**: các mục còn lại trong `ccloud3.bib` (`zdebroy2023`, `xing2025`,
`park2024`, `zhou2018`, `neely2010`, `welsh2001`, `nagle1984`, `mqtt5`, `yates2021`)
và toàn bộ danh sách §15.3 của `ARCHITECTURE-PAPER.md`. Không được trích §15.3
vào paper khi chưa xác minh DOI.
