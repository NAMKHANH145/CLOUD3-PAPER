# Gate 4 — hồ sơ kết quả (ghi nhận 27/11/2026)

Gate 4 **bị thay thế bởi Gate 5** và **không có file kết quả**.

`GATE4-PREREG.md` còn giữ kế hoạch cũ: `mean ± 1,96·SE của X̃ trên 20 seed` — đây là
kế hoạch **không bao giờ được thực hiện**. Lý do: simulator xác định theo workload,
20 seed trên cùng một workload cho `X̃` giống hệt; dùng chúng làm CI là sai.

Không được trích dòng `1,96·SE/20 seed` như một kết quả. CI hợp lệ nằm ở:
- Gate 5-CI / `STATS-ROBUSTNESS.md` (36 instance, bootstrap theo cụm 9 ô),
- Gate 9 (20 workload instance jitter, không phải 20 lần lặp),
- Gate 10/11/12 (holdout ngoài mẫu).

Xem `GATE-ARTIFACT-GAPS.md` ở thư mục `measurements/` cho bảng tổng hợp các gate thiếu artifact.
