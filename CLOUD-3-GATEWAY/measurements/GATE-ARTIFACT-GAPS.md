# Gates có prereg nhưng thiếu file kết quả (27/11/2026)

Kiểm toán hồ sơ đo: có 10 `GATE*-PREREG.md` nhưng chỉ 8 `GATE*-RESULT.md`.
Ba gate dưới đây **không có file kết quả**; không được bịa số vào file kết quả.

| Gate | Prereg | Artifact thật | Trạng thái bằng chứng |
|---|---|---|---|
| 1 | `esp32-trace-20261126/GATE-PREREG.md` | `GATE-RESULT.md`, corpus 1 | Có. H1 PASS, H2/H3 FAIL. |
| 2 | `esp32-trace-20261126-corpus2/GATE2-PREREG.md` | 3 file trace + `esp32-trace-summary.csv` (tham số firmware), **không có CSV policy** | Chỉ có prose trong `GATE5-RESULT.md` và §9.32: thất bại. Không có artifact định lượng riêng. |
| 3 | `esp32-trace-20261126-corpus3/GATE3-PREREG.md` | 3 file trace + `esp32-trace-summary.csv`, **không có CSV policy** | Chỉ có prose: thất bại. Không có artifact định lượng riêng. |
| 4 | `coalesce-multiseed-20261126/GATE4-PREREG.md` | không có | Superseded bởi Gate 5. 20 seed cho `X̃` giống hệt → **không có CI**; prereg vẫn còn dòng `1,96·SE trên 20 seed` nhưng chưa từng chạy. |

## Cách đọc khi viết paper

- Không trích Gates 2/3/4 như bằng chứng định lượng; chỉ nhắc là các lần thử bị bác bỏ,
  đã ghi trong prose, và giữ nguyên trong limitations.
- CI hợp lệ chỉ đến từ Gate 5-CI (n=36, đã gắn nhãn in-sample cho yield), Gate 9
  (n=20 workload instance jitter), Gate 10 (n=16 holdout), Gate 11 (n=32 ablation,
  nếu chạy) — không phải từ 20 seed xác định.
- Nếu cần artifact định lượng cho Gates 2/3, phải chạy lại `-mode trace` / `trace2`
  với source hiện tại và ghi rõ nhãn **tái dựng**, không được gọi là kết quả gốc.

## Đã tái dựng (03/12/2026)

- Gate 2: `esp32-trace-20261126-corpus2/GATE2-RECONSTRUCTED-seed*.csv` +
  `GATE2-RECONSTRUCTED-RESULT.md`. Kết quả: H1 15/15 PASS; H2 0/15, H3 5/15 FAIL;
  node_dropped 15/15 PASS; violations 0. Nhãn **tái dựng**, không thay kết quả gốc.
- Gate 3: `esp32-trace-20261126-corpus3/GATE3-RECONSTRUCTED-seed*.csv` +
  `GATE3-RECONSTRUCTED-RESULT.md`. Kết quả: H1 10/15, H2 5/15, H3 5/15 FAIL;
  node_dropped 15/15 PASS; violations 0. Nhãn **tái dựng**.
- Cả hai vẫn FAIL theo prereg; artifact chỉ thay thế khoảng trống 'không có số',
  không nâng claim và không đổi kết luận âm.
